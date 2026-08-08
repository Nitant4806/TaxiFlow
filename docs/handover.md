# TaxiFlow — Handover Documentation (Week 7)

This document summarises the project for handover to the analytics team.

## 1. Data sources
- **Source**: NYC Taxi & Limousine Commission — Yellow Trip Records, Jan 2026
- **Raw files**:
  - `data/raw/yellow_tripdata_2026-01.parquet` (3,724,889 trips)
  - `data/raw/taxi_zone_lookup.csv` (265 zones)
- **Volume**: ~3.7M rows / month, ~64 MB parquet
- **Delivery cadence**: monthly parquet drops

See `docs/data_dictionary.md` for the full column dictionary.

## 2. Pipeline (ingest → validate → clean → load → analyse)

| Step            | Module                                | Output                              |
|-----------------|---------------------------------------|--------------------------------------|
| Read            | `src/ingestion/reader.py`              | pandas DataFrame                      |
| Stage (raw copy)| `src/ingestion/staging_loader.py`     | `stg_yellow_trips` (verbatim + hash) |
| Validate        | `src/validation/validator.py`         | valid_df + rejected_df + reasons      |
| Clean           | `src/cleaning/cleaner.py`             | typed, filled, derived columns         |
| Load (fact)      | `src/database/loader.py`              | `taxi_trips` (fact)                  |
| Transform       | `src/etl/transform.py`                | staging → fact (hash change det.)    |
| DQ Audit        | `src/dq/checks.py`                    | `data_quality_audit`                 |
| Analytics       | `src/analytics/runner.py`             | `reports/analytics/*.csv`            |

## 3. Schema design

Layered warehouse:
```
raw  →  staging (stg_yellow_trips, verbatim)  →  warehouse (fact_taxi_trips + dims)
```

Star schema (see `docs/schemas.md`):
- **Fact** `taxi_trips` (grain = one trip), surrogate key `trip_id`.
- **Dimensions**: `vendors`, `payment_types`, `rate_codes`, `locations`.
- **Control**: `load_runs` (per-run traceability), `data_quality_audit` (DQ).
- **Hash change detection**: `raw_row_hash MD5` carried from staging to fact.

DDL:
- `sql/ddl/01_staging.sql` — staging + load_runs
- `sql/ddl/02_quality_audit.sql` — DQ audit
- `sql/ddl/03_add_fact_row_hash.sql` — fact row hash migration
- `sql/ddl/04_star_schema.sql` — full star schema from scratch
- `src/database/models.py` — SQLAlchemy ORM (mirrors the same schema)

## 4. Data quality framework

`src/dq/checks.py` runs three families of checks and logs every result
to `data_quality_audit`:

| Rule type                  | Examples                                                  |
|----------------------------|-----------------------------------------------------------|
| Completeness               | NULLs in fare_amount, pickup/dropoff, locations           |
| Uniqueness                 | Duplicate `trip_id`; duplicate `raw_row_hash`            |
| Referential integrity      | Orphan fact rows against vendors/payment/rate/location   |

Run:
```bash
python -m src.dq.checks
```

## 5. Performance tuning

- Seven + indexes on `taxi_trips` (see `docs/performance.md`).
- Benchmark: `python scripts/benchmark_indexes.py` → `reports/performance_benchmark.json`.
- Strategy: index the fact heavily, leave small dims PK-only.

## 6. Analytics

- `sql/analytics/*.sql` — 7 KPI query files (daily/hourly/zone/vendor/payment/tip/speed).
- `sql/views/analytics_views.sql` — 4 reusable SQL views (`v_daily_trips`,
  `v_hourly_demand`, `v_zone_performance`, `v_vendor_market_share`).
- `src/analytics/runner.py` — runs all queries, exports CSVs + JSON summary.
- `dashboard/app.py` (Streamlit) — offline charts from CSVs or live SQL.

Run:
```bash
python -m src.analytics.runner         # produce CSVs
streamlit run dashboard/app.py         # open dashboard
```

## 7. Orchestration

Two orchestration paths:

- **Phase 9 — Airflow**: `airflow/dags/taxiflow_dag.py` (DAG `taxiflow_pipeline`)
  - `ingest → validate → clean → load → analytics`
  - Retries 2 (exp backoff), 20-min SLA, XCom rowcounts.
- **Phase 8 — Docker**: `docker-compose.yml` (db + pipeline + analytics).
  - `docker compose up -d db`
  - `docker compose run --rm pipeline`
  - `docker compose run --rm analytics`

## 8. End-to-end run (fresh environment)

```bash
# 1. Install deps
pip install -r requirements.txt

# 2. Configure
cp .env.example .env       # edit DB creds

# 3. Run pipeline (Phase 1-6)
python main.py

# 4. Run analytics (Phase 7)
python -m src.analytics.runner

# 5. Run data quality (Week 5)
python -m src.dq.checks

# 6. (Optional) dashboard
pip install streamlit plotly
streamlit run dashboard/app.py

# 7. (Optional) performance benchmark
python scripts/benchmark_indexes.py
```

## 9. Directory map

```
TaxiFlow/
├── data/raw/             # source files (git-ignored)
├── data/processed/       # cleaned parquet (git-ignored)
├── docs/                 # data_dictionary, schemas, conventions, performance, handover
├── sql/
│   ├── analytics/        # KPI query files
│   ├── ddl/              # CREATE TABLE / migrations
│   ├── etl/              # transformation SQL reference
│   ├── perf/             # EXPLAIN ANALYZE benchmarks
│   └── views/            # analytical SQL views
├── src/
│   ├── config/  cleaning/  database/
│   ├── ingestion/  validation/  reporting/
│   ├── etl/        dq/        analytics/
│   └── utils/
├── scripts/            # one-off scripts (benchmark)
├── airflow/dags/       # Airflow DAG
├── dashboard/          # Streamlit
├── reports/            # JSON + CSV outputs
├── logs/               # app logs (git-ignored)
└── main.py             # full pipeline orchestrator
```

## 10. Handover notes

- The DB load is currently ~13 min (4,695 rows/sec) via SQLAlchemy bulk inserts.
  The psycopg3 `COPY` API hangs on this machine; see git history for attempts.
  Future optimization: chunked multi-VALUES `INSERT` with `text()`.
- Reruns of `main.py` truncate and reload `taxi_trips` (~3.6M rows, rerun-safe).
- `stg_yellow_trips` is full-replaced each staging run (idempotent).
- The ETL transform (`src/etl/transform.py`) uses `raw_row_hash` to skip
  already-processed rows, enabling incremental loads when staging is refreshed.
- DQ check results live in `data_quality_audit` — query the last run with:
  `SELECT * FROM data_quality_audit ORDER BY audit_id DESC LIMIT 20;`
