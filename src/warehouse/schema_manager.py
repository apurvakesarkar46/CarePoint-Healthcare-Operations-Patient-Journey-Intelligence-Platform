"""Schema & View Initialization Manager.

Owner: Zaid (Student 2 — MySQL Warehouse, Schema, Constraints & Extensions)
"""

from __future__ import annotations

from pathlib import Path

from .db_adapter import WarehouseDB

INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_appt_dept_dt ON appointment (department_id, appointment_datetime);",
    "CREATE INDEX IF NOT EXISTS idx_appt_patient ON appointment (canonical_patient_key);",
    "CREATE INDEX IF NOT EXISTS idx_appt_status ON appointment (status);",
    "CREATE INDEX IF NOT EXISTS idx_visit_dept_checkin ON visit (department_id, checkin_time);",
    "CREATE INDEX IF NOT EXISTS idx_visit_patient ON visit (canonical_patient_key);",
    "CREATE INDEX IF NOT EXISTS idx_visit_appt ON visit (appointment_id);",
    "CREATE INDEX IF NOT EXISTS idx_lab_visit ON lab_order (visit_id);",
    "CREATE INDEX IF NOT EXISTS idx_lab_status_ordered ON lab_order (lab_status, ordered_at);",
    "CREATE INDEX IF NOT EXISTS idx_lab_updated_at ON lab_order (updated_at);",
    "CREATE INDEX IF NOT EXISTS idx_rx_visit ON prescription (visit_id);",
    "CREATE INDEX IF NOT EXISTS idx_disp_rx ON pharmacy_dispensing (prescription_id);",
    "CREATE INDEX IF NOT EXISTS idx_adm_patient ON admission (canonical_patient_key);",
    "CREATE INDEX IF NOT EXISTS idx_adm_status ON admission (discharge_status, admitted_at);",
    "CREATE INDEX IF NOT EXISTS idx_bill_visit ON bill (visit_id);",
    "CREATE INDEX IF NOT EXISTS idx_bill_date ON bill (bill_date);",
    "CREATE INDEX IF NOT EXISTS idx_bill_updated_at ON bill (updated_at);",
    "CREATE INDEX IF NOT EXISTS idx_pay_bill_status ON payment (bill_id, payment_status);",
    "CREATE INDEX IF NOT EXISTS idx_pay_updated_at ON payment (updated_at);",
    "CREATE INDEX IF NOT EXISTS idx_pat_scd2_lookup ON patient_scd2 (canonical_patient_key, current_flag);",
    "CREATE INDEX IF NOT EXISTS idx_dept_scd2_lookup ON department_scd2 (department_id, current_flag);",
    "CREATE INDEX IF NOT EXISTS idx_doc_scd2_lookup ON doctor_scd2 (doctor_id, current_flag);",
]


def initialize_warehouse(db: WarehouseDB, sql_dir: str | Path, create_indexes: bool = True) -> None:
    sql_path = Path(sql_dir)
    if db.engine == "mysql":
        ddl = (sql_path / "01_mysql_schema.sql").read_text(encoding="utf-8")
        db.executescript(ddl)
        scd_ddl = (sql_path / "03_scd_type2.sql").read_text(encoding="utf-8")
        db.executescript(scd_ddl)
    else:
        ddl = (sql_path / "sqlite_schema.sql").read_text(encoding="utf-8")
        db.executescript(ddl)

    if create_indexes:
        apply_indexes(db)
    deploy_views(db, sql_path)
    db.commit()


def apply_indexes(db: WarehouseDB) -> None:
    for stmt in INDEX_STATEMENTS:
        if db.engine == "mysql":
            try:
                db.execute(stmt.replace("IF NOT EXISTS ", ""))
            except Exception:
                pass
        else:
            db.execute(stmt)
    db.commit()


def drop_secondary_indexes(db: WarehouseDB) -> None:
    for stmt in INDEX_STATEMENTS:
        idx_name = stmt.split("EXISTS ")[-1].split(" ON ")[0].strip()
        if db.engine == "sqlite":
            db.execute(f"DROP INDEX IF EXISTS {idx_name};")
    db.commit()


def deploy_views(db: WarehouseDB, sql_dir: str | Path) -> None:
    views_sql = (Path(sql_dir) / "06_patient_journey_views.sql").read_text(encoding="utf-8")
    db.executescript(views_sql)
    db.commit()
