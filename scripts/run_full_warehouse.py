"""Orchestrates the layered warehouse flow (Weeks 2-7) as a single command:

    staging load  →  ETL transform  →  data quality checks  →  analytics

Usage:
    python scripts/run_full_warehouse.py
"""

from __future__ import annotations

import time

from src.utils.logger import logger


def main() -> int:
    start = time.perf_counter()
    logger.info("=== Full warehouse flow: staging → transform → DQ → analytics ===")

    from src.ingestion.staging_loader import load_staging
    from src.etl.transform import transform
    from src.dq.checks import run_all_checks
    from src.analytics.runner import run_all

    logger.info("— Step 1/4: staging load —")
    staged = load_staging()

    logger.info("— Step 2/4: warehouse transform (staging → fact) —")
    loaded = transform()

    logger.info("— Step 3/4: data quality checks —")
    dq = run_all_checks()

    logger.info("— Step 4/4: analytics —")
    analytics = run_all()

    logger.info(
        f"=== Done in {time.perf_counter() - start:.2f}s — "
        f"staged={staged:,}, loaded={loaded:,}, "
        f"dq_passed={dq['passed_checks']}/{dq['total_checks']}, "
        f"analytics_ok={analytics['ok']}/{analytics['total_queries']} ==="
    )
    return 0 if dq["failed_checks"] == 0 and analytics["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
