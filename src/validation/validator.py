"""Validation module for NYC Taxi trip data.

Applies schema, null, range, and business rule checks.
Every rejected record gets a reason so rejections are explainable.
"""

import pandas as pd

from src.utils.logger import logger

# ── Schema definition ────────────────────────────────────────────────
REQUIRED_COLUMNS = [
    "VendorID",
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "passenger_count",
    "trip_distance",
    "RatecodeID",
    "store_and_fwd_flag",
    "PULocationID",
    "DOLocationID",
    "payment_type",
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

VALID_VENDORS = {1, 2}
VALID_RATECODES = {1, 2, 3, 4, 5, 6, 99}
VALID_PAYMENT_TYPES = {0, 1, 2, 3, 4, 5, 6}
VALID_STORE_AND_FWD = {"Y", "N"}
VALID_LOCATION_RANGE = (1, 265)

MAX_PASSENGERS = 9
MAX_FARE = 500.0
MAX_DISTANCE = 100.0
MAX_TOTAL = 600.0
MAX_TRIP_DURATION_HOURS = 24


def validate_columns(df: pd.DataFrame) -> list[str]:
    """Check that all required columns exist. Returns list of missing."""
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        logger.error(f"Missing required columns: {missing}")
    else:
        logger.info("Schema check passed — all required columns present")
    return missing


def _add_rejection(df: pd.DataFrame, mask: pd.Series, reason: str, collector: dict):
    """Record rejected rows and accumulate counts."""
    rejected = df[mask].copy()
    if len(rejected) > 0:
        rejected["_rejection_reason"] = reason
        collector[reason] = len(rejected)
        logger.warning(f"Rejected {len(rejected):,} rows — {reason}")
    return rejected


def validate_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Run all validation rules against the dataframe.

    Returns:
        valid_df: rows that passed all checks
        rejected_df: rows that failed (with _rejection_reason column)
        rejection_summary: dict mapping reason -> count
    """
    working = df.copy()
    rejected_parts: list[pd.DataFrame] = []
    rejection_summary: dict[str, int] = {}

    logger.info(f"Starting validation on {len(working):,} rows")

    # ── 1. Null checks ───────────────────────────────────────────────
    critical_nulls = [
        "VendorID",
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "fare_amount",
        "total_amount",
        "PULocationID",
        "DOLocationID",
    ]
    for col in critical_nulls:
        mask = working[col].isna()
        if mask.any():
            rejected_parts.append(
                _add_rejection(working, mask, f"null_{col}", rejection_summary)
            )
            working = working[~mask].copy()

    # ── 2. VendorID validation ───────────────────────────────────────
    mask = ~working["VendorID"].isin(VALID_VENDORS)
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_VendorID", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 3. passenger_count validation ────────────────────────────────
    mask = working["passenger_count"].notna() & (
        (working["passenger_count"] < 0) | (working["passenger_count"] > MAX_PASSENGERS)
    )
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_passenger_count", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 4. RatecodeID validation ─────────────────────────────────────
    mask = working["RatecodeID"].notna() & ~working["RatecodeID"].isin(VALID_RATECODES)
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_RatecodeID", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 5. store_and_fwd_flag validation ─────────────────────────────
    mask = working["store_and_fwd_flag"].notna() & ~working["store_and_fwd_flag"].isin(VALID_STORE_AND_FWD)
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_store_and_fwd_flag", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 6. Location ID validation ────────────────────────────────────
    for loc_col in ["PULocationID", "DOLocationID"]:
        mask = (working[loc_col] < VALID_LOCATION_RANGE[0]) | (
            working[loc_col] > VALID_LOCATION_RANGE[1]
        )
        if mask.any():
            rejected_parts.append(
                _add_rejection(working, mask, f"invalid_{loc_col}", rejection_summary)
            )
            working = working[~mask].copy()

    # ── 7. payment_type validation ───────────────────────────────────
    mask = working["payment_type"].notna() & ~working["payment_type"].isin(VALID_PAYMENT_TYPES)
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_payment_type", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 8. fare_amount range ─────────────────────────────────────────
    mask = working["fare_amount"].notna() & (
        (working["fare_amount"] < 0) | (working["fare_amount"] > MAX_FARE)
    )
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_fare_amount", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 9. trip_distance range ───────────────────────────────────────
    mask = working["trip_distance"].notna() & (
        (working["trip_distance"] < 0) | (working["trip_distance"] > MAX_DISTANCE)
    )
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_trip_distance", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 10. total_amount range ───────────────────────────────────────
    mask = working["total_amount"].notna() & (
        (working["total_amount"] < 0) | (working["total_amount"] > MAX_TOTAL)
    )
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "invalid_total_amount", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 11. Business rule: pickup before dropoff ─────────────────────
    mask = working["tpep_pickup_datetime"] >= working["tpep_dropoff_datetime"]
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "pickup_not_before_dropoff", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 12. Business rule: trip duration < 24 hours ──────────────────
    duration = working["tpep_dropoff_datetime"] - working["tpep_pickup_datetime"]
    mask = duration.dt.total_seconds() > (MAX_TRIP_DURATION_HOURS * 3600)
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "trip_too_long", rejection_summary)
        )
        working = working[~mask].copy()

    # ── 13. Business rule: zero fare AND zero distance ───────────────
    mask = (working["fare_amount"] == 0) & (working["trip_distance"] == 0)
    if mask.any():
        rejected_parts.append(
            _add_rejection(working, mask, "zero_fare_zero_distance", rejection_summary)
        )
        working = working[~mask].copy()

    # ── Combine results ──────────────────────────────────────────────
    if rejected_parts:
        rejected_df = pd.concat(rejected_parts, ignore_index=True)
    else:
        rejected_df = pd.DataFrame(columns=working.columns.tolist() + ["_rejection_reason"])

    # Drop helper column from valid set
    valid_df = working.drop(columns=["_rejection_reason"], errors="ignore")

    total_rejected = sum(rejection_summary.values())
    logger.info(
        f"Validation complete — {len(valid_df):,} valid, "
        f"{total_rejected:,} rejected across {len(rejection_summary)} reasons"
    )

    return valid_df, rejected_df, rejection_summary
