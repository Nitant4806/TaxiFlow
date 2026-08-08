"""Week 4 — ETL: staging → warehouse transformation.

Reads the verbatim staging copy (`stg_yellow_trips`), validates and cleans it
(reusing the pipeline from Weeks 2-3), and promotes only NEW rows into the
warehouse fact table `taxi_trips` using MD5 change detection:
    a row already present in the fact (same `raw_row_hash`) is skipped.

Records the run in `load_runs` with row counts.

Usage:
    python -m src.etl.transform
"""

from __future__ import annotations

import time

import pandas as pd
from sqlalchemy import text

from src.cleaning.cleaner import clean_dataset
from src.config.settings import settings
from src.database.connection import init_db
from src.database.loader import load_trips
from src.utils.logger import logger
from src.validation.validator import validate_columns, validate_dataframe

FACT_TABLE = "taxi_trips"


def _start_run(conn, source: str, target: str) -> int:
    row = conn.execute(
        text(
            "INSERT INTO load_runs (layer, source_table, target_table, status) "
            "VALUES ('warehouse', :src, :tgt, 'running') RETURNING run_id"
        ),
        {"src": source, "tgt": target},
    ).scalar_one()
    return row


def _finish_run(conn, run_id: int, seen: int, inserted: int, skipped: int,
                status: str, message: str = None):
    conn.execute(
        text(
            "UPDATE load_runs SET finished_at = now(), status = :status, "
            "rows_seen = :seen, rows_inserted = :inserted, rows_skipped = :skipped, "
            "duration_s = EXTRACT(EPOCH FROM (now() - started_at)), message = :msg "
            "WHERE run_id = :rid"
        ),
        {"status": status, "seen": seen, "inserted": inserted,
         "skipped": skipped, "msg": message, "rid": run_id},
    )


def _existing_hashes(conn) -> set[str]:
    rows = conn.execute(text("SELECT DISTINCT raw_row_hash FROM taxi_trips "
                             "WHERE raw_row_hash IS NOT NULL"))
    return {r[0] for r in rows}


def transform() -> int:
    """Read staging, validate+clean, and promote new rows to the fact table."""
    engine, SessionFactory = init_db()

    with engine.begin() as conn:
        run_id = _start_run(conn, source="stg_yellow_trips", target=FACT_TABLE)

    # ── 1. Read staging as typed data ────────────────────────────────
    logger.info("Reading staging table…")
    with engine.connect() as conn:
        raw = pd.read_sql_query(text("SELECT * FROM stg_yellow_trips"), conn)
    seen = len(raw)

    if raw.empty:
        logger.warning("Staging empty — nothing to transform")
        with engine.begin() as conn:
            _finish_run(conn, run_id, 0, 0, 0, "success")
        return 0

    # Convert text staging columns back to native types.
    typed = raw.copy()
    for col in ["VendorID", "passenger_count", "RatecodeID", "PULocationID",
                "DOLocationID", "payment_type"]:
        if col in typed.columns:
            typed[col] = pd.to_numeric(typed[col], errors="coerce")
    for col in ["fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount",
                "improvement_surcharge", "total_amount", "congestion_surcharge",
                "Airport_fee", "cbd_congestion_fee", "trip_distance"]:
        if col in typed.columns:
            typed[col] = pd.to_numeric(typed[col], errors="coerce")
    for col in ["tpep_pickup_datetime", "tpep_dropoff_datetime"]:
        if col in typed.columns:
            typed[col] = pd.to_datetime(typed[col], errors="coerce")

    hashes = set(typed["raw_row_hash"].dropna().tolist())

    # ── 2. Validate + clean (reuse pipeline) ─────────────────────────
    missing = validate_columns(typed)
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    valid_df, _, _ = validate_dataframe(typed)
    clean_df = clean_dataset(valid_df)

    # ── 3. Change detection: keep only new hashes ────────────────────
    with engine.begin() as conn:
        existing = _existing_hashes(conn)

    if "raw_row_hash" in clean_df.columns and existing:
        before = len(clean_df)
        clean_df = clean_df[~clean_df["raw_row_hash"].isin(existing)]
        skipped = before - len(clean_df)
    else:
        skipped = 0

    logger.info(f"Change detection — {len(clean_df):,} new of {len(valid_df):,} "
                f"valid rows ({skipped:,} already in fact)")

    # ── 4. Promote new rows into the fact table ──────────────────────
    with SessionFactory() as session:
        inserted = load_trips(clean_df, session, truncate_first=False)

    with engine.begin() as conn:
        _finish_run(conn, run_id, seen=seen, inserted=inserted,
                    skipped=skipped, status="success")

    logger.info(f"Warehouse transform complete — {inserted:,} inserted, "
                f"{skipped:,} skipped")
    return inserted


if __name__ == "__main__":
    transform()
