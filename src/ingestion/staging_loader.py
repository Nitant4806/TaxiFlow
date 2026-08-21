"""Week 2 — Staging loader.

Loads the raw parquet into `stg_yellow_trips` as a VERBATIM, auditable copy
(text columns, no constraints, no FKs) — the "source-of-truth mirror" before
any transformation. Idempotent: it deletes the previous staging copy and
re-loads inside one transaction, and records the run in `load_runs`.

Change detection support:
  - `raw_row_hash` (MD5 over the row's source values) is computed per row so
    the Week 4 warehouse transform can skip already-processed rows.

Usage:
    python -m src.ingestion.staging_loader
"""

from __future__ import annotations

import hashlib
import time

import pandas as pd
from sqlalchemy import text

from src.database.connection import init_db
from src.ingestion.reader import read_parquet
from src.utils.logger import logger

STAGING_TABLE = "stg_yellow_trips"
BATCH = 50_000


def _row_hashes(df: pd.DataFrame) -> list[str]:
    """Return MD5 hex for each row over its source column values."""
    raw = df.fillna("").astype(str)
    return [hashlib.md5("|".join(row).encode("utf-8")).hexdigest()
            for row in raw.itertuples(index=False, name=None)]


def _start_run(conn, source: str) -> int:
    row = conn.execute(
        text(
            "INSERT INTO load_runs (layer, source_table, target_table, status) "
            "VALUES ('staging', :src, :tgt, 'running') RETURNING run_id"
        ),
        {"src": source, "tgt": STAGING_TABLE},
    ).scalar_one()
    return row


def _finish_run(conn, run_id: int, seen: int, inserted: int, status: str, message: str = None):
    conn.execute(
        text(
            "UPDATE load_runs SET finished_at = now(), status = :status, "
            "rows_seen = :seen, rows_inserted = :inserted, "
            "duration_s = EXTRACT(EPOCH FROM (now() - started_at)), message = :msg "
            "WHERE run_id = :rid"
        ),
        {"status": status, "seen": seen, "inserted": inserted, "msg": message, "rid": run_id},
    )


def load_staging(df: pd.DataFrame | None = None) -> int:
    """Load (or re-load) raw data into the staging table. Returns rows loaded."""
    if df is None:
        df = read_parquet()

    logger.info(f"Computing {len(df):,} row hashes for staging…")
    hashes = _row_hashes(df)
    staged = df.copy()
    staged["raw_row_hash"] = hashes

    # Keep only columns that exist in the staging table (all source + hash).
    engine, _ = init_db()
    start = time.perf_counter()
    with engine.begin() as conn:
        run_id = _start_run(conn, source="yellow_tripdata_2026-01.parquet")
        try:
            conn.execute(text(f"DELETE FROM {STAGING_TABLE}"))
            columns = list(staged.columns)
            col_list = ", ".join(f'"{c}"' for c in columns)
            placeholders = ", ".join([":p" + str(i) for i in range(len(columns))])
            insert_sql = text(
                f"INSERT INTO {STAGING_TABLE} ({col_list}) VALUES ({placeholders})"
            )

            total = len(staged)
            inserted = 0
            for i in range(0, total, BATCH):
                batch = staged.iloc[i : i + BATCH]
                rows = [
                    {f"p{j}": row[j] for j in range(len(columns))}
                    for row in batch.itertuples(index=False, name=None)
                ]
                conn.execute(insert_sql, rows)
                inserted += len(rows)

            _finish_run(conn, run_id, seen=total, inserted=inserted, status="success")
            logger.info(
                f"Staging load complete — {inserted:,} rows in "
                f"{time.perf_counter() - start:.2f}s → {STAGING_TABLE}"
            )
            return inserted
        except Exception as exc:
            _finish_run(conn, run_id, seen=len(staged), inserted=0, status="failed",
                        message=str(exc))
            raise


if __name__ == "__main__":
    load_staging()
