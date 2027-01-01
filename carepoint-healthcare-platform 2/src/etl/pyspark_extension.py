"""Extension E — Optional PySpark vs Pandas Processing Benchmark.

Owner: Adarsh (Student 3)
Attempts to benchmark processing `appointments.csv` with PySpark when available;
cleanly falls back to reporting availability status when JVM/PySpark is absent.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict

import pandas as pd


def run_pyspark_comparison(csv_path: str | Path) -> Dict[str, Any]:
    path = Path(csv_path)
    t0 = time.perf_counter()
    pdf = pd.read_csv(path)
    pandas_agg = pdf.groupby("department_id", as_index=False)["appointment_id"].count()
    pandas_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    result: Dict[str, Any] = {
        "file": path.name,
        "rows": int(len(pdf)),
        "pandas_ms": pandas_ms,
        "pandas_groups": int(len(pandas_agg)),
        "pyspark_available": False,
        "pyspark_ms": None,
        "note": "PySpark not installed in local environment; Pandas baseline captured for scale-up plan.",
    }
    try:
        from pyspark.sql import SparkSession  # type: ignore

        t1 = time.perf_counter()
        spark = SparkSession.builder.master("local[1]").appName("CarePointBench").getOrCreate()
        sdf = spark.read.csv(str(path), header=True, inferSchema=True)
        spark_cnt = sdf.groupBy("department_id").count().collect()
        result["pyspark_available"] = True
        result["pyspark_ms"] = round((time.perf_counter() - t1) * 1000.0, 2)
        result["pyspark_groups"] = len(spark_cnt)
        result["note"] = "Benchmark completed with both Pandas and local PySpark."
        spark.stop()
    except Exception:
        pass
    return result
