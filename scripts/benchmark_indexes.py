"""Week 6 — Performance benchmark: EXPLAIN ANALYZE before/after indexing.

Runs a set of representative analytics queries, measures execution time with
and without key indexes, and writes the comparison to
`reports/performance_benchmark.json` for the handover doc.

Indexes examined (same names as in schema.sql):
  idx_trips_pickup_datetime   (joins/filters on pickup time)
  idx_trips_pickup_location   (zone joins)
  idx_trips_payment_type      (payment mix)

Usage:
    python scripts/benchmark_indexes.py
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from sqlalchemy import text

from src.database.connection import init_db
from src.utils.logger import logger

OUT_FILE = Path("reports/performance_benchmark.json")

# (name, query, indexes_to_drop_for_the_no_index_run)
BENCHMARKS = [
    (
        "daily_trips",
        "SELECT pickup_datetime::date, COUNT(*), AVG(fare_amount) "
        "FROM taxi_trips GROUP BY pickup_datetime::date ORDER BY 1",
        ["idx_trips_pickup_date", "idx_trips_pickup_datetime"],
    ),
    (
        "trips_by_pickup_location",
        "SELECT pickup_location_id, COUNT(*) FROM taxi_trips "
        "GROUP BY pickup_location_id ORDER BY 2 DESC LIMIT 50",
        ["idx_trips_pickup_location"],
    ),
    (
        "payment_type_mix",
        "SELECT payment_type_id, COUNT(*) FROM taxi_trips "
        "GROUP BY payment_type_id ORDER BY 2 DESC",
        ["idx_trips_payment_type"],
    ),
]


def _timed_query(conn, sql: str) -> tuple[float, int]:
    t0 = time.perf_counter()
    rows = len(conn.execute(text(sql)).fetchall())
    return time.perf_counter() - t0, rows


def _drop_indexes(conn, idxs: list[str]) -> list[str]:
    dropped = []
    for ix in idxs:
        try:
            conn.execute(text(f"DROP INDEX IF EXISTS {ix}"))
            dropped.append(ix)
        except Exception:
            pass
    return dropped


def _recreate_indexes(conn, idxs: list[str]) -> None:
    # Recreate from the canonical CREATE statements in schema.sql.
    ddl = {
        "idx_trips_pickup_datetime": "CREATE INDEX idx_trips_pickup_datetime ON taxi_trips (pickup_datetime)",
        "idx_trips_pickup_location": "CREATE INDEX idx_trips_pickup_location ON taxi_trips (pickup_location_id)",
        "idx_trips_payment_type":    "CREATE INDEX idx_trips_payment_type ON taxi_trips (payment_type_id)",
        "idx_trips_pickup_date":    "CREATE INDEX idx_trips_pickup_date ON taxi_trips (pickup_datetime::date)",
    }
    for ix in idxs:
        if ix in ddl:
            try:
                conn.execute(text(ddl[ix]))
            except Exception as exc:
                logger.warning(f"Could not recreate {ix}: {exc}")


def _explain(conn, sql: str) -> str:
    plan_rows = conn.execute(text(f"EXPLAIN (FORMAT TEXT) {sql}")).fetchall()
    return "\n".join(r[0] for r in plan_rows)


def benchmark() -> dict:
    engine, _ = init_db()
    logger.info("Running index benchmarks (this may take a couple minutes…)")
    results = []

    with engine.connect() as conn:
        for name, sql, idxs in BENCHMARKS:
            logger.info(f"— {name} —")

            # No-index run
            conn.begin_nested()
            dropped = _drop_indexes(conn, idxs)
            conn.execute(text("ANALYZE taxi_trips"))
            no_plan = _explain(conn, sql)
            no_index_s, nrows = _timed_query(conn, sql)
            conn.rollback()

            # With indexes (recreate if dropped earlier by a previous run)
            conn.begin_nested()
            _recreate_indexes(conn, dropped)
            conn.execute(text("ANALYZE taxi_trips"))
            with_plan = _explain(conn, sql)
            with_index_s, _ = _timed_query(conn, sql)
            # Leave indexes intact (real workload expects them)
            conn.rollback()
            _recreate_indexes(conn, idxs)  # ensure they exist on the live db
            conn.execute(text("ANALYZE taxi_trips"))

            speedup = (no_index_s / with_index_s) if with_index_s > 0 else 0
            results.append({
                "name": name,
                "rows_returned": nrows,
                "no_index_s": round(no_index_s, 3),
                "with_index_s": round(with_index_s, 3),
                "speedup_x": round(speedup, 2),
                "plan_no_index": no_plan,
                "plan_with_index": with_plan,
            })
            logger.info(
                f"{name}: no-index {no_index_s:.2f}s → indexed {with_index_s:.2f}s "
                f"({speedup:.2f}x)"
            )

    summary = {"benchmarks": results}
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info(f"Benchmark results → {OUT_FILE}")
    return summary


if __name__ == "__main__":
    benchmark()
