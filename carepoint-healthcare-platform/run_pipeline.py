"""CarePoint Healthcare Operations & Patient Journey Intelligence Platform.

Main End-to-End Pipeline Orchestrator
Owner / Integration Lead: Srawan (Student 5)
Integrates all 5 team members' modules:
  1. Apurva  — Data generation (if missing), source profiling, cleaning, identity resolution
  2. Zaid    — Warehouse schema, constraints, indexes, views, SCD2, performance benchmark
  3. Adarsh  — Modular ETL pipeline, run-control, watermarks, idempotent rerun, CDC, recovery
  4. Anmol   — Patient journey reconciliation, 14 SQL BI queries, executive dashboard
  5. Srawan  — DQ scorecard & gate, all 7 incident cards (#13-#19), data lineage
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.analytics.bi_runner import run_all_bi_queries
from src.analytics.dashboard_generator import generate_executive_dashboard
from src.analytics.reconciliation import run_reconciliation
from src.data_gen.generate_datasets import generate_all
from src.etl.cdc_processor import process_cdc_stream
from src.etl.config_loader import load_config
from src.etl.logger_setup import get_logger
from src.etl.pipeline import run_full_etl
from src.etl.pyspark_extension import run_pyspark_comparison
from src.etl.recovery_manager import reprocess_date_range
from src.incidents.incident_runner import run_all_incident_cards
from src.lineage.lineage_tracker import generate_data_lineage
from src.profiling.profiler import run_source_profiling
from src.quality.dq_framework import evaluate_dq_scorecard
from src.warehouse.db_adapter import WarehouseDB
from src.warehouse.performance_bench import run_index_benchmark
from src.warehouse.schema_manager import initialize_warehouse


def main() -> None:
    cfg = load_config(ROOT / "config" / "pipeline_config.yaml")
    out_dir = ROOT / cfg["paths"]["output_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = ROOT / cfg["paths"]["log_file"]
    logger = get_logger("carepoint.main", log_file=log_path)

    logger.info("=== CarePoint End-to-End Pipeline START ===")

    # 1. Generate raw synthetic datasets only if missing (preserves raw files read-only)
    raw_dir = ROOT / cfg["paths"]["raw_dir"]
    if not (raw_dir / "patient_master.csv").exists():
        logger.info("Raw datasets missing; generating synthetic datasets...")
        generate_all(ROOT)

    # 2. Mission A: Source Profiling
    logger.info("[Mission A] Running Source Profiling & Data Discovery...")
    prof = run_source_profiling(raw_dir, out_dir)
    logger.info("Profiled %d datasets (%d raw rows).", prof["total_datasets_profiled"], prof["total_raw_rows"])

    # 3. Mission C: Initialize Warehouse Schema, Constraints, Indexes & Views
    db_cfg = cfg["database"]
    sqlite_file = ROOT / db_cfg["sqlite_path"]
    if db_cfg["engine"] == "sqlite" and sqlite_file.exists():
        sqlite_file.unlink()  # Fresh deterministic baseline for full capstone execution
    db = WarehouseDB(
        engine=db_cfg["engine"],
        sqlite_path=sqlite_file,
        mysql_config=db_cfg.get("mysql"),
    )
    initialize_warehouse(db, ROOT / cfg["paths"]["sql_dir"], create_indexes=True)
    logger.info("[Mission C] Warehouse initialized on engine=%s.", db.engine)

    # 4. Mission B & D: Full Modular ETL Load (Run 1)
    logger.info("[Mission B/D] Executing FULL ETL batch load (Run 1)...")
    etl_res1 = run_full_etl(db, cfg, ROOT, batch_id=cfg["batch_id"], logger=logger)
    pre_rerun_counts = {t: db.row_count(t) for t in ("patient", "appointment", "visit", "bill", "payment")}
    pre_rerun_paid = round(float(db.scalar("SELECT SUM(amount) FROM payment WHERE payment_status='SUCCESS'") or 0.0), 2)

    # 5. Idempotent Rerun Proof (Run 2 — SAME batch)
    logger.info("[Mission D] Executing IDEMPOTENT RERUN (Run 2 — same batch)...")
    run_full_etl(db, cfg, ROOT, batch_id=cfg["batch_id"], logger=logger)
    post_rerun_counts = {t: db.row_count(t) for t in ("patient", "appointment", "visit", "bill", "payment")}
    post_rerun_paid = round(float(db.scalar("SELECT SUM(amount) FROM payment WHERE payment_status='SUCCESS'") or 0.0), 2)
    idempotency = {
        "counts_before": pre_rerun_counts,
        "counts_after": post_rerun_counts,
        "total_paid_before": pre_rerun_paid,
        "total_paid_after": post_rerun_paid,
        "is_idempotent": (pre_rerun_counts == post_rerun_counts and pre_rerun_paid == post_rerun_paid),
    }
    (out_dir / "idempotency_proof.json").write_text(json.dumps(idempotency, indent=2), encoding="utf-8")
    logger.info("Idempotency verified: %s", idempotency["is_idempotent"])

    # 6. Mission F: Data Quality Framework & Scorecard
    logger.info("[Mission F] Evaluating Data Quality Scorecard & Publication Gate...")
    dq = evaluate_dq_scorecard(
        db,
        cfg["batch_id"],
        etl_res1["raw_dfs"],
        etl_res1["cleaned_dfs"],
        etl_res1["quarantine_df"],
        cfg["quality_thresholds"],
        out_dir,
    )
    logger.info("DQ Gate Status: %s", dq["overall_gate_status"])

    # 7. Mandatory Incident Cards (#13 to #19)
    logger.info("[Incidents] Running ALL 7 Real-World Incident Cards (#13-#19)...")
    inc = run_all_incident_cards(
        db,
        ROOT / cfg["paths"]["incident_feeds_dir"],
        etl_res1["cleaned_dfs"],
        out_dir,
    )
    logger.info("Incident Cards Passed: %s (%d/7)", inc["all_passed"], inc["total_incidents_tested"])

    # 8. Engineering Extensions: CDC (B), Controlled Recovery (G), Performance Benchmark (D), PySpark (E), Lineage (C)
    logger.info("[Extensions] Running CDC Stream Simulation (B)...")
    cdc_res = process_cdc_stream(db, ROOT / cfg["paths"]["incident_feeds_dir"] / "cdc_events.json")
    (out_dir / "cdc_simulation_result.json").write_text(json.dumps(cdc_res, indent=2), encoding="utf-8")

    logger.info("[Extensions] Running Controlled Date-Range Recovery (G)...")
    rec_res = reprocess_date_range(
        db, "bills", "bill", etl_res1["cleaned_dfs"]["bill"],
        "bill_date", "2026-11-10", "2026-11-15", cfg["batch_id"],
    )
    (out_dir / "recovery_audit_result.json").write_text(json.dumps(rec_res, indent=2), encoding="utf-8")

    logger.info("[Extensions] Running Query Index Performance Benchmark (D)...")
    bench_res = run_index_benchmark(db, out_dir)
    logger.info("Benchmark completed for %d queries.", len(bench_res["benchmarks"]))

    logger.info("[Extensions] Running PySpark vs Pandas Comparison (E)...")
    spark_res = run_pyspark_comparison(raw_dir / "appointments.csv")
    (out_dir / "pyspark_vs_pandas.json").write_text(json.dumps(spark_res, indent=2), encoding="utf-8")

    # 9. Mission E: Patient Journey & Reconciliation
    logger.info("[Mission E] Generating Patient Journey & Reconciliation outputs...")
    recon = run_reconciliation(db, out_dir)
    logger.info("Reconciliation billed=%.2f collected=%.2f", recon["billing_reconciliation"]["total_billed"], recon["billing_reconciliation"]["total_successful_paid"])

    # 10. Mission G: Execute 14 SQL BI Queries
    logger.info("[Mission G] Executing 14 SQL BI Queries...")
    bi_res = run_all_bi_queries(db, ROOT / cfg["paths"]["sql_dir"] / "05_bi_analytics_queries.sql", out_dir)
    logger.info("Executed %d SQL BI queries.", len(bi_res))

    # 11. Extension C: Data Lineage
    logger.info("[Extensions] Generating End-to-End KPI Data Lineage (C)...")
    generate_data_lineage(db, out_dir)

    # 12. Save ETL Run-Control & Watermark & SCD2 audit exports
    db.query_df("SELECT * FROM etl_run_control ORDER BY start_time").to_csv(out_dir / "etl_run_control_export.csv", index=False)
    db.query_df("SELECT * FROM etl_watermarks").to_csv(out_dir / "etl_watermarks_export.csv", index=False)
    db.query_df("SELECT * FROM patient_scd2 WHERE change_reason != 'INITIAL_LOAD'").to_csv(out_dir / "scd2_patient_changes.csv", index=False)
    db.query_df("SELECT * FROM department_scd2").to_csv(out_dir / "scd2_department_history.csv", index=False)
    db.query_df("SELECT * FROM cdc_audit_log").to_csv(out_dir / "cdc_audit_export.csv", index=False)
    db.query_df("SELECT * FROM recovery_audit_log").to_csv(out_dir / "recovery_audit_export.csv", index=False)

    # 13. Mission H: Generate Executive HTML Dashboard
    logger.info("[Mission H] Generating Executive HTML Management Dashboard...")
    dash_path = generate_executive_dashboard(db, out_dir)
    logger.info("Dashboard written to: %s", dash_path)

    # Final pipeline summary JSON
    summary = {
        "engine": db.engine,
        "datasets_profiled": prof["total_datasets_profiled"],
        "total_raw_rows": prof["total_raw_rows"],
        "table_row_counts": {
            t: db.row_count(t)
            for t in [
                "department", "doctor", "patient", "patient_xref", "appointment",
                "visit", "lab_order", "prescription", "pharmacy_dispensing",
                "admission", "bill", "payment", "quarantine_records",
                "etl_run_control", "patient_scd2", "department_scd2", "cdc_audit_log",
            ]
        },
        "idempotency_verified": idempotency["is_idempotent"],
        "dq_overall_status": dq["overall_gate_status"],
        "incidents_passed": f"{sum(1 for v in inc['incidents'].values() if v['status'] == 'PASSED')}/{inc['total_incidents_tested']}",
        "bi_queries_executed": len(bi_res),
    }
    (out_dir / "pipeline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    db.close()
    logger.info("=== CarePoint End-to-End Pipeline COMPLETE ===")


if __name__ == "__main__":
    main()
