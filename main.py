"""TaxiFlow pipeline — auto-detects any dataset and cleans it.

Usage:
    python main.py                              # auto-detect dataset in data/raw/
    python main.py data/raw/uber_trips.csv      # specific file
"""
import sys
import time
from pathlib import Path

import pandas as pd

from src.config.settings import settings
from src.utils.logger import logger

start_time = time.perf_counter()


def detect_dataset() -> str:
    """Auto-detect the dataset file in data/raw/."""
    raw_dir = Path(settings.RAW_DATA_PATH).parent
    if not raw_dir.exists():
        raw_dir.mkdir(parents=True, exist_ok=True)

    # Check CLI argument first
    if len(sys.argv) > 1:
        path = sys.argv[1]
        if not Path(path).exists():
            logger.error(f"File not found: {path}")
            sys.exit(1)
        return path

    # Auto-detect: find all datasets in data/raw/ (exclude lookup tables)
    exclude = {"taxi_zone_lookup.csv"}
    datasets = sorted(
        f for f in raw_dir.glob("*.parquet")
        if f.name not in exclude
    ) + sorted(
        f for f in raw_dir.glob("*.csv")
        if f.name not in exclude
    )
    if not datasets:
        logger.error(f"No dataset found in {raw_dir}. Place a .parquet or .csv file there.")
        sys.exit(1)

    if len(datasets) == 1:
        return str(datasets[0])

    # Multiple datasets found — let user choose
    print("\nAvailable datasets:")
    for i, f in enumerate(datasets, 1):
        print(f"  {i}. {f.name}")
    choice = input(f"\nSelect dataset (1-{len(datasets)}): ").strip()
    try:
        return str(datasets[int(choice) - 1])
    except (ValueError, IndexError):
        logger.error("Invalid choice")
        sys.exit(1)


def run_taxi_pipeline(df: pd.DataFrame, file_path: str) -> None:
    """Original NYC taxi pipeline with fixed schema validation."""
    from src.cleaning.cleaner import clean_dataset
    from src.reporting.quality_report import generate_quality_report
    from src.reporting.report_writer import display_quality_report, save_quality_report
    from src.validation.validator import validate_columns, validate_dataframe

    missing = validate_columns(df)
    if missing:
        logger.error(f"Pipeline aborted — missing columns: {missing}")
        return

    valid_df, rejected_df, rejection_summary = validate_dataframe(df)
    clean_df = clean_dataset(valid_df)

    clean_df.to_parquet("data/processed/clean_trips.parquet", index=False)
    logger.info("Saved cleaned data to data/processed/clean_trips.parquet")

    rows_loaded = load_to_database(clean_df)

    report = generate_quality_report(df, clean_df, rejected_df, rejection_summary, rows_loaded=rows_loaded)
    display_quality_report(report)
    save_quality_report(report)


def run_ai_pipeline(df: pd.DataFrame, file_path: str) -> None:
    """AI-powered pipeline: auto-detect schema, clean, load, and run analytics."""
    from src.ai.schema_detector import detect_schema, apply_config
    from src.database.connection import init_db
    from src.database.loader import load_any

    logger.info(f"AI auto-detecting schema for: {file_path}")

    # AI detects schema, generates config, applies cleaning
    config = detect_schema(df)
    cleaned = apply_config(df, config)

    # Save cleaned output
    out_name = Path(file_path).stem
    out_path = f"data/processed/clean_{out_name}.parquet"
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    cleaned.to_parquet(out_path, index=False)
    logger.info(f"Saved cleaned data → {out_path}")

    # Load to PostgreSQL
    table_name = f"dataset_{out_name}"
    try:
        engine, _ = init_db()
        rows_loaded = load_any(cleaned, table_name, engine)
        logger.info(f"Loaded {rows_loaded:,} rows into table '{table_name}'")

        # Run generic analytics
        _run_generic_analytics(engine, table_name, cleaned)

    except Exception as exc:
        logger.warning(f"Database/analytics skipped — {exc}")

    logger.info(f"Pipeline complete — {len(cleaned):,} rows, {len(cleaned.columns)} columns")


def _run_generic_analytics(engine, table_name: str, df: pd.DataFrame) -> None:
    """Run basic analytics on any loaded dataset."""
    from sqlalchemy import text

    logger.info(f"Running analytics on '{table_name}'...")

    # Column stats
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    text_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()

    report = {"table": table_name, "rows": len(df), "columns": len(df.columns)}

    with engine.begin() as conn:
        # Row count
        count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar_one()
        report["db_rows"] = count

        # Numeric column stats
        for col in numeric_cols[:5]:
            safe_col = col.replace("-", "_").replace(" ", "_").lower()
            try:
                stats = conn.execute(text(
                    f"SELECT MIN({safe_col}), MAX({safe_col}), AVG({safe_col}), "
                    f"STDDEV({safe_col}) FROM {table_name} WHERE {safe_col} IS NOT NULL"
                )).fetchone()
                report[f"{col}_stats"] = {
                    "min": round(float(stats[0]), 2) if stats[0] else None,
                    "max": round(float(stats[1]), 2) if stats[1] else None,
                    "avg": round(float(stats[2]), 2) if stats[2] else None,
                }
            except Exception:
                pass

        # Text column top values
        for col in text_cols[:3]:
            safe_col = col.replace("-", "_").replace(" ", "_").lower()
            try:
                top = conn.execute(text(
                    f"SELECT {safe_col}, COUNT(*) as cnt FROM {table_name} "
                    f"GROUP BY {safe_col} ORDER BY cnt DESC LIMIT 5"
                )).fetchall()
                report[f"{col}_top_values"] = {r[0]: r[1] for r in top}
            except Exception:
                pass

    # Save analytics report
    import json
    Path("reports/analytics").mkdir(parents=True, exist_ok=True)
    report_path = f"reports/analytics/{table_name}_analytics.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    logger.info(f"Analytics saved → {report_path}")
    print(f"\nAnalytics for '{table_name}':")
    print(f"  Rows: {count:,}")
    print(f"  Numeric columns: {len(numeric_cols)}")
    print(f"  Text columns: {len(text_cols)}")
    for col in numeric_cols[:5]:
        stats = report.get(f"{col}_stats")
        if stats:
            print(f"  {col}: min={stats['min']}, max={stats['max']}, avg={stats['avg']}")
    print(f"  Full report: {report_path}")


def load_to_database(clean_df: pd.DataFrame) -> int:
    """Load cleaned trips into PostgreSQL."""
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

    # ── 1. Detect dataset ────────────────────────────────────────────
    file_path = detect_dataset()
    logger.info(f"Dataset: {file_path}")

    # ── 2. Read dataset ──────────────────────────────────────────────
    if file_path.endswith(".csv"):
        df = pd.read_csv(file_path)
    else:
        df = pd.read_parquet(file_path)

    logger.info(f"Loaded {len(df):,} rows, {len(df.columns)} columns")

    # ── 3. Route to correct pipeline ─────────────────────────────────
    known_taxi_columns = {"VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime"}
    if known_taxi_columns.issubset(df.columns):
        logger.info("Detected NYC taxi dataset → using fixed pipeline")
        run_taxi_pipeline(df, file_path)
    else:
        logger.info("Unknown dataset → using AI auto-detection pipeline")
        run_ai_pipeline(df, file_path)

    # ── Done ─────────────────────────────────────────────────────────
    execution_time = time.perf_counter() - start_time
    logger.info(f"Execution Time: {execution_time:.2f} seconds")
    logger.info("Pipeline Finished Successfully")


if __name__ == "__main__":
    main()
