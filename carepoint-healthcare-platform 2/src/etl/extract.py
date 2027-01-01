"""Extract module — preserves original raw files read-only.

Owner: Adarsh (Student 3)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict

import pandas as pd


def extract_all_sources(
    raw_dir: str | Path,
    sources_cfg: Dict[str, dict],
    logger: logging.Logger | None = None,
) -> Dict[str, pd.DataFrame]:
    raw_path = Path(raw_dir)
    extracted: Dict[str, pd.DataFrame] = {}
    for source_name, meta in sources_cfg.items():
        fpath = raw_path / meta["file"]
        if not fpath.exists():
            raise FileNotFoundError(f"Missing raw source file for '{source_name}': {fpath}")
        df = pd.read_csv(fpath)
        extracted[source_name] = df
        if logger:
            logger.info("EXTRACT | %s | file=%s | rows=%d", source_name, fpath.name, len(df))
    return extracted


def extract_incremental_feed(
    feed_path: str | Path,
    watermark_col: str,
    last_watermark: str | None,
    logger: logging.Logger | None = None,
) -> pd.DataFrame:
    path = Path(feed_path)
    if not path.exists():
        raise FileNotFoundError(f"Incremental feed not found: {path}")
    df = pd.read_csv(path)
    total = len(df)
    if last_watermark and watermark_col in df.columns:
        parsed_wm = pd.to_datetime(last_watermark, errors="coerce")
        parsed_col = pd.to_datetime(df[watermark_col], errors="coerce")
        df = df[parsed_col > parsed_wm].copy()
    if logger:
        logger.info(
            "EXTRACT_INC | file=%s | total=%d | after_watermark(%s)=%d",
            path.name, total, last_watermark, len(df),
        )
    return df
