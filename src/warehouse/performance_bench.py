"""Extension D — Performance Engineering Benchmark (Before vs After Indexing).

Owner: Zaid (Student 2 — MySQL Warehouse, Schema, Constraints & Extensions)
Compares execution time and query plans before and after secondary indexes.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from .db_adapter import WarehouseDB
from .schema_manager import apply_indexes, drop_secondary_indexes

BENCHMARK_QUERIES = {
    "Q1_revenue_reconciliation_join": """
        SELECT d.department_name, b.bill_date, COUNT(b.bill_id) AS bills,
               ROUND(SUM(b.net_amount), 2) AS net_rev
        FROM bill b
        JOIN visit v ON v.visit_id = b.visit_id
        JOIN department d ON d.department_id = v.department_id
        LEFT JOIN payment p ON p.bill_id = b.bill_id AND p.payment_status = 'SUCCESS'
        GROUP BY d.department_name, b.bill_date
        ORDER BY b.bill_date DESC
    """,
    "Q2_pending_labs_lookup": """
        SELECT lab_order_id, visit_id, test_code, ordered_at
        FROM lab_order
        WHERE lab_status = 'PENDING' AND ordered_at >= '2026-11-10 00:00:00'
        ORDER BY ordered_at ASC
    """,
    "Q3_patient_journey_history": """
        SELECT p.canonical_patient_key, COUNT(DISTINCT v.visit_id) AS visits,
               COUNT(DISTINCT a.appointment_id) AS appts
        FROM patient p
        JOIN visit v ON v.canonical_patient_key = p.canonical_patient_key
        LEFT JOIN appointment a ON a.canonical_patient_key = p.canonical_patient_key
        GROUP BY p.canonical_patient_key
        HAVING COUNT(DISTINCT v.visit_id) >= 3
    """,
}


def _time_query(db: WarehouseDB, sql: str, runs: int = 5) -> Dict[str, Any]:
    times_ms: List[float] = []
    rows_out = 0
    for _ in range(runs):
        t0 = time.perf_counter()
        df = db.query_df(sql)
        times_ms.append((time.perf_counter() - t0) * 1000.0)
        rows_out = len(df)
    plan_prefix = "EXPLAIN " if db.engine == "mysql" else "EXPLAIN QUERY PLAN "
    plan_df = db.query_df(plan_prefix + sql)
    plan_lines = [" | ".join(str(x) for x in r) for r in plan_df.itertuples(index=False, name=None)]
    return {
        "avg_ms": round(sum(times_ms) / len(times_ms), 3),
        "min_ms": round(min(times_ms), 3),
        "max_ms": round(max(times_ms), 3),
        "rows_returned": rows_out,
        "plan": plan_lines,
    }


def run_index_benchmark(db: WarehouseDB, output_dir: str | Path) -> Dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    drop_secondary_indexes(db)
    before = {name: _time_query(db, sql) for name, sql in BENCHMARK_QUERIES.items()}

    apply_indexes(db)
    after = {name: _time_query(db, sql) for name, sql in BENCHMARK_QUERIES.items()}

    comparison = []
    for name in BENCHMARK_QUERIES:
        b_ms = before[name]["avg_ms"]
        a_ms = after[name]["avg_ms"]
        speedup = round(b_ms / a_ms, 2) if a_ms > 0 else 1.0
        comparison.append(
            {
                "query": name,
                "before_ms": b_ms,
                "after_ms": a_ms,
                "speedup_factor": speedup,
                "pct_change": round(((a_ms - b_ms) / b_ms) * 100.0, 2) if b_ms > 0 else 0.0,
                "rows_returned": after[name]["rows_returned"],
                "plan_before": before[name]["plan"],
                "plan_after": after[name]["plan"],
            }
        )

    result = {"engine": db.engine, "benchmarks": comparison}
    with open(out / "performance_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result
