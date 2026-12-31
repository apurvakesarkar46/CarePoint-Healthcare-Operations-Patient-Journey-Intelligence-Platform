"""Extension A — SCD Type 2 History Manager.

Owner: Zaid (Student 2 — MySQL Warehouse, Schema, Constraints & Extensions)
Tracks historical attribute changes for Patient, Department, and Doctor using
effective_from, effective_to, and current_flag ('Y'/'N').
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict

from .db_adapter import WarehouseDB


def _now_str(override: str | None = None) -> str:
    return override or datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def apply_patient_scd2(
    db: WarehouseDB,
    canonical_patient_key: str,
    city: str | None,
    phone_token: str | None,
    gender_code: str,
    effective_from: str | None = None,
    change_reason: str = "SOURCE_UPDATE",
) -> str:
    ts = _now_str(effective_from)
    curr = db.execute(
        """SELECT patient_hist_sk, city, phone_token, gender_code
           FROM patient_scd2
           WHERE canonical_patient_key = ? AND current_flag = 'Y'""",
        (canonical_patient_key,),
    ).fetchone()

    if curr is None:
        db.execute(
            """INSERT INTO patient_scd2
               (canonical_patient_key, city, phone_token, gender_code, effective_from, effective_to, current_flag, change_reason)
               VALUES (?, ?, ?, ?, ?, NULL, 'Y', ?)""",
            (canonical_patient_key, city, phone_token, gender_code, ts, "INITIAL_LOAD"),
        )
        return "INSERTED"

    sk, old_city, old_phone, old_gender = tuple(curr)
    if (old_city, old_phone, old_gender) == (city, phone_token, gender_code):
        return "UNCHANGED"

    db.execute(
        "UPDATE patient_scd2 SET effective_to = ?, current_flag = 'N' WHERE patient_hist_sk = ?",
        (ts, sk),
    )
    db.execute(
        """INSERT INTO patient_scd2
           (canonical_patient_key, city, phone_token, gender_code, effective_from, effective_to, current_flag, change_reason)
           VALUES (?, ?, ?, ?, ?, NULL, 'Y', ?)""",
        (canonical_patient_key, city, phone_token, gender_code, ts, change_reason),
    )
    return "VERSIONED"


def apply_department_scd2(
    db: WarehouseDB,
    department_id: str,
    department_name: str,
    department_type: str,
    active_flag: str,
    effective_from: str | None = None,
    change_reason: str = "SOURCE_UPDATE",
) -> str:
    ts = _now_str(effective_from)
    curr = db.execute(
        """SELECT dept_hist_sk, department_name, department_type, active_flag
           FROM department_scd2
           WHERE department_id = ? AND current_flag = 'Y'""",
        (department_id,),
    ).fetchone()

    if curr is None:
        db.execute(
            """INSERT INTO department_scd2
               (department_id, department_name, department_type, active_flag, effective_from, effective_to, current_flag, change_reason)
               VALUES (?, ?, ?, ?, ?, NULL, 'Y', ?)""",
            (department_id, department_name, department_type, active_flag, ts, "INITIAL_LOAD"),
        )
        return "INSERTED"

    sk, old_name, old_type, old_active = tuple(curr)
    if (old_name, old_type, old_active) == (department_name, department_type, active_flag):
        return "UNCHANGED"

    db.execute(
        "UPDATE department_scd2 SET effective_to = ?, current_flag = 'N' WHERE dept_hist_sk = ?",
        (ts, sk),
    )
    db.execute(
        """INSERT INTO department_scd2
           (department_id, department_name, department_type, active_flag, effective_from, effective_to, current_flag, change_reason)
           VALUES (?, ?, ?, ?, ?, NULL, 'Y', ?)""",
        (department_id, department_name, department_type, active_flag, ts, change_reason),
    )
    return "VERSIONED"


def seed_initial_scd2(db: WarehouseDB) -> Dict[str, int]:
    counts = {"patient_scd2": 0, "department_scd2": 0, "doctor_scd2": 0}
    if db.row_count("patient_scd2") == 0:
        pats = db.query_df("SELECT canonical_patient_key, city, phone_token, gender_code, updated_at FROM patient")
        for _, r in pats.iterrows():
            apply_patient_scd2(
                db, r["canonical_patient_key"], r["city"], r["phone_token"],
                r["gender_code"], r["updated_at"], "INITIAL_LOAD"
            )
            counts["patient_scd2"] += 1
    if db.row_count("department_scd2") == 0:
        depts = db.query_df("SELECT department_id, department_name, department_type, active_flag, updated_at FROM department")
        for _, r in depts.iterrows():
            apply_department_scd2(
                db, r["department_id"], r["department_name"], r["department_type"],
                r["active_flag"], r["updated_at"], "INITIAL_LOAD"
            )
            counts["department_scd2"] += 1
    if db.row_count("doctor_scd2") == 0:
        docs = db.query_df("SELECT doctor_id, department_id, specialty, active_flag, updated_at FROM doctor")
        for _, r in docs.iterrows():
            db.execute(
                """INSERT INTO doctor_scd2
                   (doctor_id, department_id, specialty, active_flag, effective_from, effective_to, current_flag, change_reason)
                   VALUES (?, ?, ?, ?, ?, NULL, 'Y', 'INITIAL_LOAD')""",
                (r["doctor_id"], r["department_id"], r["specialty"], r["active_flag"], r["updated_at"]),
            )
            counts["doctor_scd2"] += 1
    db.commit()
    return counts
