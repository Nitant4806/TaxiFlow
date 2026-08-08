import time

import pandas as pd

from src.cleaning.cleaner import clean_dataset
from src.config.settings import settings
from src.ingestion.reader import read_parquet
from src.reporting.quality_report import generate_quality_report
from src.reporting.report_writer import display_quality_report, save_quality_report
from src.utils.logger import logger
from src.validation.validator import validate_columns, validate_dataframe

start_time = time.perf_counter()


def load_to_database(clean_df: pd.DataFrame) -> int:
    """Seed lookups and load cleaned trips into PostgreSQL.

    Returns number of trips loaded, or 0 if DB is unavailable.
    """
    try:
        from src.database.connection import init_db, create_tables
        from src.database.seed import seed_all
        from src.database.loader import load_trips

        engine, SessionFactory = init_db()
        create_tables(engine)

        with SessionFactory() as session:
            seed_all(session, settings.ZONE_LOOKUP_PATH)
            rows_loaded = load_trips(clean_df, session)

        logger.info(f"Database load complete: {rows_loaded:,} trips")
        return rows_loaded

    except Exception as exc:
        logger.warning(f"Database load skipped — {exc}")
        return 0


def main():
    logger.info("Pipeline Started")

    # ── 1. Read dataset ──────────────────────────────────────────────
    df = read_parquet()

    # ── 2. Schema validation ─────────────────────────────────────────
    missing = validate_columns(df)
    if missing:
        logger.error(f"Pipeline aborted — missing columns: {missing}")
        return

    # ── 3. Data validation ───────────────────────────────────────────
    valid_df, rejected_df, rejection_summary = validate_dataframe(df)

    # ── 4. Cleaning ──────────────────────────────────────────────────
    clean_df = clean_dataset(valid_df)

    # ── 5. Save cleaned data ─────────────────────────────────────────
    clean_df.to_parquet("data/processed/clean_trips.parquet", index=False)
    logger.info("Saved cleaned data to data/processed/clean_trips.parquet")

    # ── 6. Load to PostgreSQL ────────────────────────────────────────
    rows_loaded = load_to_database(clean_df)

    # ── 7. Report ────────────────────────────────────────────────────
    report = generate_quality_report(
        df,
        clean_df,
        rejected_df,
        rejection_summary,
        rows_loaded=rows_loaded,
    )
    display_quality_report(report)
    save_quality_report(report)

    # ── Done ─────────────────────────────────────────────────────────
    execution_time = time.perf_counter() - start_time
    logger.info(f"Execution Time: {execution_time:.2f} seconds")
    logger.info("Pipeline Finished Successfully")


if __name__ == "__main__":
    main()
