"""TaxiFlow Airflow DAG — Phase 9.

Orchestrates the full TaxiFlow pipeline as discrete, observable tasks:

    ingest → validate → clean → load → analytics

Each task is a thin Python callable over the existing `src.*` modules.
Rowcounts and summaries are passed between tasks via XCom so that
the Airflow UI surfaces them in task instance → XCom.

Schedule: daily. Retries: 2 (exp backoff). SLA: 20 min.

Run locally with the Airflow standalone image:
    docker run -d --name airflow -p 8080:8080 -v $(pwd)/airflow:/opt/airflow/dags \
        apache/airflow standalone
Then open http://localhost:8080 and enable `taxiflow_pipeline`.
"""

from __future__ import annotations

import sys
from pathlib import Path

from airflow.models import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

# Make the project root importable when the DAG is loaded inside Airflow.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_ARGS = {
    "owner": "taxiflow",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": 60,           # 1 min between retries
    "retry_exponential_backoff": True,
    "max_retry_delay": 600,
    "sla": 20 * 60,              # 20 min SLA
}

DAG_ID = "taxiflow_pipeline"


# ── Task callables ─────────────────────────────────────────────────────
def task_ingest(**context):
    """Read the raw parquet and return the DataFrame via XCom serialization."""
    from src.ingestion.reader import read_parquet

    df = read_parquet()
    context["ti"].xcom_push(key="raw_rows", value=int(len(df)))
    # Pass only the rowcount upstream; the dataframe itself is re-read in the
    # validate task to avoid pickling 3.7M rows through XCom.
    return {"raw_rows": int(len(df))}


def task_validate(**context):
    """Validate the raw dataset; push valid/rejected counts to XCom."""
    from src.ingestion.reader import read_parquet
    from src.validation.validator import validate_columns, validate_dataframe

    df = read_parquet()
    missing = validate_columns(df)
    if missing:
        raise ValueError(f"Schema validation failed — missing columns: {missing}")

    valid_df, rejected_df, summary = validate_dataframe(df)
    context["ti"].xcom_push(key="valid_rows", value=int(len(valid_df)))
    context["ti"].xcom_push(key="rejected_rows", value=int(len(rejected_df)))
    return {
        "valid_rows": int(len(valid_df)),
        "rejected_rows": int(len(rejected_df)),
        "reasons": summary,
    }


def task_clean(**context):
    """Clean the validated data; persist to parquet; push clean count."""
    from src.ingestion.reader import read_parquet
    from src.validation.validator import validate_columns, validate_dataframe
    from src.cleaning.cleaner import clean_dataset

    df = read_parquet()
    validate_columns(df)
    valid_df, _, _ = validate_dataframe(df)
    clean_df = clean_dataset(valid_df)

    Path("data/processed").mkdir(parents=True, exist_ok=True)
    clean_df.to_parquet("data/processed/clean_trips.parquet", index=False)
    context["ti"].xcom_push(key="clean_rows", value=int(len(clean_df)))
    return {"clean_rows": int(len(clean_df))}


def task_load(**context):
    """Seed lookups + bulk load cleaned trips into PostgreSQL."""
    from src.config.settings import settings
    from src.database.connection import init_db, create_tables
    from src.database.seed import seed_all
    from src.database.loader import load_trips

    engine, SessionFactory = init_db()
    create_tables(engine)

    import pandas as pd
    clean_df = pd.read_parquet("data/processed/clean_trips.parquet")

    with SessionFactory() as session:
        seed_all(session, settings.ZONE_LOOKUP_PATH)
        rows_loaded = load_trips(clean_df, session)

    context["ti"].xcom_push(key="rows_loaded", value=int(rows_loaded))
    return {"rows_loaded": int(rows_loaded)}


def task_analytics(**context):
    """Run the SQL analytics layer against the populated database."""
    from src.analytics.runner import run_all

    summary = run_all()
    context["ti"].xcom_push(key="analytics_queries", value=summary["total_queries"])
    return {
        "total_queries": summary["total_queries"],
        "ok": summary["ok"],
        "failed": summary["failed"],
    }


# ── DAG definition ─────────────────────────────────────────────────────
with DAG(
    dag_id=DAG_ID,
    default_args=DEFAULT_ARGS,
    description="NYC Yellow Taxi: ingest → validate → clean → load → analytics",
    schedule_interval="@daily",
    start_date=days_ago(1),
    catchup=False,
    tags=["taxiflow", "nyc", "etl"],
    dagrun_timeout=30 * 60,    # fail the whole DAG run after 30 min
) as dag:

    ingest = PythonOperator(task_id="ingest", python_callable=task_ingest)
    validate = PythonOperator(task_id="validate", python_callable=task_validate)
    clean = PythonOperator(task_id="clean", python_callable=task_clean)
    load = PythonOperator(task_id="load", python_callable=task_load)
    analytics = PythonOperator(task_id="analytics", python_callable=task_analytics)

    ingest >> validate >> clean >> load >> analytics
