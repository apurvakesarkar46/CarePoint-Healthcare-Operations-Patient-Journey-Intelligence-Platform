"""Extension C — End-to-End KPI Data Lineage Tracker.

Owner: Srawan (Student 5)
Traces a management KPI back to SQL BI query -> warehouse table -> source file ->
source record ID -> ETL run ID & batch ID.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from src.warehouse.db_adapter import WarehouseDB


def generate_data_lineage(db: WarehouseDB, output_dir: str | Path) -> Dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    sample_bill = db.query_df(
        """SELECT bill_id, visit_id, net_amount, bill_status, etl_batch_id
           FROM bill ORDER BY updated_at DESC LIMIT 1"""
    ).to_dict(orient="records")
    sample_bill_row = sample_bill[0] if sample_bill else {}

    run_info = db.query_df(
        """SELECT run_id, batch_id, source_name, status, rows_inserted, rows_updated
           FROM etl_run_control WHERE source_name = 'bill' ORDER BY start_time DESC LIMIT 1"""
    ).to_dict(orient="records")

    lineage_map = [
        {
            "kpi_name": "Payment Collection Rate (%)",
            "dashboard_tile": "KPI #7 — Executive Dashboard",
            "bi_sql_query": "Q09 (sql/05_bi_analytics_queries.sql)",
            "warehouse_view": "vw_bill_payment_reconciliation",
            "warehouse_tables": ["bill", "payment", "visit", "department"],
            "raw_source_files": ["data/raw/bills.csv", "data/raw/payments.csv", "data/incident_feeds/bills_correction_day2.csv"],
            "sample_source_record": sample_bill_row,
            "etl_run_trace": run_info[0] if run_info else {},
        },
        {
            "kpi_name": "Average Waiting Time (min)",
            "dashboard_tile": "KPI #5 — Executive Dashboard",
            "bi_sql_query": "Q03 (sql/05_bi_analytics_queries.sql)",
            "warehouse_view": "vw_patient_journey",
            "warehouse_tables": ["visit", "department"],
            "raw_source_files": ["data/raw/visits.csv", "data/raw/department_master.csv"],
            "sample_source_record": db.query_df("SELECT visit_id, department_id, checkin_time, consultation_start, etl_batch_id FROM visit LIMIT 1").to_dict(orient="records")[0],
            "etl_run_trace": db.query_df("SELECT run_id, batch_id, source_name, status FROM etl_run_control WHERE source_name = 'visit' ORDER BY start_time DESC LIMIT 1").to_dict(orient="records")[0],
        },
        {
            "kpi_name": "Pending Lab Orders (>24h SLA)",
            "dashboard_tile": "KPI #6 — Executive Dashboard",
            "bi_sql_query": "Q06 (sql/05_bi_analytics_queries.sql)",
            "warehouse_view": "N/A (Direct fact query)",
            "warehouse_tables": ["lab_order", "visit", "department"],
            "raw_source_files": ["data/raw/lab_orders.csv", "data/incident_feeds/lab_orders_late_day2.csv"],
            "sample_source_record": db.query_df("SELECT lab_order_id, visit_id, lab_status, updated_at, etl_batch_id FROM lab_order WHERE lab_status = 'RESULT_READY' LIMIT 1").to_dict(orient="records")[0],
            "etl_run_trace": db.query_df("SELECT run_id, batch_id, source_name, status FROM etl_run_control WHERE source_name = 'lab_order' ORDER BY start_time DESC LIMIT 1").to_dict(orient="records")[0],
        },
    ]

    result = {"kpi_lineage_traces": lineage_map}
    with open(out / "data_lineage.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    return result
