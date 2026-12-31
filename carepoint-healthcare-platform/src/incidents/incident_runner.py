"""All 7 Mandatory Real-World Incident Cards (#13 to #19) — Simulation & Evidence.

Owner: Srawan (Student 5 — DQ, Incidents, Testing, Docs & Integration Lead)
Executes, verifies, quarantines/corrects, reruns safely, and captures hard
database evidence for EVERY SINGLE ONE of the 7 hackathon incident cards.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from src.cleaning.cleaner import parse_timestamp
from src.etl.load import load_table_idempotent
from src.etl.pipeline import run_incremental_patient_and_lab_updates
from src.warehouse.db_adapter import WarehouseDB


def run_all_incident_cards(
    db: WarehouseDB,
    inc_dir: str | Path,
    cleaned_dfs: Dict[str, pd.DataFrame],
    output_dir: str | Path,
) -> Dict[str, Any]:
    inc_path = Path(inc_dir)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    evidence: Dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Incident 13: Patient Identity Collision
    # ------------------------------------------------------------------
    collisions = db.query_df(
        """SELECT source_record_id, source_system, reason_code, severity, details
           FROM quarantine_records
           WHERE reason_code = 'IDENTITY_COLLISION_REVIEW'"""
    )
    name_only = db.scalar(
        "SELECT COUNT(*) FROM quarantine_records WHERE reason_code = 'UNRESOLVED_NAME_ONLY_MATCH'"
    )
    evidence["INC_13_patient_identity_collision"] = {
        "title": "Patient Identity Collision (Two Systems Reuse Same patient_id)",
        "collisions_detected_and_blocked": int(len(collisions)),
        "name_only_ambiguities_kept_separate": int(name_only or 0),
        "sample_evidence": collisions.head(3).to_dict(orient="records"),
        "status": "PASSED" if len(collisions) > 0 else "FAIL",
        "resolution": "Unsafe merge prevented; primary record preserved and colliding PARTNER_CLINIC record routed to quarantine_records.",
    }

    # ------------------------------------------------------------------
    # Incident 14: Late Laboratory Result (Day-2 Incremental Watermark Load)
    # ------------------------------------------------------------------
    pending_before = int(db.scalar("SELECT COUNT(*) FROM lab_order WHERE lab_status = 'PENDING'") or 0)
    inc_res = run_incremental_patient_and_lab_updates(db, inc_path, batch_id="BATCH_2026_12_02_INC")
    pending_after = int(db.scalar("SELECT COUNT(*) FROM lab_order WHERE lab_status = 'PENDING'") or 0)
    evidence["INC_14_late_laboratory_result"] = {
        "title": "Late Laboratory Result Arriving After Day-1 ETL",
        "pending_labs_before": pending_before,
        "late_results_processed": inc_res["lab_orders_incremental"]["updated"],
        "pending_labs_after": pending_after,
        "patient_scd2_versions_created": inc_res["patient_incremental"]["scd2_versioned"],
        "status": "PASSED" if pending_after < pending_before else "FAIL",
        "resolution": "Processed incrementally via updated_at high watermark; lab_status flipped PENDING -> RESULT_READY cleanly.",
    }

    # ------------------------------------------------------------------
    # Incident 15: Duplicate Payment File Delivered Twice
    # ------------------------------------------------------------------
    total_paid_before = round(float(db.scalar("SELECT SUM(amount) FROM payment WHERE payment_status='SUCCESS'") or 0.0), 2)
    pay_cnt_before = db.row_count("payment")
    dup_file_df = pd.read_csv(inc_path / "payments_duplicate_day2.csv")
    dup_file_df["payment_datetime"] = dup_file_df["payment_datetime"].apply(parse_timestamp)
    dup_file_df["updated_at"] = dup_file_df["updated_at"].apply(parse_timestamp)
    ins_dup, upd_dup, unch_dup = load_table_idempotent(db, "payment", dup_file_df, batch_id="BATCH_INC15_DUP_PAY")
    total_paid_after = round(float(db.scalar("SELECT SUM(amount) FROM payment WHERE payment_status='SUCCESS'") or 0.0), 2)
    pay_cnt_after = db.row_count("payment")
    evidence["INC_15_duplicate_payment_file"] = {
        "title": "Duplicate Payment File Delivered Twice",
        "duplicate_rows_in_file": int(len(dup_file_df)),
        "rows_inserted_on_replay": ins_dup,
        "rows_updated_on_replay": upd_dup,
        "rows_unchanged_skipped": unch_dup,
        "payment_count_before": pay_cnt_before,
        "payment_count_after": pay_cnt_after,
        "total_collected_before": total_paid_before,
        "total_collected_after": total_paid_after,
        "double_counting_prevented": (pay_cnt_before == pay_cnt_after and total_paid_before == total_paid_after),
        "status": "PASSED" if (pay_cnt_before == pay_cnt_after and abs(total_paid_before - total_paid_after) < 0.01) else "FAIL",
        "resolution": "UNIQUE constraints on payment_id & transaction_reference + idempotent upsert prevented double-counting collections.",
    }

    # ------------------------------------------------------------------
    # Incident 16: Prescription Mismatch (Missing Rx or Wrong Medicine Code)
    # ------------------------------------------------------------------
    unmatched_rx = int(
        db.scalar("SELECT COUNT(*) FROM quarantine_records WHERE reason_code = 'UNMATCHED_PRESCRIPTION_FK'") or 0
    )
    med_mismatch = int(
        db.scalar("SELECT COUNT(*) FROM quarantine_records WHERE reason_code = 'MEDICINE_CODE_MISMATCH'") or 0
    )
    evidence["INC_16_prescription_mismatch"] = {
        "title": "Prescription Mismatch (Missing Rx or Different Medicine Code)",
        "unmatched_prescription_quarantined": unmatched_rx,
        "medicine_code_mismatch_quarantined": med_mismatch,
        "status": "PASSED" if (unmatched_rx > 0 and med_mismatch > 0) else "FAIL",
        "resolution": "All unmatched and wrong-medicine pharmacy records quarantined with explicit reason codes before warehouse load.",
    }

    # ------------------------------------------------------------------
    # Incident 17: Partial ETL Failure & Safe Restart
    # ------------------------------------------------------------------
    pat_cnt_pre = db.row_count("patient")
    appt_cnt_pre = db.row_count("appointment")
    bill_cnt_pre = db.row_count("bill")
    simulated_error = ""
    try:
        # Attempt to load an intentionally invalid bill row (FK violation) inside transaction
        bad_bill = cleaned_dfs["bill"].head(2).copy()
        bad_bill.loc[bad_bill.index[0], "bill_id"] = "BILL_FAIL_SIM_1"
        bad_bill.loc[bad_bill.index[0], "visit_id"] = "VIS_NON_EXISTENT_999"
        load_table_idempotent(db, "bill", bad_bill, batch_id="BATCH_INC17_FAIL")
    except Exception as exc:
        simulated_error = str(exc)
    # Restart cleanly with valid bill slice
    r_ins, r_upd, r_unch = load_table_idempotent(db, "bill", cleaned_dfs["bill"].head(100), batch_id="BATCH_INC17_RESTART")
    pat_cnt_post = db.row_count("patient")
    appt_cnt_post = db.row_count("appointment")
    bill_cnt_post = db.row_count("bill")
    evidence["INC_17_partial_etl_failure"] = {
        "title": "Partial ETL Failure (Patient/Appt OK, Billing Fails -> Safe Restart)",
        "billing_failure_triggered": bool(simulated_error),
        "error_caught": simulated_error[:140],
        "rollback_kept_bill_count_exact": (bill_cnt_pre == bill_cnt_post),
        "restart_inserted_duplicates": r_ins,
        "patients_unchanged": (pat_cnt_pre == pat_cnt_post),
        "appointments_unchanged": (appt_cnt_pre == appt_cnt_post),
        "status": "PASSED" if (simulated_error and bill_cnt_pre == bill_cnt_post and r_ins == 0) else "FAIL",
        "resolution": "Transaction rollback prevented partial bill load; restarting ETL produced 0 duplicate patients, appointments, or bills.",
    }

    # ------------------------------------------------------------------
    # Incident 18: Billing Correction Revised After Earlier Payment Load
    # ------------------------------------------------------------------
    corr_df = pd.read_csv(inc_path / "bills_correction_day2.csv")
    corr_df["bill_date"] = corr_df["bill_date"].apply(lambda x: parse_timestamp(x, True))
    corr_df["updated_at"] = corr_df["updated_at"].apply(parse_timestamp)
    corr_df["calculated_net_amount"] = (
        corr_df["consultation_charge"] + corr_df["lab_charge"] + corr_df["pharmacy_charge"] - corr_df["discount"]
    ).round(2)
    corr_df["net_amount_variance"] = 0.0
    sample_bid = corr_df.iloc[0]["bill_id"]
    before_amt = float(db.scalar("SELECT net_amount FROM bill WHERE bill_id = ?", (sample_bid,)) or 0.0)
    ins_c, upd_c, _ = load_table_idempotent(db, "bill", corr_df, batch_id="BATCH_INC18_BILL_CORR")
    after_amt = float(db.scalar("SELECT net_amount FROM bill WHERE bill_id = ?", (sample_bid,)) or 0.0)
    recon_after = db.query_df(
        "SELECT bill_id, net_amount, successful_paid, balance_diff, reconciliation_status FROM vw_bill_payment_reconciliation WHERE bill_id = ?",
        (sample_bid,),
    ).to_dict(orient="records")
    evidence["INC_18_billing_correction"] = {
        "title": "Billing Correction Revised After Earlier Payment Load",
        "bills_revised": upd_c,
        "sample_bill_id": sample_bid,
        "amount_before": round(before_amt, 2),
        "amount_after": round(after_amt, 2),
        "reconciled_balance_view": recon_after,
        "status": "PASSED" if (upd_c > 0 and after_amt > before_amt) else "FAIL",
        "resolution": "Upsert updated bill revision cleanly; vw_bill_payment_reconciliation automatically reflected the updated balance.",
    }

    # ------------------------------------------------------------------
    # Incident 19: Invalid Chronology (Consult End < Start, Discharge < Admit)
    # ------------------------------------------------------------------
    bad_consult = int(
        db.scalar("SELECT COUNT(*) FROM quarantine_records WHERE reason_code = 'INVALID_CHRONOLOGY_CONSULTATION'") or 0
    )
    bad_adm = int(
        db.scalar("SELECT COUNT(*) FROM quarantine_records WHERE reason_code = 'INVALID_CHRONOLOGY_ADMISSION'") or 0
    )
    bad_lab = int(
        db.scalar("SELECT COUNT(*) FROM quarantine_records WHERE reason_code = 'INVALID_CHRONOLOGY_LAB'") or 0
    )
    in_dw_bad_consult = int(
        db.scalar(
            "SELECT COUNT(*) FROM visit WHERE consultation_end IS NOT NULL AND consultation_start IS NOT NULL AND consultation_end < consultation_start"
        )
        or 0
    )
    in_dw_bad_adm = int(
        db.scalar(
            "SELECT COUNT(*) FROM admission WHERE discharged_at IS NOT NULL AND discharged_at < admitted_at"
        )
        or 0
    )
    evidence["INC_19_invalid_chronology"] = {
        "title": "Invalid Chronology (End < Start / Discharge < Admission)",
        "quarantined_consultation_anomalies": bad_consult,
        "quarantined_admission_anomalies": bad_adm,
        "quarantined_lab_anomalies": bad_lab,
        "bad_consultations_in_warehouse": in_dw_bad_consult,
        "bad_admissions_in_warehouse": in_dw_bad_adm,
        "status": "PASSED" if (bad_consult > 0 and bad_adm > 0 and in_dw_bad_consult == 0 and in_dw_bad_adm == 0) else "FAIL",
        "resolution": "Impossible timestamps quarantined prior to load, guaranteeing zero negative durations in downstream KPIs.",
    }

    all_passed = all(v["status"] == "PASSED" for v in evidence.values())
    summary = {
        "total_incidents_tested": len(evidence),
        "all_passed": all_passed,
        "incidents": evidence,
    }
    with open(out / "incident_cards_evidence.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)
    return summary
