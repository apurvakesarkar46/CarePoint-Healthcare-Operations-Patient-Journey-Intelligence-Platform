"""Dual-Engine Relational Database Adapter (MySQL 8.0 primary + SQLite mirror).

Owner: Zaid (Student 2 — MySQL Warehouse, Schema, Constraints & Extensions)
Uses PyMySQL when engine='mysql' is configured (production / local MySQL 8.0),
or SQLite 3.45 with PRAGMA foreign_keys = ON for zero-server local execution.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import pandas as pd


class WarehouseDB:
    """Unified database interface for CarePoint Data Warehouse."""

    def __init__(
        self,
        engine: str = "sqlite",
        sqlite_path: str | Path = "outputs/carepoint_dw.sqlite",
        mysql_config: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.engine = engine.lower()
        self.sqlite_path = Path(sqlite_path)
        self.mysql_config = mysql_config or {}
        self.conn: Any = None
        self.connect()

    def connect(self) -> None:
        if self.engine == "mysql":
            import pymysql  # Imported lazily so SQLite mode needs no server

            self.conn = pymysql.connect(
                host=self.mysql_config.get("host", "127.0.0.1"),
                port=int(self.mysql_config.get("port", 3306)),
                user=self.mysql_config.get("user", "root"),
                password=self.mysql_config.get("password", ""),
                database=self.mysql_config.get("database", "carepoint_dw"),
                charset="utf8mb4",
                autocommit=False,
            )
        else:
            self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(str(self.sqlite_path))
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON;")
            self.conn.execute("PRAGMA journal_mode = WAL;")

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def _ph(self) -> str:
        return "%s" if self.engine == "mysql" else "?"

    def adapt_sql(self, sql: str) -> str:
        if self.engine == "mysql":
            return sql.replace("?", "%s")
        return sql.replace("%s", "?")

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        cur = self.conn.cursor()
        cur.execute(self.adapt_sql(sql), tuple(params))
        return cur

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> Any:
        cur = self.conn.cursor()
        cur.executemany(self.adapt_sql(sql), rows)
        return cur

    def executescript(self, script: str) -> None:
        if self.engine == "sqlite":
            self.conn.executescript(script)
            self.conn.execute("PRAGMA foreign_keys = ON;")
        else:
            cur = self.conn.cursor()
            for stmt in script.split(";"):
                cleaned = stmt.strip()
                if cleaned and not cleaned.upper().startswith("DELIMITER"):
                    cur.execute(cleaned)
            self.conn.commit()

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()

    def query_df(self, sql: str, params: Sequence[Any] = ()) -> pd.DataFrame:
        cur = self.execute(sql, params)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall()
        return pd.DataFrame([tuple(r) for r in rows], columns=cols)

    def scalar(self, sql: str, params: Sequence[Any] = ()) -> Any:
        cur = self.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row else None

    def table_exists(self, table_name: str) -> bool:
        if self.engine == "mysql":
            cnt = self.scalar(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = %s",
                (table_name,),
            )
            return bool(cnt)
        cnt = self.scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE type IN ('table','view') AND name = ?",
            (table_name,),
        )
        return bool(cnt)

    def row_count(self, table_name: str) -> int:
        return int(self.scalar(f"SELECT COUNT(*) FROM {table_name}") or 0)

    def upsert_row(self, table: str, key_cols: List[str], data: Dict[str, Any]) -> Tuple[str, bool]:
        """Idempotent upsert returning ('INSERT'|'UPDATE'|'UNCHANGED', changed)."""
        cols = list(data.keys())
        ph = self._ph()
        where_clause = " AND ".join(f"{k} = {ph}" for k in key_cols)
        key_vals = [data[k] for k in key_cols]
        existing = self.execute(
            f"SELECT {', '.join(cols)} FROM {table} WHERE {where_clause}", key_vals
        ).fetchone()

        if existing is None:
            col_list = ", ".join(cols)
            placeholders = ", ".join([ph] * len(cols))
            self.execute(
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})",
                [data[c] for c in cols],
            )
            return "INSERT", True

        # Check whether any non-key column changed (skip loaded_at/etl_batch_id for equality check)
        existing_map = dict(zip(cols, tuple(existing)))
        update_cols = [c for c in cols if c not in key_cols]
        meaningful_diff = any(
            str(existing_map.get(c)) != str(data.get(c))
            for c in update_cols
            if c not in ("etl_batch_id", "loaded_at")
        )
        if not meaningful_diff:
            return "UNCHANGED", False

        set_clause = ", ".join(f"{c} = {ph}" for c in update_cols)
        self.execute(
            f"UPDATE {table} SET {set_clause} WHERE {where_clause}",
            [data[c] for c in update_cols] + key_vals,
        )
        return "UPDATE", True
