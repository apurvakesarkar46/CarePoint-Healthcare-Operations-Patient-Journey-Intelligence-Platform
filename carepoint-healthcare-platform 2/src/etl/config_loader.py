"""Configuration loader for CarePoint ETL pipeline.

Owner: Adarsh (Student 3 — Modular Python ETL Pipeline & Run-Control)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import yaml


def load_config(config_path: str | Path) -> Dict[str, Any]:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Pipeline config not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # Allow environment overrides (e.g., DB_ENGINE=mysql MYSQL_PASSWORD=secret)
    if os.getenv("DB_ENGINE"):
        cfg["database"]["engine"] = os.environ["DB_ENGINE"]
    for key, env_name in [
        ("host", "MYSQL_HOST"),
        ("port", "MYSQL_PORT"),
        ("user", "MYSQL_USER"),
        ("password", "MYSQL_PASSWORD"),
        ("database", "MYSQL_DATABASE"),
    ]:
        if os.getenv(env_name):
            cfg["database"]["mysql"][key] = os.environ[env_name]
    return cfg
