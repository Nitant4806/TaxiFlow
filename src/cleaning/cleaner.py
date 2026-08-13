"""Cleaning module for NYC Taxi trip data.

Transforms raw validated data into analysis-ready format.
Logs every transformation for auditability.
"""

import pandas as pd

from src.utils.logger import logger

# ── Type definitions ─────────────────────────────────────────────────
INT_COLUMNS = [
    "VendorID",
    "passenger_count",
    "RatecodeID",
    "PULocationID",
    "DOLocationID",
    "payment_type",
]

FLOAT_COLUMNS = [
    "trip_distance",
    "fare_amount",
    "extra",
    "mta_tax",
    "tip_amount",
    "tolls_amount",
    "improvement_surcharge",
    "total_amount",
    "congestion_surcharge",
    "Airport_fee",
    "cbd_congestion_fee",
]

DATETIME_COLUMNS = [
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
]


def cast_types(df: pd.DataFrame) -> pd.DataFrame:
    """Cast columns to correct data types."""
    working = df.copy()
    changes = 0

    for col in INT_COLUMNS:
        if col in working.columns:
            before = working[col].dtype
            working[col] = working[col].astype("Int64")
            if before != working[col].dtype:
                changes += 1

    for col in FLOAT_COLUMNS:
        if col in working.columns:
            before = working[col].dtype
            working[col] = working[col].astype("float64")
            if before != working[col].dtype:
                changes += 1

    for col in DATETIME_COLUMNS:
        if col in working.columns:
            before = working[col].dtype
            working[col] = pd.to_datetime(working[col], errors="coerce")
            if before != working[col].dtype:
                changes += 1

    logger.info(f"Type casting complete — {changes} columns transformed")
    return working


def handle_nulls(df: pd.DataFrame) -> pd.DataFrame:
    """Handle null values with appropriate strategies.

    Rules:
    - passenger_count null → fill with 1 (assume single passenger)
    - RatecodeID null → fill with 1 (standard rate)
    - store_and_fwd_flag null → fill with 'N'
    - Numeric fare columns null → fill with 0.0
    - Congestion/airport fee null → fill with 0.0
    """
    working = df.copy()
    nulls_filled = 0

    fill_rules = {
        "passenger_count": 1,
        "RatecodeID": 99,
        "store_and_fwd_flag": "N",
        "payment_type": 5,
        "extra": 0.0,
        "mta_tax": 0.0,
        "tip_amount": 0.0,
        "tolls_amount": 0.0,
        "improvement_surcharge": 0.0,
        "congestion_surcharge": 0.0,
        "Airport_fee": 0.0,
        "cbd_congestion_fee": 0.0,
    }

    for col, fill_value in fill_rules.items():
        if col in working.columns:
            mask = working[col].isna()
            count = mask.sum()
            if count > 0:
                working.loc[mask, col] = fill_value
                nulls_filled += count
                logger.info(f"Filled {count:,} nulls in '{col}' with {fill_value}")

    # payment_type 0 → 5 (Unknown): source uses 0 as a missing-value sentinel
    if "payment_type" in working.columns:
        sentinel = working["payment_type"] == 0
        count = sentinel.sum()
        if count > 0:
            working.loc[sentinel, "payment_type"] = 5
            nulls_filled += count
            logger.info(f"Remapped {count:,} payment_type=0 to 5 (Unknown)")

    logger.info(f"Null handling complete — {nulls_filled:,} total values filled")
    return working


def cap_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Cap extreme values to reasonable bounds.

    Records are NOT dropped — values are capped to preserve the row.
    """
    working = df.copy()
    caps_applied = 0

    cap_rules = {
        "fare_amount": (0.0, 500.0),
        "trip_distance": (0.0, 100.0),
        "total_amount": (0.0, 600.0),
        "tip_amount": (0.0, 200.0),
        "tolls_amount": (0.0, 100.0),
        "extra": (-10.0, 20.0),
        "congestion_surcharge": (0.0, 5.0),
        "Airport_fee": (0.0, 5.0),
        "cbd_congestion_fee": (0.0, 5.0),
        "tip_pct": (0.0, 100.0),
        "speed_mph": (0.0, 100.0),
    }

    for col, (low, high) in cap_rules.items():
        if col in working.columns:
            below = (working[col] < low).sum()
            above = (working[col] > high).sum()
            if below > 0:
                working[col] = working[col].clip(lower=low)
                caps_applied += below
                logger.info(f"Capped {below:,} values in '{col}' below {low}")
            if above > 0:
                working[col] = working[col].clip(upper=high)
                caps_applied += above
                logger.info(f"Capped {above:,} values in '{col}' above {high}")

    logger.info(f"Outlier capping complete — {caps_applied:,} values adjusted")
    return working


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicate rows."""
    working = df.copy()
    before = len(working)

    dup_cols = [
        "VendorID",
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "PULocationID",
        "DOLocationID",
        "fare_amount",
        "total_amount",
    ]
    existing_dup_cols = [c for c in dup_cols if c in working.columns]
    working = working.drop_duplicates(subset=existing_dup_cols, keep="first")

    removed = before - len(working)
    if removed > 0:
        logger.info(f"Removed {removed:,} duplicate rows")
    else:
        logger.info("No duplicates found")

    return working


