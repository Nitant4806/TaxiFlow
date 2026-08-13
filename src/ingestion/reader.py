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

    Raises:
        FileNotFoundError: If the parquet file does not exist.
        ValueError: If the file is empty or cannot be read.
    """
    src = path or settings.RAW_DATA_PATH
    logger.info(f"Reading parquet: {src}")

    if not Path(src).exists():
        raise FileNotFoundError(f"Parquet file not found: {src}")

    try:
        df = pd.read_parquet(src)
    except Exception as exc:
        raise ValueError(f"Failed to read parquet file {src}: {exc}") from exc

    if df.empty:
        raise ValueError(f"Parquet file is empty: {src}")

    logger.info(f"Loaded {len(df):,} rows, {len(df.columns)} columns")
    return df
