"""Load cleaned taxi trip data into PostgreSQL.

Strategy: SQLAlchemy Core bulk INSERT (executemany, multi-VALUES collapse
via psycopg3's extended protocol). A single transaction wraps all batches
so the load is atomic and rerun-safe.

Column names are mapped from the raw parquet schema to the ORM model.
"""

import time

import pandas as pd

from src.database.models import TaxiTrip
from src.utils.logger import logger

# Raw parquet column → database column (ORM model field names)
COLUMN_MAP = {
    "VendorID": "vendor_id",
    "tpep_pickup_datetime": "pickup_datetime",
    "tpep_dropoff_datetime": "dropoff_datetime",
    "passenger_count": "passenger_count",
    "trip_distance": "trip_distance",
    "RatecodeID": "rate_code_id",
    "PULocationID": "pickup_location_id",
    "DOLocationID": "dropoff_location_id",
    "payment_type": "payment_type_id",
    "fare_amount": "fare_amount",
    "extra": "extra",
    "mta_tax": "mta_tax",
    "tip_amount": "tip_amount",
    "tolls_amount": "tolls_amount",
    "improvement_surcharge": "improvement_surcharge",
    "total_amount": "total_amount",
    "congestion_surcharge": "congestion_surcharge",
    "Airport_fee": "airport_fee",
    "cbd_congestion_fee": "cbd_congestion_fee",
    "raw_row_hash": "raw_row_hash",
    "trip_duration_min": "trip_duration_min",
    "pickup_hour": "pickup_hour",
    "pickup_day": "pickup_day",
    "pickup_date": "pickup_date",
    "is_weekend": "is_weekend",
    "speed_mph": "speed_mph",
    "tip_pct": "tip_pct",
}

# Database column order (must match the taxi_trips table definition)
DB_COLUMNS = [
    "vendor_id",
    "pickup_datetime",
    "dropoff_datetime",
    "passenger_count",
    "trip_distance",
    "rate_code_id",
    "pickup_location_id",
    "dropoff_location_id",
    "payment_type_id",
    "fare_amount",
    "extra",
    "mta_tax",
    "tip_amount",
    "tolls_amount",
    "improvement_surcharge",
    "total_amount",
    "congestion_surcharge",
    "airport_fee",
    "cbd_congestion_fee",
    "raw_row_hash",
    "trip_duration_min",
    "pickup_hour",
    "pickup_day",
    "pickup_date",
    "is_weekend",
    "speed_mph",
    "tip_pct",
]

FLOAT_FIELDS = {
    "trip_distance", "fare_amount", "extra", "mta_tax", "tip_amount",
    "tolls_amount", "improvement_surcharge", "total_amount",
    "congestion_surcharge", "airport_fee", "cbd_congestion_fee",
    "trip_duration_min", "speed_mph", "tip_pct",
}

INT_FIELDS = {
    "vendor_id", "passenger_count", "rate_code_id",
    "pickup_location_id", "dropoff_location_id", "payment_type_id",
    "pickup_hour", "pickup_day", "is_weekend",
}


def _prepare_records(df: pd.DataFrame) -> pd.DataFrame:
    """Map raw columns to ORM names and coerce types for clean inserts."""
    rename = {raw: model for raw, model in COLUMN_MAP.items() if raw in df.columns}
    mapped = df[list(rename.keys())].rename(columns=rename)
    mapped = mapped[[c for c in DB_COLUMNS if c in mapped.columns]]

    for col in INT_FIELDS:
        if col in mapped.columns:
            mapped[col] = (
                pd.to_numeric(mapped[col], errors="coerce").fillna(0).astype("int64")
            )

    for col in FLOAT_FIELDS:
        if col in mapped.columns:
            mapped[col] = (
                pd.to_numeric(mapped[col], errors="coerce").fillna(0.0).astype("float64")
            )

    for col in ["pickup_datetime", "dropoff_datetime"]:
        if col in mapped.columns:
            mapped[col] = pd.to_datetime(mapped[col], errors="coerce")

    # pickup_date should be a date, not datetime
    if "pickup_date" in mapped.columns:
        mapped["pickup_date"] = pd.to_datetime(mapped["pickup_date"], errors="coerce").dt.date

    # Return DB-columns that are actually present (raw_row_hash is optional)
    present = [c for c in DB_COLUMNS if c in mapped.columns]
    return mapped[present]


