"""High-Watermark Manager for Incremental ETL Loads.

Owner: Adarsh (Student 3)
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.warehouse.db_adapter import WarehouseDB


def get_watermark(db: WarehouseDB, source_name: str) -> Optional[str]:
    return db.scalar(
        "SELECT last_watermark FROM etl_watermarks WHERE source_name = ?",
        (source_name,),
    )


def update_watermark(
    db: WarehouseDB,
    source_name: str,
    watermark_column: str,
    new_watermark: str,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    curr = get_watermark(db, source_name)
    if curr is None:
        db.execute(
            """INSERT INTO etl_watermarks (source_name, watermark_column, last_watermark, updated_at)
               VALUES (?, ?, ?, ?)""",
            (source_name, watermark_column, new_watermark, now),
        )
    elif str(new_watermark) > str(curr):
        db.execute(
            """UPDATE etl_watermarks
               SET watermark_column = ?, last_watermark = ?, updated_at = ?
               WHERE source_name = ?""",
            (watermark_column, new_watermark, now, source_name),
        )
    db.commit()
