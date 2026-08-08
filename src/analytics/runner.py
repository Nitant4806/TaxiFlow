"""SQL analytics runner — Phase 7.

Executes every `sql/analytics/*.sql` file against PostgreSQL via SQLAlchemy,
saves each result to `reports/analytics/<name>.csv`, and writes a combined
`reports/analytics/analytics_summary.json` with rowcounts and timings.

Read-only: no writes to the database.

Usage:
    python -m src.analytics.runner            # run all
    python -m src.analytics.runner 04         # run only 04_vendor_comparison.sql
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Iterable

import pandas as pd
from sqlalchemy import text

from src.database.connection import init_db
from src.utils.logger import logger

SQL_DIR = Path("sql/analytics")
OUT_DIR = Path("reports/analytics")


def _discover_queries() -> list[tuple[str, Path]]:
    """Return list of (name, path) for every .sql file in SQL_DIR, sorted."""
    files = sorted(SQL_DIR.glob("*.sql"))
    return [(f.stem, f) for f in files]


def run_one(name: str, path: Path, engine) -> dict:
    """Execute one .sql file and save its result. Returns a small summary dict."""
    sql = path.read_text(encoding="utf-8").strip().rstrip(";").strip()
    if not sql:
        logger.warning(f"{name}: empty SQL, skipping")
        return {"name": name, "rows": 0, "elapsed_s": 0.0, "status": "empty"}

    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            df = pd.read_sql_query(text(sql), conn)
    except Exception as exc:
        elapsed = time.perf_counter() - start
        logger.error(f"{name}: query failed ({elapsed:.2f}s): {exc}")
        return {"name": name, "rows": 0, "elapsed_s": round(elapsed, 3),
                "status": f"failed: {exc}"}

    elapsed = time.perf_counter() - start
    out_csv = OUT_DIR / f"{name}.csv"
    df.to_csv(out_csv, index=False)

    logger.info(f"{name}: {len(df):,} rows in {elapsed:.2f}s → {out_csv}")
    return {
        "name": name,
        "rows": int(len(df)),
        "elapsed_s": round(elapsed, 3),
        "columns": list(df.columns),
        "status": "ok",
    }


def run_all(only: Iterable[str] | None = None) -> dict:
    """Run every analytics query (optionally filtered by `only`).

    Returns the summary dict written to analytics_summary.json.
    """
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    queries = _discover_queries()
    if not queries:
        logger.warning(f"No .sql files found in {SQL_DIR}")
        return {"queries": []}

    if only:
        only_set = set(only)
        queries = [(n, p) for n, p in queries if n in only_set or
                   any(n.startswith(o) for o in only_set)]
        if not queries:
            logger.warning(f"No queries matched filter: {only}")
            return {"queries": []}

    engine, _ = init_db()
    logger.info(f"Running {len(queries)} analytics query/pair against PostgreSQL…")

    results = []
    total_start = time.perf_counter()
    for name, path in queries:
        results.append(run_one(name, path, engine))
    total_elapsed = time.perf_counter() - total_start

    summary = {
        "total_queries": len(results),
        "total_elapsed_s": round(total_elapsed, 3),
        "ok": sum(1 for r in results if r["status"] == "ok"),
        "failed": sum(1 for r in results if r["status"] != "ok"),
        "queries": results,
    }
    summary_path = OUT_DIR / "analytics_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info(
        f"Analytics complete — {summary['ok']}/{summary['total_queries']} ok "
        f"in {total_elapsed:.2f}s → {summary_path}"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint. Optional positional args filter by query name prefix."""
    import sys
    args = argv or sys.argv[1:]
    only = [a for a in args if not a.startswith("-")]
    summary = run_all(only=only or None)
    return 0 if summary.get("failed", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
