"""Mission A — Source Profiling and Data Discovery.

Owner: Apurva (Student 1 — Data Discovery, Identity Resolution & Cleaning)
Profiles all raw CSV datasets: row counts, columns, data types, null %,
duplicate counts, distinct business keys, inconsistent date formats,
invalid statuses, suspicious financial values, and orphan FK candidates.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

EXPECTED_KEYS = {
    "department_master": "department_id",
    "doctor_master": "doctor_id",
    "patient_master": "patient_id",
    "appointments": "appointment_id",
    "visits": "visit_id",
    "lab_orders": "lab_order_id",
    "prescriptions": "prescription_id",
    "pharmacy_dispensing": "dispense_id",
    "admissions_discharge": "admission_id",
    "bills": "bill_id",
    "payments": "payment_id",
}

VALID_STATUS_SETS = {
    "appointments": {"COMPLETED", "SCHEDULED", "NO_SHOW", "CANCELLED"},
    "visits": {"COMPLETED", "IN_PROGRESS", "CANCELLED"},
    "lab_orders": {"RESULT_READY", "PENDING", "CANCELLED"},
    "prescriptions": {"ACTIVE", "CANCELLED", "DISPENSED"},
    "pharmacy_dispensing": {"DISPENSED", "PARTIAL", "CANCELLED"},
    "admissions_discharge": {"ADMITTED", "DISCHARGED"},
    "bills": {"FINALIZED", "PENDING_REVIEW", "REVISED", "CANCELLED"},
    "payments": {"SUCCESS", "FAILED", "REFUNDED", "PENDING"},
}

DATE_COLS = {
    "department_master": ["updated_at"],
    "doctor_master": ["updated_at"],
    "patient_master": ["dob", "registration_date", "updated_at"],
    "appointments": ["appointment_datetime"],
    "visits": ["checkin_time", "consultation_start", "consultation_end"],
    "lab_orders": ["ordered_at", "sample_collected_at", "result_ready_at", "updated_at"],
    "prescriptions": ["prescribed_at"],
    "pharmacy_dispensing": ["dispensed_at"],
    "admissions_discharge": ["admitted_at", "discharged_at"],
    "bills": ["bill_date", "updated_at"],
    "payments": ["payment_datetime", "updated_at"],
}

STATUS_COLS = {
    "appointments": "status",
    "visits": "visit_status",
    "lab_orders": "lab_status",
    "prescriptions": "prescription_status",
    "pharmacy_dispensing": "dispense_status",
    "admissions_discharge": "discharge_status",
    "bills": "bill_status",
    "payments": "payment_status",
}


def profile_dataframe(name: str, df: pd.DataFrame) -> Dict[str, Any]:
    bk = EXPECTED_KEYS[name]
    null_pct = {col: round(float(df[col].isna().mean() * 100.0), 2) for col in df.columns}
    dtypes = {col: str(df[col].dtype) for col in df.columns}
    exact_dups = int(df.duplicated().sum())
    bk_dups = int(df[bk].dropna().duplicated().sum()) if bk in df.columns else 0
    bk_nulls = int(df[bk].isna().sum()) if bk in df.columns else 0
    distinct_bk = int(df[bk].dropna().nunique()) if bk in df.columns else 0

    non_iso_dates = {}
    for col in DATE_COLS.get(name, []):
        if col not in df.columns:
            continue
        series = df[col].dropna().astype(str).str.strip()
        bad = series[~(series.str.match(ISO_DATE_RE) | series.str.match(ISO_DT_RE))]
        if len(bad) > 0:
            non_iso_dates[col] = int(len(bad))

    invalid_statuses = {}
    s_col = STATUS_COLS.get(name)
    if s_col and s_col in df.columns:
        vals = df[s_col].dropna().astype(str).str.strip()
        bad_vals = vals[~vals.isin(VALID_STATUS_SETS[name])]
        if len(bad_vals) > 0:
            invalid_statuses = {k: int(v) for k, v in bad_vals.value_counts().head(12).to_dict().items()}

    anomalies: Dict[str, Any] = {}
    if name == "bills":
        calc = (
            df["consultation_charge"].fillna(0)
            + df["lab_charge"].fillna(0)
            + df["pharmacy_charge"].fillna(0)
            - df["discount"].fillna(0)
        ).round(2)
        anomalies["incorrect_net_amount_rows"] = int((df["net_amount"].round(2) - calc).abs().gt(0.01).sum())
        anomalies["negative_net_amount_rows"] = int((df["net_amount"] < 0).sum())
    elif name == "payments":
        anomalies["negative_or_zero_amount_rows"] = int((df["amount"] <= 0).sum())
        anomalies["duplicate_txn_ref_rows"] = int(df["transaction_reference"].dropna().duplicated().sum())
    elif name == "prescriptions":
        anomalies["invalid_quantity_rows"] = int((df["prescribed_quantity"] <= 0).sum())

    return {
        "dataset": name,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "dtypes": dtypes,
        "business_key": bk,
        "distinct_business_keys": distinct_bk,
        "null_business_keys": bk_nulls,
        "exact_duplicate_rows": exact_dups,
        "duplicate_business_key_rows": bk_dups,
        "null_percentage_by_col": null_pct,
        "non_iso_date_counts": non_iso_dates,
        "invalid_status_values": invalid_statuses,
        "financial_or_domain_anomalies": anomalies,
    }


def check_foreign_keys(dfs: Dict[str, pd.DataFrame]) -> Dict[str, int]:
    pat_ids = set(dfs["patient_master"]["patient_id"].dropna())
    dept_ids = set(dfs["department_master"]["department_id"].dropna())
    active_dept_ids = set(
        dfs["department_master"].loc[dfs["department_master"]["active_flag"] == "Y", "department_id"]
    )
    doc_ids = set(dfs["doctor_master"]["doctor_id"].dropna())
    appt_ids = set(dfs["appointments"]["appointment_id"].dropna())
    visit_ids = set(dfs["visits"]["visit_id"].dropna())
    rx_ids = set(dfs["prescriptions"]["prescription_id"].dropna())
    bill_ids = set(dfs["bills"]["bill_id"].dropna())

    return {
        "appointments_unknown_patient": int((~dfs["appointments"]["patient_id"].isin(pat_ids)).sum()),
        "appointments_unknown_department": int((~dfs["appointments"]["department_id"].isin(dept_ids)).sum()),
        "appointments_inactive_department": int((~dfs["appointments"]["department_id"].isin(active_dept_ids)).sum()),
        "appointments_unknown_doctor": int((~dfs["appointments"]["doctor_id"].isin(doc_ids)).sum()),
        "visits_unknown_patient": int((~dfs["visits"]["patient_id"].isin(pat_ids)).sum()),
        "visits_unmatched_appointment": int(
            (dfs["visits"]["appointment_id"].notna() & ~dfs["visits"]["appointment_id"].isin(appt_ids)).sum()
        ),
        "lab_orders_missing_or_invalid_visit": int(
            (dfs["lab_orders"]["visit_id"].isna() | ~dfs["lab_orders"]["visit_id"].isin(visit_ids)).sum()
        ),
        "prescriptions_invalid_visit": int((~dfs["prescriptions"]["visit_id"].isin(visit_ids)).sum()),
        "pharmacy_unmatched_prescription": int(
            (~dfs["pharmacy_dispensing"]["prescription_id"].isin(rx_ids)).sum()
        ),
        "admissions_missing_or_invalid_visit": int(
            (dfs["admissions_discharge"]["visit_id"].isna() | ~dfs["admissions_discharge"]["visit_id"].isin(visit_ids)).sum()
        ),
        "bills_invalid_visit": int((~dfs["bills"]["visit_id"].isin(visit_ids)).sum()),
        "payments_orphan_bill": int((~dfs["payments"]["bill_id"].isin(bill_ids)).sum()),
    }


def run_source_profiling(raw_dir: str | Path, output_dir: str | Path) -> Dict[str, Any]:
    raw_path = Path(raw_dir)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    dfs: Dict[str, pd.DataFrame] = {}
    profiles: List[Dict[str, Any]] = []
    for name in EXPECTED_KEYS:
        csv_file = raw_path / f"{name}.csv"
        if not csv_file.exists():
            continue
        df = pd.read_csv(csv_file, dtype=str if name == "patient_master" else None)
        # Keep numeric columns numeric for bills/payments/prescriptions
        if name in ("bills", "payments", "prescriptions", "pharmacy_dispensing"):
            df = pd.read_csv(csv_file)
        dfs[name] = df
        profiles.append(profile_dataframe(name, df))

    fk_issues = check_foreign_keys(dfs)
    report = {
        "total_datasets_profiled": len(profiles),
        "total_raw_rows": sum(p["row_count"] for p in profiles),
        "datasets": profiles,
        "cross_table_fk_anomalies": fk_issues,
    }

    with open(out_path / "source_profiling_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Also write a clean flat summary CSV
    summary_rows = [
        {
            "dataset": p["dataset"],
            "row_count": p["row_count"],
            "column_count": p["column_count"],
            "business_key": p["business_key"],
            "distinct_keys": p["distinct_business_keys"],
            "null_keys": p["null_business_keys"],
            "exact_duplicates": p["exact_duplicate_rows"],
            "duplicate_keys": p["duplicate_business_key_rows"],
            "non_iso_dates": sum(p["non_iso_date_counts"].values()),
            "invalid_status_rows": sum(p["invalid_status_values"].values()),
        }
        for p in profiles
    ]
    pd.DataFrame(summary_rows).to_csv(out_path / "source_profiling_summary.csv", index=False)

    # Markdown report
    lines = [
        "# CarePoint Source Profiling & Data Discovery Report (Mission A)",
        "",
        f"- **Datasets profiled:** {report['total_datasets_profiled']}",
        f"- **Total raw rows scanned:** {report['total_raw_rows']:,}",
        "",
        "## Dataset Summary",
        "",
        "| Dataset | Rows | Cols | Business Key | Distinct Keys | Null Keys | Exact Dups | Key Dups | Non-ISO Dates | Invalid Statuses |",
        "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summary_rows:
        lines.append(
            f"| `{r['dataset']}` | {r['row_count']:,} | {r['column_count']} | `{r['business_key']}` | "
            f"{r['distinct_keys']:,} | {r['null_keys']} | {r['exact_duplicates']} | {r['duplicate_keys']} | "
            f"{r['non_iso_dates']} | {r['invalid_status_rows']} |"
        )
    lines.extend(["", "## Cross-Table Foreign-Key Anomalies", "", "| Check | Count |", "|---|---:|"])
    for k, v in fk_issues.items():
        lines.append(f"| `{k}` | {v} |")

    (out_path / "source_profiling_report.md").write_text("\n".join(lines), encoding="utf-8")
    return report
