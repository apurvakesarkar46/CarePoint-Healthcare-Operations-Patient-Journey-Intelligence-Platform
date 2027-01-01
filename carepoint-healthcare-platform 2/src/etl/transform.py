"""Transform module — delegates cleaning & identity resolution to Apurva's Mission B module.

Owner: Adarsh (Student 3)
"""

from __future__ import annotations

import logging
from typing import Dict, Tuple

import pandas as pd

from src.cleaning.cleaner import clean_all_datasets


def transform_all(
    raw_dfs: Dict[str, pd.DataFrame],
    logger: logging.Logger | None = None,
) -> Tuple[Dict[str, pd.DataFrame], pd.DataFrame]:
    cleaned, quarantine_df = clean_all_datasets(raw_dfs)
    if logger:
        for tname, df in cleaned.items():
            logger.info("TRANSFORM | %s | clean_rows=%d", tname, len(df))
        logger.info("TRANSFORM | quarantine | exception_rows=%d", len(quarantine_df))
    return cleaned, quarantine_df
