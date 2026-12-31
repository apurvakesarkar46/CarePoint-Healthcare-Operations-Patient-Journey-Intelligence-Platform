"""Synthetic Dataset Generator for CarePoint Multi-Specialty Hospital Network.

Owner: Apurva (Student 1 — Data Discovery, Identity Resolution & Cleaning)
Generates 11 realistic CSV source datasets exceeding hackathon scale targets
with deliberate data-quality defects (duplicates, nulls, invalid FKs, format
inconsistencies, status variants, invalid chronology, financial mismatches)
plus Day-2 incremental, incident-card, and CDC JSON feeds.

Zero real PII is generated: names and phones are synthetic tokens only.
"""

from __future__ import annotations

import json
import os
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

SEED = 20261010
BASE_DATE = datetime(2026, 11, 1, 8, 0, 0)


def _rand_dt(rng: random.Random, start_day: int, end_day: int, h_min: int = 8, h_max: int = 19) -> datetime:
    day = rng.randint(start_day, end_day)
    hour = rng.randint(h_min, h_max)
    minute = rng.randint(0, 59)
    return BASE_DATE.replace(hour=0, minute=0, second=0) + timedelta(days=day, hours=hour, minutes=minute)


def _format_mixed_date(rng: random.Random, dt: datetime, dirty_prob: float = 0.08) -> str:
    if rng.random() < dirty_prob:
        fmt = rng.choice(["%d/%m/%Y %H:%M", "%d-%b-%Y %H:%M:%S", "%Y/%m/%d %H:%M"])
        return dt.strftime(fmt)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _format_mixed_dob(rng: random.Random, dt: datetime, dirty_prob: float = 0.07) -> str:
    if rng.random() < dirty_prob:
        fmt = rng.choice(["%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"])
        return dt.strftime(fmt)
    return dt.strftime("%Y-%m-%d")


def generate_departments(raw_dir: Path) -> pd.DataFrame:
    rows = [
        ("DEPT01", "General Medicine OPD", "OPD", "Y", "2025-01-01 00:00:00"),
        ("DEPT02", "Cardiology", "OPD", "Y", "2025-01-01 00:00:00"),
        ("DEPT03", "Orthopedics", "OPD", "Y", "2025-01-01 00:00:00"),
        ("DEPT04", "Pediatrics", "OPD", "Y", "2025-01-01 00:00:00"),
        ("DEPT05", "Emergency & Trauma", "EMERGENCY", "Y", "2025-01-01 00:00:00"),
        ("DEPT06", "Inpatient Ward Wing", "IPD", "Y", "2025-01-01 00:00:00"),
        ("DEPT07", "Diagnostic Laboratory", "LAB", "Y", "2025-01-01 00:00:00"),
        ("DEPT08", "Central Pharmacy", "PHARMACY", "Y", "2025-01-01 00:00:00"),
        ("DEPT09", "Revenue & Billing", "BILLING", "Y", "2025-01-01 00:00:00"),
        ("DEPT10", "Radiology Legacy", "DIAGNOSTICS", "N", "2025-06-15 00:00:00"),  # Inactive
    ]
    df = pd.DataFrame(
        rows,
        columns=["department_id", "department_name", "department_type", "active_flag", "updated_at"],
    )
    df.to_csv(raw_dir / "department_master.csv", index=False)
    return df


def generate_doctors(raw_dir: Path, rng: random.Random) -> pd.DataFrame:
    specialties = {
        "DEPT01": "Internal Medicine",
        "DEPT02": "Cardiology",
        "DEPT03": "Orthopedics",
        "DEPT04": "Pediatrics",
        "DEPT05": "Emergency Medicine",
        "DEPT06": "Hospitalist IPD",
        "DEPT07": "Pathology",
        "DEPT08": "Clinical Pharmacy",
        "DEPT09": "Health Finance",
    }
    rows = []
    idx = 1
    for dept_id, spec in specialties.items():
        count = 6 if dept_id in ("DEPT01", "DEPT02", "DEPT03", "DEPT05") else 4
        for _ in range(count):
            rows.append(
                {
                    "doctor_id": f"DOC{idx:03d}",
                    "doctor_token": f"DR_TOKEN_{idx:03d}",
                    "department_id": dept_id,
                    "specialty": spec,
                    "active_flag": "Y" if rng.random() > 0.04 else "N",
                    "updated_at": "2026-10-15 09:00:00",
                }
            )
            idx += 1
    df = pd.DataFrame(rows)
    df.to_csv(raw_dir / "doctor_master.csv", index=False)
    return df


