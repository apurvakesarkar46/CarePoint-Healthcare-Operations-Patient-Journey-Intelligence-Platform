"""Extension G — Controlled Batch / Date-Range Recovery Manager.

Owner: Adarsh (Student 3)
Reprocesses a selected dataset and date window safely with an auditable trail
in recovery_audit_log without duplicating business records.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

import pandas as pd

from src.etl.load import load_table_idempotent
from src.warehouse.db_adapter import WarehouseDB


def reprocess_date_range(
    db: WarehouseDB,
    dataset_name: str,
    target_table: str,
    clean_df: pd.DataFrame,
    date_col: str,
    date_from: str,
    date_to: str,
    target_batch_id: str,
) -> Dict[str, Any]:
    recovery_id = f"REC_{dataset_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    sub = clean_df.copy()
    sub["_dt"] = pd.to_datetime(sub[date_col], errors="coerce").dt.strftime("%Y-%m-%d")
    window_df = sub[(sub["_dt"] >= date_from) & (sub["_dt"] <= date_to)].drop(columns=["_dt"])

    ins, upd, unch = load_table_idempotent(db, target_table, window_df, batch_id=f"{target_batch_id}_REC")

    db.execute(
        """INSERT INTO recovery_audit_log
           (recovery_id, target_batch_id, dataset_name, date_from, date_to, rows_reprocessed, status, executed_at)
           VALUES (?, ?, ?, ?, ?, ?, 'COMPLETED', ?)""",
        (
            recovery_id, target_batch_id, dataset_name, date_from, date_to,
            len(window_df), datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    db.commit()
    return {
        "recovery_id": recovery_id,
        "dataset": dataset_name,
        "date_from": date_from,
        "date_to": date_to,
        "rows_in_window": int(len(window_df)),
        "inserted": ins,
        "updated": upd,
        "unchanged": unch,
    }
