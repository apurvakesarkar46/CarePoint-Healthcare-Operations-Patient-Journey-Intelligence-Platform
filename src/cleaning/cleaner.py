"""Mission B — Standardization, Reference Validation, Cleaning & Quarantine.

Owner: Apurva (Student 1 — Data Discovery, Identity Resolution & Cleaning)
Standardizes column names, timestamps, status codes, gender/city codes, and
validates cross-table references & chronology. Every rejected or unresolved
row is written with an explicit reason_code and severity.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Tuple

import pandas as pd

from .identity_resolution import resolve_patient_identities

DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%d-%b-%Y %H:%M:%S",
    "%d-%m-%Y",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
]

GENDER_MAP = {
    "M": "M", "MALE": "M",
    "F": "F", "FEMALE": "F",
    "O": "O", "OTHER": "O",
}

CITY_MAP = {
    "BANGALORE": "Bengaluru",
    "BENGALURU": "Bengaluru",
    "BOMBAY": "Mumbai",
    "MUMBAI": "Mumbai",
    "NEW DELHI": "Delhi",
    "DELHI": "Delhi",
    "PUNE": "Pune",
    "HYDERABAD": "Hyderabad",
    "CHENNAI": "Chennai",
    "KOLKATA": "Kolkata",
    "AHMEDABAD": "Ahmedabad",
}

APPT_STATUS_MAP = {
    "COMPLETED": "COMPLETED", "DONE": "COMPLETED", "COMPLETE": "COMPLETED",
    "SCHEDULED": "SCHEDULED", "BOOKED": "SCHEDULED",
    "NO_SHOW": "NO_SHOW", "NO-SHOW": "NO_SHOW", "NO SHOW": "NO_SHOW", "NOSHOW": "NO_SHOW",
    "CANCELLED": "CANCELLED", "CANCELED": "CANCELLED", "CANCEL": "CANCELLED",
}


def parse_timestamp(val, date_only: bool = False) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "nat"):
        return None
    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d") if date_only else dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    parsed = pd.to_datetime(s, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.strftime("%Y-%m-%d") if date_only else parsed.strftime("%Y-%m-%d %H:%M:%S")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    return out


def standardize_patients(df: pd.DataFrame) -> pd.DataFrame:
    out = normalize_columns(df)
    if "source_system" not in out.columns:
        out["source_system"] = "HIS_OPD"
    out["dob"] = out["dob"].apply(lambda x: parse_timestamp(x, date_only=True))
    out["registration_date"] = out["registration_date"].apply(lambda x: parse_timestamp(x, date_only=True))
    out["updated_at"] = out["updated_at"].apply(lambda x: parse_timestamp(x, date_only=False))
    out["gender_code"] = out["gender_code"].apply(
        lambda x: GENDER_MAP.get(str(x).strip().upper(), "U") if pd.notna(x) else "U"
    )
    out["city"] = out["city"].apply(
        lambda x: CITY_MAP.get(str(x).strip().upper(), str(x).strip().title()) if pd.notna(x) else None
    )
    out["patient_id"] = out["patient_id"].apply(lambda x: str(x).strip() if pd.notna(x) and str(x).strip() else None)
    return out


def clean_all_datasets(raw_dfs: Dict[str, pd.DataFrame]) -> Tuple[Dict[str, pd.DataFrame], pd.DataFrame]:
    """Run full Mission B standardization, identity resolution, FK checks, and quarantine."""
    cleaned: Dict[str, pd.DataFrame] = {}
    quarantine_rows: List[dict] = []

    def add_q(table: str, rec_id: str, src: str, code: str, sev: str, details: str) -> None:
        quarantine_rows.append(
            {
                "source_table": table,
                "source_record_id": str(rec_id),
                "source_system": str(src),
                "reason_code": code,
                "severity": sev,
                "details": details,
            }
        )

    # 1. Departments
    dept = normalize_columns(raw_dfs["department_master"])
    dept["updated_at"] = dept["updated_at"].apply(parse_timestamp)
    dept = dept.drop_duplicates(subset=["department_id"], keep="last").copy()
    cleaned["department"] = dept
    valid_depts = set(dept["department_id"].dropna())
    active_depts = set(dept.loc[dept["active_flag"] == "Y", "department_id"])

    # 2. Doctors
    doc = normalize_columns(raw_dfs["doctor_master"])
    doc["updated_at"] = doc["updated_at"].apply(parse_timestamp)
    doc = doc.drop_duplicates(subset=["doctor_id"], keep="last").copy()
    cleaned["doctor"] = doc
    valid_docs = set(doc["doctor_id"].dropna())

    # 3. Patients + Identity Resolution
    pat_std = standardize_patients(raw_dfs["patient_master"])
    canon_pat, pat_xref, pat_exc = resolve_patient_identities(pat_std)
    cleaned["patient"] = canon_pat
    cleaned["patient_xref"] = pat_xref
    if not pat_exc.empty:
        quarantine_rows.extend(pat_exc.to_dict(orient="records"))

    pid_to_cpk = dict(zip(pat_xref["source_patient_id"], pat_xref["canonical_patient_key"]))

    # 4. Appointments
    appt = normalize_columns(raw_dfs["appointments"])
    appt["appointment_datetime"] = appt["appointment_datetime"].apply(parse_timestamp)
    appt["status"] = appt["status"].apply(
        lambda x: APPT_STATUS_MAP.get(str(x).strip().upper(), "INVALID_STATUS") if pd.notna(x) else "INVALID_STATUS"
    )
    appt_dups = appt[appt.duplicated(subset=["appointment_id"], keep="first")]
    for _, r in appt_dups.iterrows():
        add_q("appointments", r["appointment_id"], r.get("source_system", "OPD_SYS"),
              "DUPLICATE_BUSINESS_KEY", "WARNING", "Duplicate appointment_id deduplicated.")
    appt = appt.drop_duplicates(subset=["appointment_id"], keep="first").copy()

    keep_appt = []
    for _, r in appt.iterrows():
        aid = r["appointment_id"]
        src = r.get("source_system", "OPD_SYS")
        if pd.isna(aid):
            add_q("appointments", "NULL_KEY", src, "NULL_PRIMARY_KEY", "CRITICAL", "Missing appointment_id.")
        elif r["patient_id"] not in pid_to_cpk:
            add_q("appointments", aid, src, "INVALID_PATIENT_FK", "CRITICAL", f"Unknown patient_id={r['patient_id']}.")
        elif r["department_id"] not in valid_depts:
            add_q("appointments", aid, src, "INVALID_DEPARTMENT_FK", "CRITICAL", f"Unknown department_id={r['department_id']}.")
        elif r["department_id"] not in active_depts:
            add_q("appointments", aid, src, "INACTIVE_DEPARTMENT_REF", "WARNING", f"Inactive department_id={r['department_id']}.")
        elif r["doctor_id"] not in valid_docs:
            add_q("appointments", aid, src, "INVALID_DOCTOR_FK", "CRITICAL", f"Unknown doctor_id={r['doctor_id']}.")
        elif r["status"] == "INVALID_STATUS":
            add_q("appointments", aid, src, "INVALID_STATUS_CODE", "WARNING", "Unrecognized appointment status code.")
        else:
            rec = r.to_dict()
            rec["canonical_patient_key"] = pid_to_cpk[r["patient_id"]]
            keep_appt.append(rec)
    cleaned["appointment"] = pd.DataFrame(keep_appt)
    valid_appts = set(cleaned["appointment"]["appointment_id"])

    # 5. Visits
    vis = normalize_columns(raw_dfs["visits"])
    for col in ("checkin_time", "consultation_start", "consultation_end"):
        vis[col] = vis[col].apply(parse_timestamp)
    vis_dups = vis[vis.duplicated(subset=["visit_id"], keep="first")]
    for _, r in vis_dups.iterrows():
        add_q("visits", r["visit_id"], "HIS_OPD", "DUPLICATE_BUSINESS_KEY", "WARNING", "Duplicate visit_id deduplicated.")
    vis = vis.drop_duplicates(subset=["visit_id"], keep="first").copy()

    keep_vis = []
    for _, r in vis.iterrows():
        vid = r["visit_id"]
        if pd.isna(vid):
            add_q("visits", "NULL_KEY", "HIS_OPD", "NULL_PRIMARY_KEY", "CRITICAL", "Missing visit_id.")
        elif r["patient_id"] not in pid_to_cpk:
            add_q("visits", vid, "HIS_OPD", "INVALID_PATIENT_FK", "CRITICAL", f"Unknown patient_id={r['patient_id']}.")
        elif r["department_id"] not in valid_depts:
            add_q("visits", vid, "HIS_OPD", "INVALID_DEPARTMENT_FK", "CRITICAL", f"Unknown department_id={r['department_id']}.")
        elif pd.notna(r["appointment_id"]) and str(r["appointment_id"]).strip() and r["appointment_id"] not in valid_appts:
            add_q("visits", vid, "HIS_OPD", "UNMATCHED_APPOINTMENT_FK", "WARNING",
                  f"appointment_id={r['appointment_id']} not found; quarantined to preserve FK integrity.")
        elif (
            pd.notna(r["consultation_start"])
            and pd.notna(r["consultation_end"])
            and str(r["consultation_end"]) < str(r["consultation_start"])
        ):
            # Incident 19!
            add_q("visits", vid, "HIS_OPD", "INVALID_CHRONOLOGY_CONSULTATION", "CRITICAL",
                  f"consultation_end ({r['consultation_end']}) < consultation_start ({r['consultation_start']}).")
        else:
            rec = r.to_dict()
            rec["canonical_patient_key"] = pid_to_cpk[r["patient_id"]]
            if pd.isna(rec["appointment_id"]) or str(rec["appointment_id"]).strip() == "":
                rec["appointment_id"] = None
            keep_vis.append(rec)
    cleaned["visit"] = pd.DataFrame(keep_vis)
    valid_visits = set(cleaned["visit"]["visit_id"])

    # 6. Lab Orders
    lab = normalize_columns(raw_dfs["lab_orders"])
    for col in ("ordered_at", "sample_collected_at", "result_ready_at", "updated_at"):
        lab[col] = lab[col].apply(parse_timestamp)
    lab_dups = lab[lab.duplicated(subset=["lab_order_id"], keep="first")]
    for _, r in lab_dups.iterrows():
        add_q("lab_orders", r["lab_order_id"], "LIS_LAB", "DUPLICATE_BUSINESS_KEY", "WARNING", "Duplicate lab_order_id deduplicated.")
    lab = lab.sort_values("updated_at", na_position="first").drop_duplicates(subset=["lab_order_id"], keep="last").copy()

    keep_lab = []
    for _, r in lab.iterrows():
        lid = r["lab_order_id"]
        if pd.isna(r["visit_id"]) or r["visit_id"] not in valid_visits:
            add_q("lab_orders", lid, "LIS_LAB", "INVALID_VISIT_FK", "CRITICAL", f"Missing/invalid visit_id={r['visit_id']}.")
        elif pd.notna(r["result_ready_at"]) and pd.notna(r["ordered_at"]) and str(r["result_ready_at"]) < str(r["ordered_at"]):
            add_q("lab_orders", lid, "LIS_LAB", "INVALID_CHRONOLOGY_LAB", "CRITICAL",
                  f"result_ready_at ({r['result_ready_at']}) < ordered_at ({r['ordered_at']}).")
        else:
            keep_lab.append(r.to_dict())
    cleaned["lab_order"] = pd.DataFrame(keep_lab)

    # 7. Prescriptions
    rx = normalize_columns(raw_dfs["prescriptions"])
    rx["prescribed_at"] = rx["prescribed_at"].apply(parse_timestamp)
    rx_dups = rx[rx.duplicated(subset=["prescription_id"], keep="first")]
    for _, r in rx_dups.iterrows():
        add_q("prescriptions", r["prescription_id"], "HIS_EHR", "DUPLICATE_BUSINESS_KEY", "WARNING", "Duplicate prescription_id deduplicated.")
    rx = rx.drop_duplicates(subset=["prescription_id"], keep="first").copy()

    keep_rx = []
    rx_med_map: Dict[str, str] = {}
    for _, r in rx.iterrows():
        rid = r["prescription_id"]
        qty = pd.to_numeric(r["prescribed_quantity"], errors="coerce")
        if r["visit_id"] not in valid_visits:
            add_q("prescriptions", rid, "HIS_EHR", "INVALID_VISIT_FK", "CRITICAL", f"Unknown visit_id={r['visit_id']}.")
        elif pd.isna(qty) or qty <= 0:
            add_q("prescriptions", rid, "HIS_EHR", "INVALID_PRESCRIBED_QUANTITY", "CRITICAL",
                  f"Invalid prescribed_quantity={r['prescribed_quantity']}.")
        else:
            rec = r.to_dict()
            rec["prescribed_quantity"] = int(qty)
            keep_rx.append(rec)
            rx_med_map[rid] = str(r["medicine_code"]).strip()
    cleaned["prescription"] = pd.DataFrame(keep_rx)

    # 8. Pharmacy Dispensing (Incident 16 checks!)
    disp = normalize_columns(raw_dfs["pharmacy_dispensing"])
    disp["dispensed_at"] = disp["dispensed_at"].apply(parse_timestamp)
    disp_dups = disp[disp.duplicated(subset=["dispense_id"], keep="first")]
    for _, r in disp_dups.iterrows():
        add_q("pharmacy_dispensing", r["dispense_id"], "PHARMACY_POS", "DUPLICATE_BUSINESS_KEY", "WARNING", "Duplicate dispense_id deduplicated.")
    disp = disp.drop_duplicates(subset=["dispense_id"], keep="first").copy()

    keep_disp = []
    for _, r in disp.iterrows():
        did = r["dispense_id"]
        rid = r["prescription_id"]
        med = str(r["medicine_code"]).strip()
        if rid not in rx_med_map:
            add_q("pharmacy_dispensing", did, "PHARMACY_POS", "UNMATCHED_PRESCRIPTION_FK", "CRITICAL",
                  f"prescription_id={rid} does not exist.")
        elif rx_med_map[rid] != med:
            add_q("pharmacy_dispensing", did, "PHARMACY_POS", "MEDICINE_CODE_MISMATCH", "CRITICAL",
                  f"Expected {rx_med_map[rid]} for {rid}, got {med}.")
        else:
            keep_disp.append(r.to_dict())
    cleaned["pharmacy_dispensing"] = pd.DataFrame(keep_disp)

    # 9. Admissions & Discharge (Incident 19 checks!)
    adm = normalize_columns(raw_dfs["admissions_discharge"])
    for col in ("admitted_at", "discharged_at"):
        adm[col] = adm[col].apply(parse_timestamp)
    adm = adm.drop_duplicates(subset=["admission_id"], keep="first").copy()

    keep_adm = []
    for _, r in adm.iterrows():
        aid = r["admission_id"]
        if pd.isna(r["visit_id"]) or r["visit_id"] not in valid_visits:
            add_q("admissions_discharge", aid, "IPD_ADT", "INVALID_VISIT_FK", "CRITICAL", f"Missing/invalid visit_id={r['visit_id']}.")
        elif r["patient_id"] not in pid_to_cpk:
            add_q("admissions_discharge", aid, "IPD_ADT", "INVALID_PATIENT_FK", "CRITICAL", f"Unknown patient_id={r['patient_id']}.")
        elif pd.notna(r["discharged_at"]) and pd.notna(r["admitted_at"]) and str(r["discharged_at"]) < str(r["admitted_at"]):
            add_q("admissions_discharge", aid, "IPD_ADT", "INVALID_CHRONOLOGY_ADMISSION", "CRITICAL",
                  f"discharged_at ({r['discharged_at']}) < admitted_at ({r['admitted_at']}).")
        else:
            rec = r.to_dict()
            rec["canonical_patient_key"] = pid_to_cpk[r["patient_id"]]
            keep_adm.append(rec)
    cleaned["admission"] = pd.DataFrame(keep_adm)

    # 10. Bills (dedup keeping latest revision by updated_at + correct math check)
    bill = normalize_columns(raw_dfs["bills"])
    bill["bill_date"] = bill["bill_date"].apply(lambda x: parse_timestamp(x, date_only=True))
    bill["updated_at"] = bill["updated_at"].apply(parse_timestamp)
    bill_dups = bill[bill.duplicated(subset=["bill_id"], keep="last")]
    for _, r in bill_dups.iterrows():
        add_q("bills", r["bill_id"], "BILLING_SYS", "DUPLICATE_OR_SUPERSEDED_BILL", "WARNING",
              f"Earlier/duplicate version of bill_id={r['bill_id']} superseded by latest revision.")
    bill = bill.sort_values("updated_at", na_position="first").drop_duplicates(subset=["bill_id"], keep="last").copy()

    keep_bill = []
    for _, r in bill.iterrows():
        bid = r["bill_id"]
        if r["visit_id"] not in valid_visits:
            add_q("bills", bid, "BILLING_SYS", "INVALID_VISIT_FK", "CRITICAL", f"Unknown visit_id={r['visit_id']}.")
            continue
        expected_net = round(
            float(r["consultation_charge"]) + float(r["lab_charge"]) + float(r["pharmacy_charge"]) - float(r["discount"]),
            2,
        )
        stored_net = round(float(r["net_amount"]), 2)
        rec = r.to_dict()
        rec["calculated_net_amount"] = expected_net
        rec["net_amount_variance"] = round(stored_net - expected_net, 2)
        if abs(rec["net_amount_variance"]) > 0.01:
            add_q("bills", bid, "BILLING_SYS", "BILL_TOTAL_MISMATCH", "WARNING",
                  f"Stored net_amount={stored_net} != calculated={expected_net} (corrected in staging).")
            rec["net_amount"] = expected_net
            rec["bill_status"] = "CORRECTED"
        keep_bill.append(rec)
    cleaned["bill"] = pd.DataFrame(keep_bill)
    valid_bills = set(cleaned["bill"]["bill_id"])

    # 11. Payments (dedup txn_ref, reject negative amounts & orphan bills)
    pay = normalize_columns(raw_dfs["payments"])
    pay["payment_datetime"] = pay["payment_datetime"].apply(parse_timestamp)
    pay["updated_at"] = pay["updated_at"].apply(parse_timestamp)
    pay_dups = pay[pay.duplicated(subset=["transaction_reference"], keep="first")]
    for _, r in pay_dups.iterrows():
        add_q("payments", r["payment_id"], "PAYMENT_GW", "DUPLICATE_TRANSACTION_KEY", "CRITICAL",
              f"Duplicate transaction_reference={r['transaction_reference']} prevented from double-counting.")
    pay = pay.drop_duplicates(subset=["transaction_reference"], keep="first").copy()
    pay = pay.drop_duplicates(subset=["payment_id"], keep="first").copy()

    keep_pay = []
    for _, r in pay.iterrows():
        pid = r["payment_id"]
        amt = float(r["amount"])
        if amt <= 0:
            add_q("payments", pid, "PAYMENT_GW", "NEGATIVE_PAYMENT_AMOUNT", "CRITICAL", f"Invalid payment amount={amt}.")
        elif r["bill_id"] not in valid_bills:
            add_q("payments", pid, "PAYMENT_GW", "ORPHAN_PAYMENT_BILL_FK", "CRITICAL", f"Unknown bill_id={r['bill_id']}.")
        else:
            keep_pay.append(r.to_dict())
    cleaned["payment"] = pd.DataFrame(keep_pay)

    quarantine_df = pd.DataFrame(
        quarantine_rows,
        columns=["source_table", "source_record_id", "source_system", "reason_code", "severity", "details"],
    )
    return cleaned, quarantine_df
