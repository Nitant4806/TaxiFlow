"""Week 5 — Data Quality & Validation Framework.

Runs automated DQ checks against staging and warehouse (fact/dims) layers:
  1. Completeness: Null checks on critical columns (fare_amount, timestamps, locations).
  2. Uniqueness: Checks duplicates in primary/surrogate keys and raw_row_hash.
  3. Referential Integrity (RI): Checks for orphaned fact rows with no match in dim_location, dim_vendor, etc.

Each check compares expected vs actual results and writes an entry into
`data_quality_audit` (with pass/fail, status, message, and metadata) for audit trace.

Usage:
    python -m src.dq.checks
"""

from __future__ import annotations

import time
from sqlalchemy import text

from src.database.connection import init_db
from src.utils.logger import logger

AUDIT_TABLE = "data_quality_audit"


def _column_exists(conn, table: str, column: str) -> bool:
    """True if `column` exists on `table` in the current database."""
    sql = (
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = :t AND column_name = :c "
        "AND table_schema = current_schema()"
    )
    return conn.execute(text(sql), {"t": table, "c": column}).first() is not None


def _ensure_raw_row_hash(conn) -> bool:
    """Add the raw_row_hash column to taxi_trips if missing (Week 4 migration).

    Returns True if the column is now available (existed or just added).
    """
    if _column_exists(conn, "taxi_trips", "raw_row_hash"):
        return True
    logger.info("Column taxi_trips.raw_row_hash missing — applying migration…")
    conn.execute(text("ALTER TABLE taxi_trips ADD COLUMN raw_row_hash VARCHAR(32)"))
    conn.execute(text(
        "CREATE INDEX IF NOT EXISTS idx_trips_raw_row_hash ON taxi_trips (raw_row_hash)"
    ))
    logger.info("raw_row_hash column added (NULL for existing rows).")
    return True


def _log_check(conn, check_name: str, layer: str, table_name: str, rule_type: str,
               expected: str, actual: str, passed: bool, message: str) -> None:
    """Insert a DQ check result into the audit table."""
    conn.execute(
        text(
            f"INSERT INTO {AUDIT_TABLE} "
            "(check_name, layer, table_name, rule_type, expected, actual, passed, message) "
            "VALUES (:name, :layer, :table, :rule, :expected, :actual, :passed, :msg)"
        ),
        {
            "name": check_name,
            "layer": layer,
            "table": table_name,
            "rule": rule_type,
            "expected": expected,
            "actual": actual,
            "passed": passed,
            "msg": message,
        }
    )


def run_completeness_checks(conn) -> int:
    """Verify no critical fields in the warehouse fact have NULL values."""
    cols = ["vendor_id", "pickup_datetime", "dropoff_datetime", "pickup_location_id",
            "dropoff_location_id", "payment_type_id", "fare_amount", "total_amount"]
    failed_checks = 0

    for col in cols:
        check_name = f"completeness_fact_{col}"
        # Count NULLs
        sql = f"SELECT COUNT(*) FROM taxi_trips WHERE {col} IS NULL"
        nulls = conn.execute(text(sql)).scalar_one()

        passed = (nulls == 0)
        msg = f"No nulls found in {col}" if passed else f"Found {nulls:,} null values in {col}"
        _log_check(
            conn=conn,
            check_name=check_name,
            layer="warehouse",
            table_name="taxi_trips",
            rule_type="completeness",
            expected="0 nulls",
            actual=f"{nulls} nulls",
            passed=passed,
            message=msg,
        )
        if not passed:
            logger.error(f"Completeness failed: {msg}")
            failed_checks += 1
        else:
            logger.info(f"Completeness ok: {col} has 0 nulls")

    return failed_checks


def run_uniqueness_checks(conn) -> int:
    """Verify trip_id primary keys and raw_row_hash values are unique."""
    failed_checks = 0

    # 1. Check trip_id
    sql = "SELECT COUNT(trip_id) - COUNT(DISTINCT trip_id) FROM taxi_trips"
    dup_pks = conn.execute(text(sql)).scalar_one()
    passed = (dup_pks == 0)
    msg = "Primary key is unique" if passed else f"Found {dup_pks:,} duplicate trip_id values"
    _log_check(
        conn=conn,
        check_name="uniqueness_fact_trip_id",
        layer="warehouse",
        table_name="taxi_trips",
        rule_type="uniqueness",
        expected="0 duplicate PKs",
        actual=f"{dup_pks} duplicates",
        passed=passed,
        message=msg,
    )
    if not passed:
        logger.error(f"Uniqueness failed: {msg}")
        failed_checks += 1
    else:
        logger.info("Uniqueness ok: trip_id PK is unique")

    # 2. Check raw_row_hash (only for rows where it is populated)
    sql = (
        "SELECT COUNT(raw_row_hash) - COUNT(DISTINCT raw_row_hash) "
        "FROM taxi_trips WHERE raw_row_hash IS NOT NULL"
    )
    dup_hashes = conn.execute(text(sql)).scalar_one()
    passed = (dup_hashes == 0)
    msg = "No duplicate row hashes found in fact" if passed else f"Found {dup_hashes:,} duplicate raw_row_hashes"
    _log_check(
        conn=conn,
        check_name="uniqueness_fact_row_hash",
        layer="warehouse",
        table_name="taxi_trips",
        rule_type="uniqueness",
        expected="0 duplicate hashes",
        actual=f"{dup_hashes} duplicates",
        passed=passed,
        message=msg,
    )
    if not passed:
        logger.error(f"Uniqueness failed: {msg}")
        failed_checks += 1
    else:
        logger.info("Uniqueness ok: raw_row_hash is unique in fact")

    return failed_checks