def standardize_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Trim whitespace and normalize string columns."""
    working = df.copy()
    str_cols = working.select_dtypes(include=["object"]).columns

    for col in str_cols:
        working[col] = working[col].str.strip()

    if len(str_cols) > 0:
        logger.info(f"Standardized {len(str_cols)} string columns")

    return working


def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add useful derived columns for analytics."""
    working = df.copy()

    # Trip duration in minutes
    working["trip_duration_min"] = (
        working["tpep_dropoff_datetime"] - working["tpep_pickup_datetime"]
    ).dt.total_seconds() / 60

    # Pickup hour
    working["pickup_hour"] = working["tpep_pickup_datetime"].dt.hour

    # Pickup day of week (0=Monday, 6=Sunday)
    working["pickup_day"] = working["tpep_pickup_datetime"].dt.dayofweek

    # Pickup date (no time)
    working["pickup_date"] = working["tpep_pickup_datetime"].dt.date

    # Is weekend flag
    working["is_weekend"] = working["pickup_day"].isin([5, 6]).astype(int)

    # Speed in mph (distance / duration)
    duration_hours = working["trip_duration_min"] / 60
    working["speed_mph"] = (working["trip_distance"] / duration_hours).round(2)
    working["speed_mph"] = working["speed_mph"].replace([float("inf")], 0.0)
    working["speed_mph"] = working["speed_mph"].fillna(0.0)

    # Tip percentage
    mask = working["fare_amount"] > 0
    working["tip_pct"] = 0.0
    working.loc[mask, "tip_pct"] = (
        (working.loc[mask, "tip_amount"] / working.loc[mask, "fare_amount"]) * 100
    ).round(2)
    # Cap tip_pct to 0-100% (NUMERIC(6,2) overflow safety)
    working["tip_pct"] = working["tip_pct"].clip(upper=100.0)

    # Raw row hash (MD5) for change detection — vectorized for speed
    hash_cols = [
        "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime",
        "PULocationID", "DOLocationID", "fare_amount", "total_amount",
    ]
    existing_hash_cols = [c for c in hash_cols if c in working.columns]
    if existing_hash_cols:
        working["raw_row_hash"] = pd.util.hash_pandas_object(
            working[existing_hash_cols], index=False
        ).apply(lambda x: format(x, "032x"))
        logger.info("Computed raw_row_hash for change detection")

    logger.info("Added derived columns: trip_duration_min, pickup_hour, pickup_day, pickup_date, is_weekend, speed_mph, tip_pct, raw_row_hash")
    return working


def clean_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Run full cleaning pipeline on validated data.

    Steps:
    1. Cast types
    2. Handle nulls
    3. Remove duplicates
    4. Standardize strings
    5. Add derived columns
    6. Cap outliers

    Returns:
        Cleaned DataFrame ready for database loading

    Raises:
        ValueError: If input DataFrame is empty.
        TypeError: If input is not a DataFrame.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError(f"Expected DataFrame, got {type(df).__name__}")

    if df.empty:
        raise ValueError("Input DataFrame is empty — nothing to clean")

    logger.info(f"Cleaning pipeline started on {len(df):,} rows")

    cleaned = df.copy()
    cleaned = cast_types(cleaned)
    cleaned = handle_nulls(cleaned)
    cleaned = remove_duplicates(cleaned)
    cleaned = standardize_strings(cleaned)
    cleaned = add_derived_columns(cleaned)
    cleaned = cap_outliers(cleaned)

    logger.info(f"Cleaning pipeline finished — {len(cleaned):,} rows ready")
    return cleaned
