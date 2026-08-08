# TaxiFlow — Naming Conventions & Data Governance

This document captures the team conventions followed across the TaxiFlow
project. They mirror the standards used by the Ultron Technologies analytics
engineering group and ensure consistent, reviewable code.

## Repository layout
```
TaxiFlow/
├── data/           # raw + processed datasets (git-ignored)
├── sql/
│   ├── ddl/        # CREATE TABLE / schema statements
│   ├── etl/        # staging → warehouse transformation SQL
│   ├── perf/       # indexing & EXPLAIN benchmarks
│   ├── views/      # analytical SQL views
│   └── analytics/  # KPI query files
├── src/
│   ├── ingestion/  # readers + staging loaders
│   ├── cleaning/   # validation + cleaning
│   ├── database/   # ORM models, connection, seed
│   ├── etl/        # warehouse transforms (staging → fact)
│   ├── dq/         # data quality checks + audit
│   ├── analytics/  # analytics query runner
│   ├── reporting/  # quality report writer
│   └── config/     # pydantic settings
├── airflow/dags/   # orchestration
├── dashboard/      # Streamlit app
├── reports/        # human-readable outputs (JSON/CSV)
├── logs/           # application logs
└── docs/           # this folder
```

## Naming conventions
- **Tables (fact)**:    `fact_<entity>`         (e.g. `fact_taxi_trips`)
- **Tables (dimension)**: `dim_<entity>`       (e.g. `dim_location`)
- **Tables (staging)**: `stg_<source>_<entity>` (e.g. `stg_yellow_trips`)
- **Tables (bridge)**: `br_<entity1>_<entity2>`
- **Primary keys**:     `<table_singular>_id`  (e.g. `trip_id`, `location_id`)
- **Foreign keys**:     `<referenced_singular>_id` (e.g. `vendor_id`)
- **Boolean flags**:    `is_<adjective>`       (e.g. `is_weekend`)
- **Timestamps**:       `<event>_datetime` / `<event>_date`
- **Surrogate keys**:    SERIAL IDENTITY, never expose source keys to BI.

## Type discipline
| Concept        | PostgreSQL type          |
|----------------|--------------------------|
| Monetary       | NUMERIC(10,2), NOT NULL unless nullable |
| Distance       | NUMERIC(8,2)             |
| Counts         | SMALLINT / INT          |
| Identifiers    | SMALLINT (FK) / INT     |
| Time           | TIMESTAMP (no tz)        |
| Audit row hash | BYTEA                    |

## Data governance
- **No destructive writes** from analysts. Only the ETL role writes.
- **Every load is rerun-safe**: staging and fact loads prefix-DELETE or use
  `WHERE load_run_id = ...` + swap.
- **Every load run is recorded** in `load_runs` with row counts + duration.
- **Every DQ check is recorded** in `data_quality_audit` with expected vs
  actual, status, and message — auditable by stakeholders.
- **Secrets** (DB password) live in `.env` only; `.env` is git-ignored.

## Branch + commit
- `main` stays green; chart work happens on feature branches.
- Commit messages: `<area>: <imperative>` (e.g. `dq: add trip_distance RI check`).