def generate_patients(raw_dir: Path, rng: random.Random, n_unique: int = 5000) -> Tuple[pd.DataFrame, List[str]]:
    cities = ["Bengaluru", "Mumbai", "Pune", "Hyderabad", "Chennai", "Delhi", "Kolkata", "Ahmedabad"]
    city_dirty = {
        "Bengaluru": ["bengaluru", "BENGALURU", "Bangalore", " Bengaluru "],
        "Mumbai": ["mumbai", "MUMBAI ", "Bombay"],
        "Delhi": ["delhi", "New Delhi", "DELHI"],
    }
    genders = ["M", "F", "O"]
    gender_dirty = {"M": ["m", "Male", "MALE"], "F": ["f", "Female", "FEMALE"], "O": ["Other", "o"]}
    sources = ["HIS_OPD", "HIS_IPD", "ER_REG", "WEB_PORTAL"]

    rows = []
    valid_ids = []
    for i in range(1, n_unique + 1):
        pid = f"PAT{i:05d}"
        valid_ids.append(pid)
        dob_dt = datetime(1945, 1, 1) + timedelta(days=rng.randint(0, 29000))
        reg_dt = _rand_dt(rng, 0, 28)
        upd_dt = reg_dt + timedelta(hours=rng.randint(0, 72))
        city = rng.choice(cities)
        city_val = rng.choice(city_dirty[city]) if (city in city_dirty and rng.random() < 0.08) else city
        if rng.random() < 0.018:
            city_val = None
        gender = rng.choice(genders)
        gender_val = rng.choice(gender_dirty[gender]) if rng.random() < 0.09 else gender
        if rng.random() < 0.012:
            gender_val = None
        phone_tok = f"PH_{100000 + i:06d}" if rng.random() > 0.025 else None

        rows.append(
            {
                "patient_id": pid,
                "name_token": f"NAME_TOK_{i:05d}",
                "dob": _format_mixed_dob(rng, dob_dt),
                "gender_code": gender_val,
                "phone_token": phone_tok,
                "city": city_val,
                "registration_date": reg_dt.strftime("%Y-%m-%d"),
                "updated_at": _format_mixed_date(rng, upd_dt, dirty_prob=0.05),
                "source_system": rng.choice(sources),
            }
        )

    # 120 exact duplicate patient_id rows (same person re-exported with newer updated_at)
    for dup_i in range(120):
        base = dict(rows[rng.randint(0, n_unique - 1)])
        base["updated_at"] = (BASE_DATE + timedelta(days=29, hours=rng.randint(1, 12))).strftime("%Y-%m-%d %H:%M:%S")
        base["source_system"] = "HIS_OPD"
        rows.append(base)

    # 95 alternate-ID duplicates representing the SAME person (matching dob + gender_code + phone_token)
    for j in range(95):
        base = rows[j]
        if base["phone_token"] is None:
            continue
        rows.append(
            {
                "patient_id": f"ERPAT{j + 1:04d}",
                "name_token": base["name_token"],
                "dob": base["dob"],
                "gender_code": base["gender_code"],
                "phone_token": base["phone_token"],
                "city": base["city"],
                "registration_date": (BASE_DATE + timedelta(days=rng.randint(5, 25))).strftime("%Y-%m-%d"),
                "updated_at": (BASE_DATE + timedelta(days=26, hours=rng.randint(1, 8))).strftime("%Y-%m-%d %H:%M:%S"),
                "source_system": "ER_REG",
            }
        )

    # 20 uncertain same-name-only records (MUST NOT merge automatically!)
    for k in range(20):
        base = rows[200 + k]
        other_dob = datetime(1960, 1, 1) + timedelta(days=rng.randint(0, 18000))
        rows.append(
            {
                "patient_id": f"AMB{k + 1:04d}",
                "name_token": base["name_token"],  # Same name_token ONLY
                "dob": other_dob.strftime("%Y-%m-%d"),
                "gender_code": "M" if base["gender_code"] in ("F", "f", "Female") else "F",
                "phone_token": f"PH_AMB_{k + 1:04d}",
                "city": rng.choice(cities),
                "registration_date": (BASE_DATE + timedelta(days=rng.randint(1, 20))).strftime("%Y-%m-%d"),
                "updated_at": (BASE_DATE + timedelta(days=22)).strftime("%Y-%m-%d %H:%M:%S"),
                "source_system": "WEB_PORTAL",
            }
        )

    # 15 Incident 13 identity collisions (same patient_id reused across two systems for DIFFERENT people!)
    for c in range(15):
        target_id = f"PAT{500 + c:05d}"
        rows.append(
            {
                "patient_id": target_id,
                "name_token": f"COLLISION_TOK_{c + 1:03d}",
                "dob": (datetime(1998, 5, 10) + timedelta(days=c * 73)).strftime("%Y-%m-%d"),
                "gender_code": "F" if c % 2 == 0 else "M",
                "phone_token": f"PH_COLL_{c + 1:04d}",
                "city": "Chennai",
                "registration_date": "2026-11-18",
                "updated_at": "2026-11-29 14:30:00",
                "source_system": "PARTNER_CLINIC",
            }
        )

    # 5 null patient_id rows (critical DQ failure test)
    for n in range(5):
        rows.append(
            {
                "patient_id": None,
                "name_token": f"NULL_PAT_{n}",
                "dob": "1985-04-12",
                "gender_code": "M",
                "phone_token": f"PH_NULL_{n}",
                "city": "Pune",
                "registration_date": "2026-11-12",
                "updated_at": "2026-11-12 10:00:00",
                "source_system": "WEB_PORTAL",
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(raw_dir / "patient_master.csv", index=False)
    return df, valid_ids


def generate_appointments(
    raw_dir: Path,
    rng: random.Random,
    patient_ids: List[str],
    doctor_df: pd.DataFrame,
    n_clean: int = 8250,
) -> Tuple[pd.DataFrame, List[dict]]:
    clinical_depts = ["DEPT01", "DEPT02", "DEPT03", "DEPT04", "DEPT05", "DEPT06"]
    dept_docs = {d: doctor_df[doctor_df["department_id"] == d]["doctor_id"].tolist() for d in clinical_depts}
    sources = ["OPD_SYS", "WEB_PORTAL", "ER_TRIAGE", "IPD_DESK", "MOBILE_APP"]
    status_pool = ["COMPLETED", "COMPLETED", "COMPLETED", "SCHEDULED", "NO_SHOW", "CANCELLED"]
    status_dirty = {
        "COMPLETED": ["completed", "Done", "COMPLETE "],
        "NO_SHOW": ["no-show", "No Show", "NOSHOW"],
        "CANCELLED": ["canceled", "Cancelled", "CANCEL"],
        "SCHEDULED": ["scheduled", "Booked"],
    }

    rows = []
    appt_meta = []
    for i in range(1, n_clean + 1):
        aid = f"APT{i:06d}"
        pid = rng.choice(patient_ids)
        dept = rng.choice(clinical_depts)
        doc = rng.choice(dept_docs[dept])
        appt_dt = _rand_dt(rng, 0, 29)
        base_status = rng.choice(status_pool)
        status_val = rng.choice(status_dirty[base_status]) if rng.random() < 0.08 else base_status
        rows.append(
            {
                "appointment_id": aid,
                "patient_id": pid,
                "department_id": dept,
                "doctor_id": doc,
                "appointment_datetime": _format_mixed_date(rng, appt_dt, dirty_prob=0.05),
                "status": status_val,
                "source_system": rng.choice(sources),
            }
        )
        appt_meta.append(
            {
                "appointment_id": aid,
                "patient_id": pid,
                "department_id": dept,
                "doctor_id": doc,
                "appt_dt": appt_dt,
                "status": base_status,
            }
        )

    # 110 duplicate appointment bookings
    for _ in range(110):
        rows.append(dict(rows[rng.randint(0, n_clean - 1)]))

    # 80 unknown patient references
    for u in range(80):
        dept = rng.choice(clinical_depts)
        rows.append(
            {
                "appointment_id": f"APT_UNK_{u + 1:04d}",
                "patient_id": f"PAT_GHOST_{u + 1:03d}",
                "department_id": dept,
                "doctor_id": rng.choice(dept_docs[dept]),
                "appointment_datetime": _rand_dt(rng, 1, 28).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "SCHEDULED",
                "source_system": "WEB_PORTAL",
            }
        )

    # 35 unknown/inactive department references
    for d in range(35):
        dept_ref = "DEPT10" if d % 2 == 0 else "DEPT99"
        rows.append(
            {
                "appointment_id": f"APT_DEPT_{d + 1:04d}",
                "patient_id": rng.choice(patient_ids),
                "department_id": dept_ref,
                "doctor_id": "DOC001",
                "appointment_datetime": _rand_dt(rng, 1, 28).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "CANCELLED",
                "source_system": "OPD_SYS",
            }
        )

    # 25 malformed status variants
    for s in range(25):
        rows.append(
            {
                "appointment_id": f"APT_BADST_{s + 1:04d}",
                "patient_id": rng.choice(patient_ids),
                "department_id": "DEPT01",
                "doctor_id": dept_docs["DEPT01"][0],
                "appointment_datetime": _rand_dt(rng, 1, 28).strftime("%Y-%m-%d %H:%M:%S"),
                "status": rng.choice(["UNKNOWN_STATE", "???", "PENDING_REVIEW_X"]),
                "source_system": "MOBILE_APP",
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(raw_dir / "appointments.csv", index=False)
    return df, appt_meta


def generate_visits(
    raw_dir: Path,
    rng: random.Random,
    appt_meta: List[dict],
    patient_ids: List[str],
) -> Tuple[pd.DataFrame, List[dict]]:
    rows = []
    visit_meta = []
    v_idx = 1

    # Convert ~88% of COMPLETED appointments and ~10% of SCHEDULED into visits
    for a in appt_meta:
        convert = (a["status"] == "COMPLETED" and rng.random() < 0.90) or (
            a["status"] == "SCHEDULED" and rng.random() < 0.18
        )
        if not convert:
            continue
        vid = f"VIS{v_idx:06d}"
        v_idx += 1
        wait_min = rng.randint(5, 75)
        cons_min = rng.randint(8, 42)
        checkin = a["appt_dt"] + timedelta(minutes=rng.randint(-10, 15))
        c_start = checkin + timedelta(minutes=wait_min)
        c_end = c_start + timedelta(minutes=cons_min)
        v_status = "COMPLETED" if rng.random() > 0.04 else "IN_PROGRESS"

        rows.append(
            {
                "visit_id": vid,
                "appointment_id": a["appointment_id"],
                "patient_id": a["patient_id"],
                "department_id": a["department_id"],
                "checkin_time": checkin.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_start": c_start.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_end": c_end.strftime("%Y-%m-%d %H:%M:%S") if v_status == "COMPLETED" else None,
                "visit_status": v_status,
            }
        )
        visit_meta.append(
            {
                "visit_id": vid,
                "patient_id": a["patient_id"],
                "department_id": a["department_id"],
                "checkin": checkin,
                "c_end": c_end,
            }
        )

    # Walk-in / Emergency visits without appointments (target ~1,000+ walk-ins so total > 6,400)
    target_walkins = max(900, 6420 - len(rows))
    for _ in range(target_walkins):
        vid = f"VIS{v_idx:06d}"
        v_idx += 1
        pid = rng.choice(patient_ids)
        dept = rng.choice(["DEPT05", "DEPT01", "DEPT03", "DEPT06"])
        checkin = _rand_dt(rng, 0, 29, 0, 23)
        c_start = checkin + timedelta(minutes=rng.randint(3, 55))
        c_end = c_start + timedelta(minutes=rng.randint(10, 50))
        rows.append(
            {
                "visit_id": vid,
                "appointment_id": None,
                "patient_id": pid,
                "department_id": dept,
                "checkin_time": checkin.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_start": c_start.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_end": c_end.strftime("%Y-%m-%d %H:%M:%S"),
                "visit_status": "COMPLETED",
            }
        )
        visit_meta.append(
            {
                "visit_id": vid,
                "patient_id": pid,
                "department_id": dept,
                "checkin": checkin,
                "c_end": c_end,
            }
        )

    # 30 visits with invalid appointment references
    for u in range(30):
        vid = f"VIS_ORPH_{u + 1:04d}"
        checkin = _rand_dt(rng, 2, 27)
        c_start = checkin + timedelta(minutes=12)
        c_end = c_start + timedelta(minutes=18)
        rows.append(
            {
                "visit_id": vid,
                "appointment_id": f"APT_MISSING_{u + 1:03d}",
                "patient_id": rng.choice(patient_ids),
                "department_id": "DEPT01",
                "checkin_time": checkin.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_start": c_start.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_end": c_end.strftime("%Y-%m-%d %H:%M:%S"),
                "visit_status": "COMPLETED",
            }
        )

    # 28 visits with INVALID chronology (Incident 19: consultation_end < consultation_start)
    for t in range(28):
        vid = f"VIS_TIME_{t + 1:04d}"
        checkin = _rand_dt(rng, 2, 27)
        c_start = checkin + timedelta(minutes=30)
        c_end = c_start - timedelta(minutes=rng.randint(10, 45))  # Impossible!
        rows.append(
            {
                "visit_id": vid,
                "appointment_id": None,
                "patient_id": rng.choice(patient_ids),
                "department_id": rng.choice(["DEPT01", "DEPT02", "DEPT05"]),
                "checkin_time": checkin.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_start": c_start.strftime("%Y-%m-%d %H:%M:%S"),
                "consultation_end": c_end.strftime("%Y-%m-%d %H:%M:%S"),
                "visit_status": "COMPLETED",
            }
        )

    # 25 duplicate visit rows
    for _ in range(25):
        rows.append(dict(rows[rng.randint(0, 4000)]))

    df = pd.DataFrame(rows)
    df.to_csv(raw_dir / "visits.csv", index=False)
    return df, visit_meta


def generate_lab_orders(raw_dir: Path, rng: random.Random, visit_meta: List[dict]) -> pd.DataFrame:
    tests = ["CBC", "LFT", "KFT", "HBA1C", "LIPID", "TSH", "CRP", "TROPI", "URINE", "XRAY_CHEST"]
    rows = []
    idx = 1
    sampled_visits = rng.sample(visit_meta, k=min(4050, len(visit_meta)))
    for v in sampled_visits:
        lid = f"LAB{idx:06d}"
        idx += 1
        ordered = v["c_end"] - timedelta(minutes=rng.randint(0, 10))
        collected = ordered + timedelta(minutes=rng.randint(15, 120))
        r = rng.random()
        if r < 0.78:
            tat_hours = rng.uniform(1.5, 18.0)
            ready = collected + timedelta(hours=tat_hours)
            status = "RESULT_READY"
        elif r < 0.90:
            # Late result (>24h TAT warning)
            tat_hours = rng.uniform(25.0, 96.0)
            ready = collected + timedelta(hours=tat_hours)
            status = "RESULT_READY"
        else:
            ready = None
            status = "PENDING"
            # Some pending older than threshold
            if rng.random() < 0.55:
                ordered = BASE_DATE + timedelta(days=rng.randint(1, 20), hours=9)
                collected = ordered + timedelta(hours=1)
        rows.append(
            {
                "lab_order_id": lid,
                "visit_id": v["visit_id"],
                "test_code": rng.choice(tests),
                "ordered_at": ordered.strftime("%Y-%m-%d %H:%M:%S"),
                "sample_collected_at": collected.strftime("%Y-%m-%d %H:%M:%S"),
                "result_ready_at": ready.strftime("%Y-%m-%d %H:%M:%S") if ready else None,
                "lab_status": status,
                "updated_at": (ready or collected).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # 65 missing/invalid visit links
    for m in range(65):
        ordered = _rand_dt(rng, 2, 27)
        rows.append(
            {
                "lab_order_id": f"LAB_ORPH_{m + 1:04d}",
                "visit_id": f"VIS_GHOST_{m + 1:03d}" if m % 2 == 0 else None,
                "test_code": rng.choice(tests),
                "ordered_at": ordered.strftime("%Y-%m-%d %H:%M:%S"),
                "sample_collected_at": (ordered + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),
                "result_ready_at": None,
                "lab_status": "PENDING",
                "updated_at": ordered.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # 30 duplicate lab orders
    for _ in range(30):
        rows.append(dict(rows[rng.randint(0, 3500)]))

    # 20 invalid lab timestamp orders (result before ordered)
    for k in range(20):
        ordered = _rand_dt(rng, 5, 25)
        rows.append(
            {
                "lab_order_id": f"LAB_TIME_{k + 1:04d}",
                "visit_id": visit_meta[k]["visit_id"],
                "test_code": rng.choice(tests),
                "ordered_at": ordered.strftime("%Y-%m-%d %H:%M:%S"),
                "sample_collected_at": (ordered + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
                "result_ready_at": (ordered - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"),
                "lab_status": "RESULT_READY",
                "updated_at": ordered.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(raw_dir / "lab_orders.csv", index=False)
    return df


def generate_prescriptions_and_pharmacy(
    raw_dir: Path,
    rng: random.Random,
    visit_meta: List[dict],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    medicines = ["MED101", "MED102", "MED103", "MED104", "MED105", "MED106", "MED107", "MED108", "MED109", "MED110"]
    rx_rows = []
    disp_rows = []
    rx_idx = 1
    d_idx = 1

    sampled_visits = rng.sample(visit_meta, k=min(4700, len(visit_meta)))
    valid_rx = []
    for v in sampled_visits:
        rid = f"RX{rx_idx:06d}"
        rx_idx += 1
        med = rng.choice(medicines)
        qty = rng.choice([5, 10, 14, 15, 20, 30])
        p_at = v["c_end"] + timedelta(minutes=rng.randint(1, 15))
        rx_rows.append(
            {
                "prescription_id": rid,
                "visit_id": v["visit_id"],
                "medicine_code": med,
                "prescribed_quantity": qty,
                "prescribed_at": p_at.strftime("%Y-%m-%d %H:%M:%S"),
                "prescription_status": "ACTIVE",
            }
        )
        valid_rx.append((rid, med, qty, p_at))

    # Duplicate prescriptions (45)
    for _ in range(45):
        rx_rows.append(dict(rx_rows[rng.randint(0, 4000)]))

    # Invalid quantities (35: zero or negative)
    for q in range(35):
        v = rng.choice(visit_meta)
        rx_rows.append(
            {
                "prescription_id": f"RX_BADQ_{q + 1:04d}",
                "visit_id": v["visit_id"],
                "medicine_code": rng.choice(medicines),
                "prescribed_quantity": rng.choice([0, -5, -10]),
                "prescribed_at": (v["c_end"] + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
                "prescription_status": "ACTIVE",
            }
        )

    # Missing visit link (20)
    for m in range(20):
        rx_rows.append(
            {
                "prescription_id": f"RX_ORPH_{m + 1:04d}",
                "visit_id": f"VIS_NOEXIST_{m + 1:03d}",
                "medicine_code": rng.choice(medicines),
                "prescribed_quantity": 10,
                "prescribed_at": _rand_dt(rng, 2, 27).strftime("%Y-%m-%d %H:%M:%S"),
                "prescription_status": "CANCELLED",
            }
        )

    # Pharmacy dispensing aligned to valid_rx with controlled anomalies
    for rid, med, qty, p_at in valid_rx:
        roll = rng.random()
        if roll < 0.06:
            continue  # Un-dispensed prescription (prescribed without dispensing)
        elif roll < 0.16:
            d_qty = max(1, qty - rng.randint(1, max(1, qty // 2)))  # Partial dispensing
            d_status = "PARTIAL"
        elif roll < 0.21:
            d_qty = qty + rng.randint(2, 10)  # Excess/over dispensing
            d_status = "DISPENSED"
        else:
            d_qty = qty
            d_status = "DISPENSED"

        disp_rows.append(
            {
                "dispense_id": f"DSP{d_idx:06d}",
                "prescription_id": rid,
                "medicine_code": med,
                "dispensed_quantity": d_qty,
                "dispensed_at": (p_at + timedelta(minutes=rng.randint(10, 180))).strftime("%Y-%m-%d %H:%M:%S"),
                "dispense_status": d_status,
            }
        )
        d_idx += 1

    # Incident 16: Medicine code mismatch (30 rows)
    for mm in range(30):
        rid, med, qty, p_at = valid_rx[mm]
        wrong_med = rng.choice([x for x in medicines if x != med])
        disp_rows.append(
            {
                "dispense_id": f"DSP_MISM_{mm + 1:04d}",
                "prescription_id": rid,
                "medicine_code": wrong_med,
                "dispensed_quantity": qty,
                "dispensed_at": (p_at + timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M:%S"),
                "dispense_status": "DISPENSED",
            }
        )

    # Incident 16: Unmatched / orphan prescription references (40 rows)
    for um in range(40):
        disp_rows.append(
            {
                "dispense_id": f"DSP_ORPH_{um + 1:04d}",
                "prescription_id": f"RX_GHOST_{um + 1:03d}",
                "medicine_code": rng.choice(medicines),
                "dispensed_quantity": 10,
                "dispensed_at": _rand_dt(rng, 2, 27).strftime("%Y-%m-%d %H:%M:%S"),
                "dispense_status": "DISPENSED",
            }
        )

    # Duplicate dispense records (20)
    for _ in range(20):
        disp_rows.append(dict(disp_rows[rng.randint(0, 3500)]))

    rx_df = pd.DataFrame(rx_rows)
    disp_df = pd.DataFrame(disp_rows)
    rx_df.to_csv(raw_dir / "prescriptions.csv", index=False)
    disp_df.to_csv(raw_dir / "pharmacy_dispensing.csv", index=False)
    return rx_df, disp_df


def generate_admissions(
    raw_dir: Path,
    rng: random.Random,
    visit_meta: List[dict],
    patient_ids: List[str],
) -> pd.DataFrame:
    wards = ["WARD_A1", "WARD_A2", "WARD_B1", "WARD_ICU", "WARD_PED", "WARD_ORTHO"]
    ipd_candidates = [v for v in visit_meta if v["department_id"] in ("DEPT05", "DEPT06", "DEPT02", "DEPT03")]
    chosen = rng.sample(ipd_candidates, k=min(1340, len(ipd_candidates)))
    rows = []
    idx = 1
    for v in chosen:
        aid = f"ADM{idx:05d}"
        idx += 1
        admitted = v["c_end"] + timedelta(minutes=rng.randint(15, 90))
        roll = rng.random()
        if roll < 0.14:
            discharged = None
            status = "ADMITTED"
        else:
            stay_hours = rng.randint(18, 192)
            discharged = admitted + timedelta(hours=stay_hours)
            status = "DISCHARGED"
        rows.append(
            {
                "admission_id": aid,
                "patient_id": v["patient_id"],
                "visit_id": v["visit_id"],
                "ward_id": rng.choice(wards),
                "admitted_at": admitted.strftime("%Y-%m-%d %H:%M:%S"),
                "discharged_at": discharged.strftime("%Y-%m-%d %H:%M:%S") if discharged else None,
                "discharge_status": status,
            }
        )

    # 30 missing visit links
    for m in range(30):
        admitted = _rand_dt(rng, 2, 26)
        rows.append(
            {
                "admission_id": f"ADM_ORPH_{m + 1:04d}",
                "patient_id": rng.choice(patient_ids),
                "visit_id": f"VIS_ADM_MISS_{m + 1:03d}" if m % 2 == 0 else None,
                "ward_id": rng.choice(wards),
                "admitted_at": admitted.strftime("%Y-%m-%d %H:%M:%S"),
                "discharged_at": (admitted + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"),
                "discharge_status": "DISCHARGED",
            }
        )

    # 25 Incident 19 invalid stay duration (discharged_at < admitted_at)
    for k in range(25):
        v = chosen[k]
        admitted = v["c_end"] + timedelta(hours=2)
        rows.append(
            {
                "admission_id": f"ADM_TIME_{k + 1:04d}",
                "patient_id": v["patient_id"],
                "visit_id": v["visit_id"],
                "ward_id": "WARD_A1",
                "admitted_at": admitted.strftime("%Y-%m-%d %H:%M:%S"),
                "discharged_at": (admitted - timedelta(hours=rng.randint(6, 48))).strftime("%Y-%m-%d %H:%M:%S"),
                "discharge_status": "DISCHARGED",
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(raw_dir / "admissions_discharge.csv", index=False)
    return df


def generate_bills_and_payments(
    raw_dir: Path,
    rng: random.Random,
    visit_meta: List[dict],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    sampled_visits = rng.sample(visit_meta, k=min(5500, len(visit_meta)))
    bill_rows = []
    pay_rows = []
    pay_modes = ["UPI", "CARD", "CASH", "INSURANCE", "NETBANKING"]

    b_idx = 1
    p_idx = 1
    valid_bills = []

    for v in sampled_visits:
        bid = f"BILL{b_idx:06d}"
        b_idx += 1
        consult = round(rng.uniform(400, 1500), 2)
        lab_c = round(rng.uniform(0, 3200), 2) if rng.random() < 0.65 else 0.0
        pharm_c = round(rng.uniform(0, 2400), 2) if rng.random() < 0.75 else 0.0
        gross = consult + lab_c + pharm_c
        disc = round(gross * rng.choice([0.0, 0.0, 0.05, 0.10, 0.15]), 2)
        true_net = round(gross - disc, 2)
        bill_dt = v["c_end"] + timedelta(minutes=rng.randint(20, 240))

        # 2.5% incorrect bill total defect
        if rng.random() < 0.025:
            stored_net = round(true_net + rng.choice([-250.0, 175.50, 420.0]), 2)
            bill_status = "PENDING_REVIEW"
        else:
            stored_net = true_net
            bill_status = "FINALIZED"

        bill_rows.append(
            {
                "bill_id": bid,
                "visit_id": v["visit_id"],
                "bill_date": bill_dt.strftime("%Y-%m-%d"),
                "consultation_charge": consult,
                "lab_charge": lab_c,
                "pharmacy_charge": pharm_c,
                "discount": disc,
                "net_amount": stored_net,
                "bill_status": bill_status,
                "updated_at": bill_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        valid_bills.append((bid, true_net, bill_dt))

    # 60 duplicate bills
    for _ in range(60):
        bill_rows.append(dict(bill_rows[rng.randint(0, 4800)]))

    # 40 bill corrections (newer updated_at with revised net_amount)
    for c in range(40):
        b = dict(bill_rows[c])
        b["pharmacy_charge"] = round(b["pharmacy_charge"] + 350.0, 2)
        b["net_amount"] = round(b["consultation_charge"] + b["lab_charge"] + b["pharmacy_charge"] - b["discount"], 2)
        b["bill_status"] = "REVISED"
        b["updated_at"] = (BASE_DATE + timedelta(days=29, hours=18)).strftime("%Y-%m-%d %H:%M:%S")
        bill_rows.append(b)

    # Payments aligned to bills
    for bid, net_amt, bill_dt in valid_bills:
        roll = rng.random()
        if roll < 0.12:
            continue  # Unpaid bill
        elif roll < 0.24:
            # Partial payment
            amt = round(net_amt * rng.uniform(0.3, 0.7), 2)
            pay_rows.append(
                {
                    "payment_id": f"PAY{p_idx:06d}",
                    "bill_id": bid,
                    "payment_datetime": (bill_dt + timedelta(hours=rng.randint(1, 24))).strftime("%Y-%m-%d %H:%M:%S"),
                    "amount": amt,
                    "payment_mode": rng.choice(pay_modes),
                    "payment_status": "SUCCESS",
                    "transaction_reference": f"TXN_{p_idx:07d}",
                    "updated_at": (bill_dt + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            p_idx += 1
        elif roll < 0.28:
            # Overpayment (two payments or excess)
            amt = round(net_amt + rng.uniform(100, 600), 2)
            pay_rows.append(
                {
                    "payment_id": f"PAY{p_idx:06d}",
                    "bill_id": bid,
                    "payment_datetime": (bill_dt + timedelta(hours=rng.randint(1, 12))).strftime("%Y-%m-%d %H:%M:%S"),
                    "amount": amt,
                    "payment_mode": rng.choice(pay_modes),
                    "payment_status": "SUCCESS",
                    "transaction_reference": f"TXN_{p_idx:07d}",
                    "updated_at": (bill_dt + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            p_idx += 1
        elif roll < 0.34:
            # Failed payment attempt + subsequent success
            pay_rows.append(
                {
                    "payment_id": f"PAY{p_idx:06d}",
                    "bill_id": bid,
                    "payment_datetime": (bill_dt + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),
                    "amount": net_amt,
                    "payment_mode": "UPI",
                    "payment_status": "FAILED",
                    "transaction_reference": f"TXN_FAIL_{p_idx:07d}",
                    "updated_at": (bill_dt + timedelta(minutes=35)).strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            p_idx += 1
            pay_rows.append(
                {
                    "payment_id": f"PAY{p_idx:06d}",
                    "bill_id": bid,
                    "payment_datetime": (bill_dt + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                    "amount": net_amt,
                    "payment_mode": "CARD",
                    "payment_status": "SUCCESS",
                    "transaction_reference": f"TXN_{p_idx:07d}",
                    "updated_at": (bill_dt + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            p_idx += 1
        else:
            # Clean full payment (occasionally split in 2 modes)
            if rng.random() < 0.15:
                part1 = round(net_amt * 0.6, 2)
                part2 = round(net_amt - part1, 2)
                for pt, mode in [(part1, "INSURANCE"), (part2, "UPI")]:
                    pay_rows.append(
                        {
                            "payment_id": f"PAY{p_idx:06d}",
                            "bill_id": bid,
                            "payment_datetime": (bill_dt + timedelta(hours=rng.randint(1, 24))).strftime("%Y-%m-%d %H:%M:%S"),
                            "amount": pt,
                            "payment_mode": mode,
                            "payment_status": "SUCCESS",
                            "transaction_reference": f"TXN_{p_idx:07d}",
                            "updated_at": (bill_dt + timedelta(hours=4)).strftime("%Y-%m-%d %H:%M:%S"),
                        }
                    )
                    p_idx += 1
            else:
                pay_rows.append(
                    {
                        "payment_id": f"PAY{p_idx:06d}",
                        "bill_id": bid,
                        "payment_datetime": (bill_dt + timedelta(hours=rng.randint(1, 20))).strftime("%Y-%m-%d %H:%M:%S"),
                        "amount": net_amt,
                        "payment_mode": rng.choice(pay_modes),
                        "payment_status": "SUCCESS",
                        "transaction_reference": f"TXN_{p_idx:07d}",
                        "updated_at": (bill_dt + timedelta(hours=5)).strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                p_idx += 1

    # Duplicate payment rows (90 — Incident 15 simulation base)
    for _ in range(90):
        pay_rows.append(dict(pay_rows[rng.randint(0, 3500)]))

    # Orphan payments referencing missing bills (45)
    for o in range(45):
        p_dt = _rand_dt(rng, 2, 27)
        pay_rows.append(
            {
                "payment_id": f"PAY_ORPH_{o + 1:04d}",
                "bill_id": f"BILL_GHOST_{o + 1:03d}",
                "payment_datetime": p_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": round(rng.uniform(300, 1800), 2),
                "payment_mode": "UPI",
                "payment_status": "SUCCESS",
                "transaction_reference": f"TXN_ORPH_{o + 1:05d}",
                "updated_at": p_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # Negative payment amount (15 critical DQ failures)
    for neg in range(15):
        bid = valid_bills[neg][0]
        p_dt = _rand_dt(rng, 3, 25)
        pay_rows.append(
            {
                "payment_id": f"PAY_NEG_{neg + 1:04d}",
                "bill_id": bid,
                "payment_datetime": p_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": -round(rng.uniform(100, 900), 2),
                "payment_mode": "CASH",
                "payment_status": "SUCCESS",
                "transaction_reference": f"TXN_NEG_{neg + 1:05d}",
                "updated_at": p_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    bills_df = pd.DataFrame(bill_rows)
    pays_df = pd.DataFrame(pay_rows)
    bills_df.to_csv(raw_dir / "bills.csv", index=False)
    pays_df.to_csv(raw_dir / "payments.csv", index=False)
    return bills_df, pays_df


def generate_incident_and_incremental_feeds(
    inc_dir: Path,
    patient_df: pd.DataFrame,
    lab_df: pd.DataFrame,
    bills_df: pd.DataFrame,
    pays_df: pd.DataFrame,
) -> None:
    """Create Day-2 incremental feeds, incident-card payloads, and CDC JSON events."""
    # 1. Incremental Patient updates (SCD Type 2 city changes + new patients)
    pat_sample = patient_df[patient_df["patient_id"].notna()].head(12).copy()
    pat_sample["city"] = "Hyderabad"
    pat_sample["updated_at"] = "2026-12-06 10:30:00"
    new_pats = pd.DataFrame(
        [
            {
                "patient_id": f"PAT9000{i}",
                "name_token": f"NAME_TOK_INC_{i}",
                "dob": "1991-06-15",
                "gender_code": "F" if i % 2 == 0 else "M",
                "phone_token": f"PH_INC_9000{i}",
                "city": "Bengaluru",
                "registration_date": "2026-12-06",
                "updated_at": "2026-12-06 11:00:00",
                "source_system": "WEB_PORTAL",
            }
            for i in range(1, 11)
        ]
    )
    pd.concat([pat_sample, new_pats], ignore_index=True).to_csv(
        inc_dir / "patient_updates_day2.csv", index=False
    )

    # 2. Incident 14: Late laboratory results arriving after Day-1 ETL completes
    pending_labs = lab_df[lab_df["lab_status"] == "PENDING"].copy()
    pending_valid = pending_labs[pending_labs["visit_id"].astype(str).str.startswith("VIS") & ~pending_labs["visit_id"].astype(str).str.contains("GHOST")].head(25)
    pending_valid = pending_valid.copy()
    pending_valid["result_ready_at"] = "2026-12-06 12:15:00"
    pending_valid["lab_status"] = "RESULT_READY"
    pending_valid["updated_at"] = "2026-12-06 12:15:00"
    pending_valid.to_csv(inc_dir / "lab_orders_late_day2.csv", index=False)

    # 3. Incident 15: Duplicate payment file delivered twice
    dup_pays = pays_df[pays_df["payment_status"] == "SUCCESS"].head(40).copy()
    dup_pays.to_csv(inc_dir / "payments_duplicate_day2.csv", index=False)

    # 4. Incident 18: Billing correction revised after payment load
    bill_corr = bills_df[bills_df["bill_status"] == "FINALIZED"].head(15).copy()
    bill_corr["lab_charge"] = (bill_corr["lab_charge"] + 500.0).round(2)
    bill_corr["net_amount"] = (
        bill_corr["consultation_charge"]
        + bill_corr["lab_charge"]
        + bill_corr["pharmacy_charge"]
        - bill_corr["discount"]
    ).round(2)
    bill_corr["bill_status"] = "REVISED"
    bill_corr["updated_at"] = "2026-12-06 14:00:00"
    bill_corr.to_csv(inc_dir / "bills_correction_day2.csv", index=False)

    # 5. Extension B: CDC Event Stream JSON (INSERT / UPDATE / DELETE)
    cdc_events = [
        {"seq": 1001, "op": "INSERT", "entity": "patient", "event_time": "2026-12-07 09:00:00",
         "payload": {"patient_id": "PAT95001", "name_token": "CDC_TOK_1", "dob": "1988-03-11", "gender_code": "M", "phone_token": "PH_CDC_01", "city": "Mumbai", "registration_date": "2026-12-07", "updated_at": "2026-12-07 09:00:00", "source_system": "CDC_STREAM"}},
        {"seq": 1002, "op": "INSERT", "entity": "patient", "event_time": "2026-12-07 09:05:00",
         "payload": {"patient_id": "PAT95002", "name_token": "CDC_TOK_2", "dob": "1994-11-22", "gender_code": "F", "phone_token": "PH_CDC_02", "city": "Pune", "registration_date": "2026-12-07", "updated_at": "2026-12-07 09:05:00", "source_system": "CDC_STREAM"}},
        {"seq": 1003, "op": "UPDATE", "entity": "patient", "event_time": "2026-12-07 09:15:00",
         "payload": {"patient_id": "PAT95001", "city": "Delhi", "updated_at": "2026-12-07 09:15:00", "source_system": "CDC_STREAM"}},
        {"seq": 1004, "op": "UPDATE", "entity": "department", "event_time": "2026-12-07 09:20:00",
         "payload": {"department_id": "DEPT02", "department_name": "Cardiology & Vascular Center", "department_type": "OPD", "active_flag": "Y", "updated_at": "2026-12-07 09:20:00"}},
        {"seq": 1005, "op": "DELETE", "entity": "patient", "event_time": "2026-12-07 09:30:00",
         "payload": {"patient_id": "PAT95002", "updated_at": "2026-12-07 09:30:00", "reason": "SYNTHETIC_SOFT_DELETE_TEST"}},
        {"seq": 1003, "op": "UPDATE", "entity": "patient", "event_time": "2026-12-07 09:15:00",
         "payload": {"patient_id": "PAT95001", "city": "Delhi", "updated_at": "2026-12-07 09:15:00", "source_system": "CDC_STREAM"}},  # Duplicate seq test
    ]
    with open(inc_dir / "cdc_events.json", "w", encoding="utf-8") as f:
        json.dump(cdc_events, f, indent=2)


def generate_all(project_root: str | Path) -> Dict[str, int]:
    root = Path(project_root)
    raw_dir = root / "data" / "raw"
    inc_dir = root / "data" / "incident_feeds"
    raw_dir.mkdir(parents=True, exist_ok=True)
    inc_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)
    np.random.seed(SEED)

    dept_df = generate_departments(raw_dir)
    doc_df = generate_doctors(raw_dir, rng)
    pat_df, patient_ids = generate_patients(raw_dir, rng, n_unique=5000)
    appt_df, appt_meta = generate_appointments(raw_dir, rng, patient_ids, doc_df, n_clean=8250)
    visit_df, visit_meta = generate_visits(raw_dir, rng, appt_meta, patient_ids)
    lab_df = generate_lab_orders(raw_dir, rng, visit_meta)
    rx_df, disp_df = generate_prescriptions_and_pharmacy(raw_dir, rng, visit_meta)
    adm_df = generate_admissions(raw_dir, rng, visit_meta, patient_ids)
    bills_df, pays_df = generate_bills_and_payments(raw_dir, rng, visit_meta)
    generate_incident_and_incremental_feeds(inc_dir, pat_df, lab_df, bills_df, pays_df)

    return {
        "department_master": len(dept_df),
        "doctor_master": len(doc_df),
        "patient_master": len(pat_df),
        "appointments": len(appt_df),
        "visits": len(visit_df),
        "lab_orders": len(lab_df),
        "prescriptions": len(rx_df),
        "pharmacy_dispensing": len(disp_df),
        "admissions_discharge": len(adm_df),
        "bills": len(bills_df),
        "payments": len(pays_df),
    }


if __name__ == "__main__":
    counts = generate_all(Path(__file__).resolve().parents[2])
    print("Generated synthetic CarePoint datasets:")
    for k, v in counts.items():
        print(f"  - {k}: {v:,} rows")