def run_referential_checks(conn) -> int:
    """Verify every FK in the fact points to an existing dimension PK."""
    failed_checks = 0

    checks = [
        {
            "name": "ri_fact_vendor",
            "fact_col": "vendor_id",
            "dim_table": "vendors",
            "dim_col": "vendor_id",
        },
        {
            "name": "ri_fact_payment_type",
            "fact_col": "payment_type_id",
            "dim_table": "payment_types",
            "dim_col": "payment_type_id",
        },
        {
            "name": "ri_fact_rate_code",
            "fact_col": "rate_code_id",
            "dim_table": "rate_codes",
            "dim_col": "rate_code_id",
        },
        {
            "name": "ri_fact_pickup_location",
            "fact_col": "pickup_location_id",
            "dim_table": "locations",
            "dim_col": "location_id",
        },
        {
            "name": "ri_fact_dropoff_location",
            "fact_col": "dropoff_location_id",
            "dim_table": "locations",
            "dim_col": "location_id",
        },
    ]

    for c in checks:
        # Left join fact to dim, count where dim PK is null
        sql = (
            f"SELECT COUNT(*) FROM taxi_trips t "
            f"LEFT JOIN {c['dim_table']} d ON d.{c['dim_col']} = t.{c['fact_col']} "
            f"WHERE t.{c['fact_col']} IS NOT NULL AND d.{c['dim_col']} IS NULL"
        )
        orphans = conn.execute(text(sql)).scalar_one()

        passed = (orphans == 0)
        msg = f"Referential integrity ok — 0 orphans for {c['fact_col']}" if passed \
            else f"Found {orphans:,} orphaned taxi_trips referencing non-existent {c['dim_table']}"
        _log_check(
            conn=conn,
            check_name=c["name"],
            layer="warehouse",
            table_name="taxi_trips",
            rule_type="referential_integrity",
            expected="0 orphans",
            actual=f"{orphans} orphans",
            passed=passed,
            message=msg,
        )
        if not passed:
            logger.error(f"Referential integrity failed: {msg}")
            failed_checks += 1
        else:
            logger.info(f"Referential integrity ok: {c['fact_col']} -> {c['dim_table']}")

    return failed_checks


def run_all_checks() -> dict:
    """Run all DQ checks, write to audit table, and return a summary."""
    engine, _ = init_db()
    start_time = time.perf_counter()

    logger.info("Initializing Data Quality Checks…")
    # Ensure quality audit table exists
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS data_quality_audit ("
                "audit_id BIGSERIAL PRIMARY KEY, "
                "run_id BIGINT, "
                "check_name VARCHAR(100) NOT NULL, "
                "layer VARCHAR(20) NOT NULL, "
                "table_name VARCHAR(100) NOT NULL, "
                "rule_type VARCHAR(30) NOT NULL, "
                "expected TEXT, "
                "actual TEXT, "
                "passed BOOLEAN NOT NULL, "
                "message TEXT, "
                "checked_at TIMESTAMP NOT NULL DEFAULT now()"
                ")"
            )
        )

    with engine.begin() as conn:
        failed = 0
        failed += run_completeness_checks(conn)
        # Make sure raw_row_hash exists (Week 4 migration) before checking hashes.
        _ensure_raw_row_hash(conn)
        failed += run_uniqueness_checks(conn)
        failed += run_referential_checks(conn)

    # Retrieve summary of this run (after transaction commits so all rows are visible)
    with engine.begin() as conn:
        total_checks = conn.execute(text("SELECT COUNT(*) FROM data_quality_audit "
                                         "WHERE checked_at >= now() - interval '1 minute'")).scalar_one()

    elapsed = time.perf_counter() - start_time
    logger.info(
        f"Data Quality validation finished in {elapsed:.2f}s. "
        f"Passed: {total_checks - failed}/{total_checks} checks. Failed: {failed}"
    )

    return {
        "total_checks": total_checks,
        "failed_checks": failed,
        "passed_checks": total_checks - failed,
        "elapsed_s": round(elapsed, 3)
    }


if __name__ == "__main__":
    run_all_checks()
