"""ETL Run-Control Manager.

Owner: Adarsh (Student 3)
Logs every batch/table execution into etl_run_control with run_id, start/end
time, status, rows_read, rows_inserted, rows_updated, rows_rejected, error_summary.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.warehouse.db_adapter import WarehouseDB


def start_run(
    db: WarehouseDB,
    run_id: str,
    batch_id: str,
    source_name: str,
    load_mode: str,
    rows_read: int,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    existing = db.scalar("SELECT COUNT(*) FROM etl_run_control WHERE run_id = ?", (run_id,))
    if existing:
        db.execute(
            """UPDATE etl_run_control
               SET start_time = ?, end_time = NULL, status = 'RUNNING', rows_read = ?, error_summary = NULL
               WHERE run_id = ?""",
            (now, rows_read, run_id),
        )
    else:
        db.execute(
            """INSERT INTO etl_run_control
               (run_id, batch_id, source_name, load_mode, start_time, status, rows_read, rows_inserted, rows_updated, rows_rejected)
               VALUES (?, ?, ?, ?, ?, 'RUNNING', ?, 0, 0, 0)""",
            (run_id, batch_id, source_name, load_mode, now, rows_read),
        )
    db.commit()


def finish_run(
    db: WarehouseDB,
    run_id: str,
    status: str,
    inserted: int,
    updated: int,
    rejected: int,
    error_summary: Optional[str] = None,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """UPDATE etl_run_control
           SET end_time = ?, status = ?, rows_inserted = ?, rows_updated = ?, rows_rejected = ?, error_summary = ?
           WHERE run_id = ?""",
        (now, status, inserted, updated, rejected, error_summary, run_id),
    )
    db.commit()
