"""Data profiling helpers.

Lightweight inspection of a DataFrame — column count, memory usage,
null counts, duplicate count, and a statistical summary. Useful for
ad-hoc exploration of raw or cleaned datasets.
"""

import pandas as pd

from src.utils.logger import logger


def profile_df(df: pd.DataFrame, name: str = "df") -> None:
    """Log a quick profile of the given DataFrame."""
    logger.info(f"Profiling '{name}' — {len(df):,} rows × {len(df.columns)} cols")

    mem = df.memory_usage(deep=True)
    logger.info(f"Memory usage (total {mem.sum() / 1e6:.1f} MB):\n{mem}")

    nulls = df.isnull().sum()
    nulls = nulls[nulls > 0]
    logger.info(f"Nulls per column:\n{nulls if len(nulls) else 'none'}")

    dups = df.duplicated().sum()
    logger.info(f"Duplicate rows: {dups:,}")

    logger.info(f"Describe:\n{df.describe(include='all')}")


if __name__ == "__main__":
    # Example: profile the cleaned parquet
    data = pd.read_parquet("data/processed/clean_trips.parquet")
    profile_df(data, name="clean_trips")