def load_trips(
    df: pd.DataFrame,
    session,
    batch_size: int = 25_000,
    truncate_first: bool = True,
) -> int:
    """Bulk-load cleaned trips into PostgreSQL via SQLAlchemy Core inserts.

    Uses the raw table object (not ORM) for maximum speed.
    All batches run inside a single transaction (atomic, rerun-safe):
      1. DELETE existing taxi_trips rows (if truncate_first)
      2. INSERT in batches of `batch_size`
      3. One commit at the end

    Returns the number of rows inserted.
    """
    from sqlalchemy import insert as sa_insert

    if df.empty:
        logger.warning("No rows to load — skipping trip insert")
        return 0

    total = len(df)
    table = TaxiTrip.__table__

    # Use raw connection for speed (bypasses ORM change tracking)
    conn = session.connection()

    # ── Truncate (rerun-safe) ───────────────────────────────────────
    if truncate_first:
        conn.execute(table.delete())
        logger.info("Truncated existing taxi_trips rows (rerun-safe)")

    # ── Insert in batches ───────────────────────────────────────────
    prepared = _prepare_records(df)
    start = time.perf_counter()
    inserted = 0

    try:
        for i in range(0, len(prepared), batch_size):
            batch_df = prepared.iloc[i : i + batch_size]
            records = batch_df.to_dict(orient="records")
            conn.execute(sa_insert(table), records)
            inserted += len(records)
            if inserted % 100_000 == 0:
                logger.info(f"  ... inserted {inserted:,} / {total:,}")

        session.commit()
    except Exception as exc:
        session.rollback()
        logger.error(f"Insert failed after {inserted:,} rows: {exc}")
        raise

    elapsed = time.perf_counter() - start
    logger.info(
        f"Bulk load complete — {inserted:,} rows in {elapsed:.2f}s "
        f"({inserted / elapsed:,.0f} rows/sec)"
    )
    return inserted


if __name__ == "__main__":
    from src.database.connection import init_db

    engine, SessionFactory = init_db()
    df = pd.read_parquet("data/processed/clean_trips.parquet")
    with SessionFactory() as session:
        load_trips(df, session)


# ── Generic loader for any dataset ─────────────────────────────────────


def _pg_type(dtype) -> str:
    """Map pandas dtype to PostgreSQL column type."""
    if pd.api.types.is_integer_dtype(dtype):
        return "BIGINT"
    if pd.api.types.is_float_dtype(dtype):
        return "DOUBLE PRECISION"
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "TIMESTAMP"
    if pd.api.types.is_bool_dtype(dtype):
        return "BOOLEAN"
    return "TEXT"


def load_any(df: pd.DataFrame, table_name: str, engine, batch_size: int = 25_000) -> int:
    """Dynamically create a table from DataFrame and bulk-load it.

    - Creates table with correct column types (idempotent).
    - Truncates existing data on re-run.
    - Returns rows inserted.
    """
    from sqlalchemy import text

    if df.empty:
        logger.warning("No rows to load — skipping")
        return 0

    safe_name = table_name.replace("-", "_").replace(" ", "_").lower()

    # Sanitize column names
    df_clean = df.copy()
    df_clean.columns = [c.replace("-", "_").replace(" ", "_").lower() for c in df_clean.columns]

    # Drop existing table and recreate
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {safe_name}"))

    # Use pandas to_sql for reliable type inference and batch inserts
    start = time.perf_counter()
    df_clean.to_sql(safe_name, engine, if_exists="replace", index=False, chunksize=batch_size)
    elapsed = time.perf_counter() - start

    inserted = len(df_clean)
    logger.info(
        f"Loaded {inserted:,} rows into {safe_name} in {elapsed:.2f}s "
        f"({inserted / elapsed:,.0f} rows/sec)"
    )
    return inserted
