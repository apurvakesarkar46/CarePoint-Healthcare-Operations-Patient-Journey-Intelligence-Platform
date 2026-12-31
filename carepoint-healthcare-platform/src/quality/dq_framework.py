"""Mission F — Data Quality Framework, Scorecard & Publication Gate.

Owner: Srawan (Student 5 — DQ, Incidents, Testing, Docs & Integration Lead)
Defines CRITICAL and WARNING rules per source, creates batch-level scorecards,
blocks publication when critical gate thresholds fail, and records clean reruns.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from src.warehouse.db_adapter import WarehouseDB

DQ_RULE_CATALOG = {
    "patient_master": {
        "CRITICAL": ["NULL_PRIMARY_KEY", "IDENTITY_COLLISION_REVIEW"],
        "WARNING": ["EXACT_DUPLICATE_DEDUPED", "UNRESOLVED_NAME_ONLY_MATCH", "MISSING_OPTIONAL_ATTRIBUTE"],
    },
    "appointments": {
        "CRITICAL": ["NULL_PRIMARY_KEY", "INVALID_PATIENT_FK", "INVALID_DEPARTMENT_FK", "INVALID_DOCTOR_FK"],
        "WARNING": ["DUPLICATE_BUSINESS_KEY", "INACTIVE_DEPARTMENT_REF", "INVALID_STATUS_CODE"],
    },
    "visits": {
        "CRITICAL": ["NULL_PRIMARY_KEY", "INVALID_PATIENT_FK", "INVALID_DEPARTMENT_FK", "INVALID_CHRONOLOGY_CONSULTATION"],
        "WARNING": ["DUPLICATE_BUSINESS_KEY", "UNMATCHED_APPOINTMENT_FK"],
    },
    "lab_orders": {
        "CRITICAL": ["INVALID_VISIT_FK", "INVALID_CHRONOLOGY_LAB"],
        "WARNING": ["DUPLICATE_BUSINESS_KEY", "LATE_LAB_RESULT_GT_24H"],
    },
    "prescriptions": {
        "CRITICAL": ["INVALID_VISIT_FK", "INVALID_PRESCRIBED_QUANTITY"],
        "WARNING": ["DUPLICATE_BUSINESS_KEY"],
    },
    "pharmacy_dispensing": {
        "CRITICAL": ["UNMATCHED_PRESCRIPTION_FK", "MEDICINE_CODE_MISMATCH"],
        "WARNING": ["DUPLICATE_BUSINESS_KEY"],
    },
    "admissions_discharge": {
        "CRITICAL": ["INVALID_VISIT_FK", "INVALID_PATIENT_FK", "INVALID_CHRONOLOGY_ADMISSION"],
        "WARNING": ["MISSING_DISCHARGE_PENDING"],
    },
    "bills": {
        "CRITICAL": ["INVALID_VISIT_FK"],
        "WARNING": ["DUPLICATE_OR_SUPERSEDED_BILL", "BILL_TOTAL_MISMATCH"],
    },
    "payments": {
        "CRITICAL": ["DUPLICATE_TRANSACTION_KEY", "NEGATIVE_PAYMENT_AMOUNT", "ORPHAN_PAYMENT_BILL_FK"],
        "WARNING": [],
    },
}

SOURCE_TO_TARGET = {
    "department_master": "department",
    "doctor_master": "doctor",
    "patient_master": "patient",
    "appointments": "appointment",
    "visits": "visit",
    "lab_orders": "lab_order",
    "prescriptions": "prescription",
    "pharmacy_dispensing": "pharmacy_dispensing",
    "admissions_discharge": "admission",
    "bills": "bill",
    "payments": "payment",
}


def evaluate_dq_scorecard(
    db: WarehouseDB,
    batch_id: str,
    raw_dfs: Dict[str, pd.DataFrame],
    cleaned_dfs: Dict[str, pd.DataFrame],
    quarantine_df: pd.DataFrame,
    thresholds: Dict[str, Any],
    output_dir: str | Path,
) -> Dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    crit_limit_pct = float(thresholds.get("max_rejected_pct_critical_gate", 15.0))

    # Idempotent per batch
    db.execute("DELETE FROM dq_batch_scorecard WHERE batch_id = ?", (batch_id,))

    # Compute late lab results (>24h TAT warning)
    late_lab_count = int(
        db.scalar(
            """SELECT COUNT(*) FROM lab_order
               WHERE result_ready_at IS NOT NULL
                 AND (julianday(result_ready_at) - julianday(ordered_at)) * 24.0 > 24.0"""
        )
        or 0
    ) if db.engine == "sqlite" else int(
        db.scalar(
            """SELECT COUNT(*) FROM lab_order
               WHERE result_ready_at IS NOT NULL
                 AND TIMESTAMPDIFF(MINUTE, ordered_at, result_ready_at) / 60.0 > 24.0"""
        )
        or 0
    )

    score_rows: List[dict] = []
    for src_name, raw_df in raw_dfs.items():
        tgt_name = SOURCE_TO_TARGET[src_name]
        clean_df = cleaned_dfs.get(tgt_name, pd.DataFrame())
        q_sub = quarantine_df[quarantine_df["source_table"] == src_name] if not quarantine_df.empty else pd.DataFrame()

        total = int(len(raw_df))
        accepted = int(len(clean_df))
        dup_cnt = int(q_sub["reason_code"].str.contains("DUPLICATE", na=False).sum()) if not q_sub.empty else 0
        unres_cnt = int(
            q_sub["reason_code"].str.contains("UNRESOLVED|COLLISION|REVIEW", na=False).sum()
        ) if not q_sub.empty else 0
        crit_cnt = int((q_sub["severity"] == "CRITICAL").sum()) if not q_sub.empty else 0
        warn_cnt = int((q_sub["severity"] == "WARNING").sum()) if not q_sub.empty else 0
        rejected_cnt = max(0, total - accepted - dup_cnt) if src_name != "patient_master" else int(crit_cnt + dup_cnt)
        late_cnt = late_lab_count if src_name == "lab_orders" else 0

        # Quality gate checks post-clean accepted target table
        rej_pct = round(100.0 * crit_cnt / max(total, 1), 2)
        gate_status = "PASSED" if rej_pct <= crit_limit_pct else "BLOCKED"

        row = {
            "batch_id": batch_id,
            "source_table": src_name,
            "total_records": total,
            "accepted_records": accepted,
            "rejected_records": rejected_cnt,
            "duplicate_records": dup_cnt,
            "unresolved_records": unres_cnt,
            "late_arriving": late_cnt,
            "warning_count": warn_cnt,
            "critical_failures": crit_cnt,
            "rejected_pct_critical": rej_pct,
            "gate_status": gate_status,
        }
        score_rows.append(row)

        db.execute(
            """INSERT INTO dq_batch_scorecard
               (batch_id, source_table, total_records, accepted_records, rejected_records,
                duplicate_records, unresolved_records, late_arriving, warning_count,
                critical_failures, gate_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                batch_id, src_name, total, accepted, rejected_cnt,
                dup_cnt, unres_cnt, late_cnt, warn_cnt, crit_cnt, gate_status,
            ),
        )
    db.commit()

    score_df = pd.DataFrame(score_rows)
    score_df.to_csv(out / "dq_batch_scorecard.csv", index=False)

    # Save quarantine CSV for review & reporting
    if not quarantine_df.empty:
        quarantine_df.to_csv(out / "quarantine_all_records.csv", index=False)
        q_summary = (
            quarantine_df.groupby(["source_table", "reason_code", "severity"], as_index=False)
            .size()
            .rename(columns={"size": "record_count"})
            .sort_values("record_count", ascending=False)
        )
        q_summary.to_csv(out / "quarantine_summary.csv", index=False)

    # Demonstrate quality-gate BLOCK on synthetic bad batch (negative payment > threshold)
    bad_gate_demo = demonstrate_quality_gate_block()
    payload = {
        "batch_id": batch_id,
        "overall_gate_status": "PASSED" if all(r["gate_status"] == "PASSED" for r in score_rows) else "BLOCKED",
        "rule_catalog": DQ_RULE_CATALOG,
        "scorecard": score_rows,
        "blocked_gate_simulation": bad_gate_demo,
    }
    with open(out / "dq_scorecard.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return payload


def check_publication_gate(df: pd.DataFrame, required_pk: str, non_negative_col: str | None = None) -> Dict[str, Any]:
    """Blocks publication of trusted management tables when critical rules fail."""
    reasons: List[str] = []
    if df[required_pk].isna().any():
        reasons.append(f"NULL primary key detected in `{required_pk}`")
    if df[required_pk].duplicated().any():
        reasons.append(f"Duplicate primary key detected in `{required_pk}`")
    if non_negative_col and non_negative_col in df.columns and (df[non_negative_col] <= 0).any():
        reasons.append(f"Non-positive financial value detected in `{non_negative_col}`")
    return {
        "allowed_to_publish": len(reasons) == 0,
        "gate_status": "PASSED" if len(reasons) == 0 else "BLOCKED",
        "blocking_reasons": reasons,
    }


def demonstrate_quality_gate_block() -> Dict[str, Any]:
    bad_batch = pd.DataFrame(
        [
            {"payment_id": "PAY_X1", "amount": -500.0},
            {"payment_id": "PAY_X1", "amount": 200.0},
            {"payment_id": None, "amount": 100.0},
        ]
    )
    blocked = check_publication_gate(bad_batch, "payment_id", "amount")
    clean_rerun = pd.DataFrame(
        [
            {"payment_id": "PAY_X1", "amount": 500.0},
            {"payment_id": "PAY_X2", "amount": 200.0},
        ]
    )
    passed = check_publication_gate(clean_rerun, "payment_id", "amount")
    return {"corrupted_batch_attempt": blocked, "corrected_rerun": passed}
