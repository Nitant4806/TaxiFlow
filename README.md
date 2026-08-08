# TaxiFlow

A production-style NYC Yellow Taxi data engineering pipeline — from raw parquet
ingestion through validation, cleaning, PostgreSQL persistence, SQL analytics,
containerization, orchestration, and a reporting layer.

Dataset: `yellow_tripdata_2026-01.parquet` (3,724,889 raw records).

Seven-week internship narrative mapping → see `docs/handover.md`.

---

## 7-Week Internship Map (Ultron Technologies)

| Week | Focus                          | Deliverables in this repo                                                |
|------|--------------------------------|---------------------------------------------------------------------------|
| 1    | Infra & tools onboarding        | pydantic-settings, logger, `docs/conventions.md`, `docs/schemas.md`, `docs/data_dictionary.md` |
| 2    | Data ingestion & staging         | `src/ingestion/staging_loader.py`, `sql/ddl/01_staging.sql`, `stg_yellow_trips` + `load_runs` |
| 3    | Database design & dimensional modeling | `sql/ddl/04_star_schema.sql`, `docs/schemas.md` (star schema, surrogate keys) |
| 4    | ETL transformation & business rules | `src/etl/transform.py`, `sql/etl/transform_facts.sql` (staging→fact, FK resolution, hash SCD) |
| 5    | Data quality & validation         | `src/dq/checks.py`, `sql/ddl/02_quality_audit.sql`, `data_quality_audit` table |
| 6    | Performance optimization & indexing | `sql/perf/benchmark_indexes.sql`, `scripts/benchmark_indexes.py`, `docs/performance.md` |
| 7    | Analytics, visualization & docs   | `sql/views/analytics_views.sql`, `src/analytics/runner.py`, `dashboard/app.py`, `docs/handover.md` |

---

## Phase Overview (engineering view)

| # | Phase | Status | Description |
|---|-------|--------|-------------|
| 1 | Project setup & config | ✅ Done | pydantic-settings, logging, requirements, .env |
| 2 | Ingestion | ✅ Done | Read parquet, schema check (src/ingestion/reader.py) |
| 3 | Validation | ✅ Done | 13 rules; produces valid + rejected + reasons (src/validation/validator.py) |
| 4 | Cleaning | ✅ Done | Type cast, fill nulls, cap outliers, dedupe, derived cols (src/cleaning/cleaner.py) |
| 5 | Quality reporting | ✅ Done | JSON + console report (src/reporting/) |
| 6 | PostgreSQL persistence | ✅ Done | ORM models, schema.sql, seed lookups, bulk load (src/database/) |
| 7 | SQL analytics | ✅ Done | sql/analytics/*.sql + src/analytics/runner.py + CSV/JSON exports |
| 8 | Docker containerization | ✅ Done | Dockerfile + docker-compose.yml (db + pipeline + analytics) |
| 9 | Orchestration | ✅ Done | airflow/dags/taxiflow_dag.py (ingest→validate→clean→load→analytics) |
| 10 | Reporting/dashboard | ✅ Done | Streamlit app (dashboard/app.py) — offline CSVs + live SQL |

---

## Pipeline (Phases 1–6) — current flow

```
raw parquet
   │  read_parquet (ingestion)
   ▼
validate_columns + validate_dataframe  (13 rules) → valid_df, rejected_df
   │
   ▼
clean_dataset (cast → fill nulls → cap → dedupe → standardize → derived)
   │
   ├──▶ data/processed/clean_trips.parquet
   ▼
load_to_database
   ├── create_tables (ORM / schema.sql)
   ├── seed_all (vendors, payment_types, rate_codes, 265 locations)
   └── load_trips  (SQLAlchemy Core bulk insert, single transaction)
   ▼
quality_report (console + reports/quality_report.json)
```

Run:
```bash
python main.py
```

### Database
- 5 tables: `vendors`, `payment_types`, `rate_codes`, `locations`, `taxi_trips`
- Connection via SQLAlchemy (`postgresql+psycopg://`) — settings in `.env`
- Load: bulk INSERT in one transaction (rerun-safe via `DELETE` first)

---

## Phase 7 — SQL Analytics

Versioned queries in `sql/analytics/`, executed by `src/analytics/runner.py`:

| File | KPI |
|------|-----|
| `01_daily_trips.sql` | trips & avg fare/distance/duration per day |
| `02_hourly_demand.sql` | pickups by hour, weekday vs weekend |
| `03_zone_summary.sql` | top pickup & dropoff zones |
| `04_vendor_comparison.sql` | market share, avg fare, tip % by vendor |
| `05_payment_mix.sql` | payment type distribution |
| `06_tip_behavior.sql` | avg tip % by hour & distance bucket |
| `07_speed_analysis.sql` | avg speed (mph) by hour |

Run:
```bash
python -m src.analytics.runner          # run all
python -m src.analytics.runner 04       # run only 04_vendor_comparison
```

Results → `reports/analytics/<name>.csv` + `analytics_summary.json`.

## Phase 8 — Docker

`docker-compose.yml` defines three services:

- `db` — Postgres 16 (healthcheck + persistent volume)
- `pipeline` — runs the full ETL against the container DB
- `analytics` — runs Phase 7 against the container DB

```bash
docker compose up -d db                        # start postgres
docker compose run --rm pipeline               # ingest→validate→clean→load
docker compose run --rm analytics              # populate reports/analytics/
```

`.dockerignore` keeps `.venv/`, logs, local `.env`, and processed parquet out
of the image.

## Phase 9 — Orchestration (Airflow)

`airflow/dags/taxiflow_dag.py` — DAG `taxiflow_pipeline`, `@daily`, with
retries (2, exp backoff), 20-min SLA, and 30-min DAG-run timeout.

Task graph: `ingest → validate → clean → load → analytics`

Rowcounts flow between tasks via XCom so they're visible in the Airflow UI.

Run locally:
```bash
docker run -d --name airflow -p 8080:8080 \
    -v $(pwd)/airflow:/opt/airflow/dags apache/airflow standalone
```
Open http://localhost:8080 and enable `taxiflow_pipeline`.

## Phase 10 — Reporting dashboard (Streamlit)

`dashboard/app.py` — visualizes Phase 7 results two ways:

- **Offline** — reads the CSVs from `reports/analytics/` (works after a run)
- **Live** — executes any `sql/analytics/*.sql` against PostgreSQL

```bash
pip install streamlit plotly
streamlit run dashboard/app.py
```

Charts: daily trips/fare, hourly demand (weekday vs weekend), top zones,
vendor market share, payment mix, tip % by hour/distance, avg speed by hour.

---

## Tech stack
- Python 3.11, pandas, pyarrow
- pydantic / pydantic-settings (config)
- SQLAlchemy 2.0 + psycopg3 (PostgreSQL)
- pytest (tests)
- Docker / docker-compose (Phase 8)
- Apache Airflow (Phase 9)
