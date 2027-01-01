"""Main Modular ETL Pipeline Orchestrator (Extract -> Transform -> DQ Gate -> Load).

Owner: Adarsh (Student 3 — Modular Python ETL Pipeline & Run-Control)
Coordinates full load, idempotent reruns, incremental watermark loads, run-control
tracking, quarantine persistence, and SCD Type 2 initialization.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Tuple

import pandas as pd

from src.cleaning.cleaner import parse_timestamp
from src.etl.extract import extract_all_sources, extract_incremental_feed
from src.etl.load import LOAD_ORDER, load_table_idempotent, persist_quarantine
from src.etl.run_control import finish_run, start_run
from src.etl.transform import transform_all
from src.etl.watermark_manager import get_watermark, update_watermark
from src.warehouse.db_adapter import WarehouseDB
from src.warehouse.scd_manager import apply_patient_scd2, seed_initial_scd2


def run_full_etl(
    db: WarehouseDB,
    cfg: Dict[str, Any],
    root_dir: str | Path,
    batch_id: str | None = None,
    logger: logging.Logger | None = None,
) -> Dict[str, Any]:
    root = Path(root_dir)
    active_batch = batch_id or cfg["batch_id"]
    raw_dir = root / cfg["paths"]["raw_dir"]

    raw_dfs = extract_all_sources(raw_dir, cfg["sources"], logger=logger)
    cleaned_dfs, quarantine_df = transform_all(raw_dfs, logger=logger)

    load_summary: Dict[str, Dict[str, int]] = {}
    for table in LOAD_ORDER:
        df = cleaned_dfs.get(table, pd.DataFrame())
        run_id = f"RUN_{active_batch}_{table}"
        src_count = len(df)
        start_run(db, run_id, active_batch, table, "FULL", src_count)
        try:
            ins, upd, unch = load_table_idempotent(db, table, df, active_batch, logger=logger)
            q_cnt = int((quarantine_df["source_table"] == table).sum()) if not quarantine_df.empty else 0
            finish_run(db, run_id, "SUCCESS", ins, upd, q_cnt)
            load_summary[table] = {"read": src_count, "inserted": ins, "updated": upd, "unchanged": unch}
        except Exception as exc:
            finish_run(db, run_id, "FAILED", 0, 0, 0, error_summary=str(exc))
            if logger:
                logger.exception("LOAD FAILED | %s | %s", table, exc)
            raise

    # Persist quarantine records idempotently for this batch
    q_saved = persist_quarantine(db, active_batch, quarantine_df)

    # Update high watermarks for incremental sources
    for target_tbl, col in [("patient", "updated_at"), ("lab_order", "updated_at"), ("bill", "updated_at"), ("payment", "updated_at")]:
        df = cleaned_dfs.get(target_tbl)
        if df is not None and not df.empty and col in df.columns:
            max_wm = df[col].dropna().astype(str).max()
            if max_wm:
                update_watermark(db, target_tbl, col, max_wm)

    # Seed SCD Type 2 history once on initial load
    scd_counts = seed_initial_scd2(db)

    return {
        "batch_id": active_batch,
        "raw_dfs": raw_dfs,
        "cleaned_dfs": cleaned_dfs,
        "quarantine_df": quarantine_df,
        "quarantine_saved": q_saved,
        "load_summary": load_summary,
        "scd_seeded": scd_counts,
    }


def run_incremental_patient_and_lab_updates(
    db: WarehouseDB,
    inc_dir: str | Path,
    batch_id: str,
    logger: logging.Logger | None = None,
) -> Dict[str, Any]:
    """Process Day-2 incremental patient updates (with SCD2) and late lab results (Incident 14)."""
    inc_path = Path(inc_dir)
    results: Dict[str, Any] = {}

    # 1. Patient incremental feed
    wm_pat = get_watermark(db, "patient")
    pat_inc = extract_incremental_feed(inc_path / "patient_updates_day2.csv", "updated_at", wm_pat, logger=logger)
    pat_ins = pat_upd = pat_scd_ver = 0
    if not pat_inc.empty:
        for _, r in pat_inc.iterrows():
            pid = str(r["patient_id"]).strip()
            upd_at = parse_timestamp(r["updated_at"])
            city = str(r["city"]).strip() if pd.notna(r["city"]) else None
            gender = str(r["gender_code"]).strip().upper()[:1] if pd.notna(r["gender_code"]) else "U"
            phone = str(r["phone_token"]).strip() if pd.notna(r["phone_token"]) else None
            canon_key = db.scalar("SELECT canonical_patient_key FROM patient_xref WHERE source_patient_id = ?", (pid,))
            if canon_key:
                db.execute(
                    "UPDATE patient SET city = ?, updated_at = ?, etl_batch_id = ? WHERE canonical_patient_key = ?",
                    (city, upd_at, batch_id, canon_key),
                )
                scd_res = apply_patient_scd2(db, canon_key, city, phone, gender, upd_at, "INCREMENTAL_DAY2")
                if scd_res == "VERSIONED":
                    pat_scd_ver += 1
                pat_upd += 1
            else:
                new_cpk = f"CPK_INC_{pid[-5:]}"
                db.execute(
                    """INSERT OR IGNORE INTO patient
                       (canonical_patient_key, primary_patient_id, name_token, dob, gender_code,
                        phone_token, city, registration_date, source_system, updated_at, is_active, etl_batch_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                    (
                        new_cpk, pid, r["name_token"], parse_timestamp(r["dob"], True), gender,
                        phone, city, parse_timestamp(r["registration_date"], True),
                        r.get("source_system", "WEB_PORTAL"), upd_at, batch_id,
                    ),
                )
                db.execute(
                    """INSERT OR IGNORE INTO patient_xref
                       (source_system, source_patient_id, canonical_patient_key, match_rule, match_confidence, resolution_status)
                       VALUES (?, ?, ?, 'INCREMENTAL_NEW', 1.0, 'CANONICAL')""",
                    (r.get("source_system", "WEB_PORTAL"), pid, new_cpk),
                )
                apply_patient_scd2(db, new_cpk, city, phone, gender, upd_at, "INCREMENTAL_NEW")
                pat_ins += 1
        db.commit()
        max_pat_wm = pat_inc["updated_at"].apply(parse_timestamp).dropna().max()
        if max_pat_wm:
            update_watermark(db, "patient", "updated_at", max_pat_wm)
    run_id_p = f"RUN_{batch_id}_patient_inc"
    start_run(db, run_id_p, batch_id, "patient", "INCREMENTAL", len(pat_inc))
    finish_run(db, run_id_p, "SUCCESS", pat_ins, pat_upd, 0)
    results["patient_incremental"] = {
        "rows_after_watermark": int(len(pat_inc)),
        "inserted": pat_ins,
        "updated": pat_upd,
        "scd2_versioned": pat_scd_ver,
    }

    # 2. Late Lab Results incremental feed (Incident 14)
    wm_lab = get_watermark(db, "lab_order")
    lab_inc = extract_incremental_feed(inc_path / "lab_orders_late_day2.csv", "updated_at", wm_lab, logger=logger)
    lab_upd = 0
    if not lab_inc.empty:
        for _, r in lab_inc.iterrows():
            lid = str(r["lab_order_id"]).strip()
            exists = db.scalar("SELECT COUNT(*) FROM lab_order WHERE lab_order_id = ?", (lid,))
            if exists:
                db.execute(
                    """UPDATE lab_order
                       SET result_ready_at = ?, lab_status = ?, updated_at = ?, etl_batch_id = ?
                       WHERE lab_order_id = ?""",
                    (parse_timestamp(r["result_ready_at"]), r["lab_status"], parse_timestamp(r["updated_at"]), batch_id, lid),
                )
                lab_upd += 1
        db.commit()
        max_lab_wm = lab_inc["updated_at"].apply(parse_timestamp).dropna().max()
        if max_lab_wm:
            update_watermark(db, "lab_order", "updated_at", max_lab_wm)
    run_id_l = f"RUN_{batch_id}_lab_inc"
    start_run(db, run_id_l, batch_id, "lab_order", "INCREMENTAL", len(lab_inc))
    finish_run(db, run_id_l, "SUCCESS", 0, lab_upd, 0)
    results["lab_orders_incremental"] = {
        "rows_after_watermark": int(len(lab_inc)),
        "updated": lab_upd,
    }
    return results
