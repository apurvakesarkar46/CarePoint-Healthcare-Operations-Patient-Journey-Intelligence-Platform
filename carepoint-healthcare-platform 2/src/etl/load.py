"""Idempotent Load module — supports transactional batch upserts and reruns.

Owner: Adarsh (Student 3)
Rerunning the same batch NEVER duplicates business records or payment totals.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

import pandas as pd

from src.warehouse.db_adapter import WarehouseDB

TABLE_KEYS = {
    "department": ["department_id"],
    "doctor": ["doctor_id"],
    "patient": ["canonical_patient_key"],
    "patient_xref": ["source_system", "source_patient_id"],
    "appointment": ["appointment_id"],
    "visit": ["visit_id"],
    "lab_order": ["lab_order_id"],
    "prescription": ["prescription_id"],
    "pharmacy_dispensing": ["dispense_id"],
    "admission": ["admission_id"],
    "bill": ["bill_id"],
    "payment": ["payment_id"],
}

TABLE_COLUMNS = {
    "department": ["department_id", "department_name", "department_type", "active_flag", "updated_at"],
    "doctor": ["doctor_id", "doctor_token", "department_id", "specialty", "active_flag", "updated_at"],
    "patient": [
        "canonical_patient_key", "primary_patient_id", "name_token", "dob", "gender_code",
        "phone_token", "city", "registration_date", "source_system", "updated_at", "is_active", "etl_batch_id",
    ],
    "patient_xref": [
        "source_system", "source_patient_id", "canonical_patient_key",
        "match_rule", "match_confidence", "resolution_status",
    ],
    "appointment": [
        "appointment_id", "patient_id", "canonical_patient_key", "department_id",
        "doctor_id", "appointment_datetime", "status", "source_system", "etl_batch_id",
    ],
    "visit": [
        "visit_id", "appointment_id", "patient_id", "canonical_patient_key", "department_id",
        "checkin_time", "consultation_start", "consultation_end", "visit_status", "etl_batch_id",
    ],
    "lab_order": [
        "lab_order_id", "visit_id", "test_code", "ordered_at", "sample_collected_at",
        "result_ready_at", "lab_status", "updated_at", "etl_batch_id",
    ],
    "prescription": [
        "prescription_id", "visit_id", "medicine_code", "prescribed_quantity",
        "prescribed_at", "prescription_status", "etl_batch_id",
    ],
    "pharmacy_dispensing": [
        "dispense_id", "prescription_id", "medicine_code", "dispensed_quantity",
        "dispensed_at", "dispense_status", "etl_batch_id",
    ],
    "admission": [
        "admission_id", "patient_id", "canonical_patient_key", "visit_id", "ward_id",
        "admitted_at", "discharged_at", "discharge_status", "etl_batch_id",
    ],
    "bill": [
        "bill_id", "visit_id", "bill_date", "consultation_charge", "lab_charge",
        "pharmacy_charge", "discount", "net_amount", "calculated_net_amount",
        "net_amount_variance", "bill_status", "updated_at", "etl_batch_id",
    ],
    "payment": [
        "payment_id", "bill_id", "payment_datetime", "amount", "payment_mode",
        "payment_status", "transaction_reference", "updated_at", "etl_batch_id",
    ],
}

LOAD_ORDER = [
    "department",
    "doctor",
    "patient",
    "patient_xref",
    "appointment",
    "visit",
    "lab_order",
    "prescription",
    "pharmacy_dispensing",
    "admission",
    "bill",
    "payment",
]


def _clean_val(val: Any) -> Any:
    if pd.isna(val):
        return None
    if hasattr(val, "item"):
        return val.item()
    return val


def load_table_idempotent(
    db: WarehouseDB,
    table: str,
    df: pd.DataFrame,
    batch_id: str,
    logger: logging.Logger | None = None,
) -> Tuple[int, int, int]:
    """Transactionally upsert DataFrame into warehouse table.

    Returns (inserted, updated, unchanged).
    """
    if df is None or df.empty:
        return 0, 0, 0

    cols = TABLE_COLUMNS[table]
    keys = TABLE_KEYS[table]
    inserted = 0
    updated = 0
    unchanged = 0

    # Fast existing lookup for performance on 8k+ rows
    ph = db._ph()
    if len(keys) == 1:
        k = keys[0]
        existing_rows = db.query_df(f"SELECT {', '.join(cols)} FROM {table}")
        existing_map: Dict[Any, tuple] = {}
        if not existing_rows.empty:
            for r in existing_rows.itertuples(index=False, name=None):
                row_dict = dict(zip(cols, r))
                existing_map[row_dict[k]] = r
    else:
        existing_rows = db.query_df(f"SELECT {', '.join(cols)} FROM {table}")
        existing_map = {}
        if not existing_rows.empty:
            for r in existing_rows.itertuples(index=False, name=None):
                row_dict = dict(zip(cols, r))
                existing_map[tuple(row_dict[k] for k in keys)] = r

    to_insert: List[tuple] = []
    to_update: List[tuple] = []
    update_cols = [c for c in cols if c not in keys]

    try:
        for row in df.to_dict(orient="records"):
            row_with_batch = dict(row)
            if "etl_batch_id" in cols:
                row_with_batch["etl_batch_id"] = batch_id
            vals = tuple(_clean_val(row_with_batch.get(c)) for c in cols)
            key_val = vals[cols.index(keys[0])] if len(keys) == 1 else tuple(vals[cols.index(k)] for k in keys)

            if key_val not in existing_map:
                to_insert.append(vals)
                existing_map[key_val] = vals
                inserted += 1
            else:
                old_vals = existing_map[key_val]
                diff = False
                for i, c in enumerate(cols):
                    if c in ("etl_batch_id", "loaded_at"):
                        continue
                    ov, nv = old_vals[i], vals[i]
                    ov_none = ov is None or (isinstance(ov, float) and pd.isna(ov)) or str(ov).lower() in ("nan", "nat", "none")
                    nv_none = nv is None or (isinstance(nv, float) and pd.isna(nv)) or str(nv).lower() in ("nan", "nat", "none")
                    if ov_none and nv_none:
                        continue
                    if ov_none != nv_none:
                        diff = True
                        break
                    if isinstance(ov, (int, float)) and isinstance(nv, (int, float)):
                        if abs(float(ov) - float(nv)) > 1e-6:
                            diff = True
                            break
                    elif str(ov) != str(nv):
                        diff = True
                        break
                if diff:
                    u_vals = tuple(vals[cols.index(c)] for c in update_cols)
                    k_vals = (key_val,) if len(keys) == 1 else key_val
                    to_update.append(u_vals + k_vals)
                    existing_map[key_val] = vals
                    updated += 1
                else:
                    unchanged += 1

        if to_insert:
            col_list = ", ".join(cols)
            placeholders = ", ".join([ph] * len(cols))
            db.executemany(f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})", to_insert)

        if to_update:
            set_clause = ", ".join(f"{c} = {ph}" for c in update_cols)
            where_clause = " AND ".join(f"{k} = {ph}" for k in keys)
            db.executemany(f"UPDATE {table} SET {set_clause} WHERE {where_clause}", to_update)

        db.commit()
    except Exception:
        db.rollback()
        raise

    if logger:
        logger.info(
            "LOAD | %s | batch=%s | ins=%d upd=%d unchanged=%d",
            table, batch_id, inserted, updated, unchanged,
        )
    return inserted, updated, unchanged


def persist_quarantine(db: WarehouseDB, batch_id: str, quarantine_df: pd.DataFrame) -> int:
    if quarantine_df is None or quarantine_df.empty:
        return 0
    # Idempotent per batch_id: clear previous quarantine entries for exact same batch before re-inserting
    db.execute("DELETE FROM quarantine_records WHERE batch_id = ?", (batch_id,))
    rows = [
        (
            batch_id,
            str(r["source_table"]),
            str(r["source_record_id"]),
            str(r["source_system"]),
            str(r["reason_code"]),
            str(r["severity"]),
            str(r["details"]),
        )
        for r in quarantine_df.to_dict(orient="records")
    ]
    ph = db._ph()
    db.executemany(
        f"""INSERT INTO quarantine_records
            (batch_id, source_table, source_record_id, source_system, reason_code, severity, details)
            VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})""",
        rows,
    )
    db.commit()
    return len(rows)
