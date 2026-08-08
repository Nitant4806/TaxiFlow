"""Ingestion module — reads the raw parquet dataset."""

from pathlib import Path

import pandas as pd

from src.config.settings import settings
from src.utils.logger import logger


def read_parquet(path: str | None = None) -> pd.DataFrame:
    """Read the raw yellow-trip parquet file and log shape.

    Args:
        path: optional override; defaults to settings.RAW_DATA_PATH.

    Returns:
        DataFrame with the raw trip records.
    """
    src = path or settings.RAW_DATA_PATH
    logger.info(f"Reading parquet: {src}")
    df = pd.read_parquet(src)
    logger.info(f"Loaded {len(df):,} rows, {len(df.columns)} columns")
    return df
