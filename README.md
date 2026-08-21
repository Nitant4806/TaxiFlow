# TaxiFlow

**Dual-mode data engineering platform** — processes NYC Yellow Taxi trips (3.7M+ records) with a fixed pipeline, **and** any arbitrary CSV/Parquet dataset via an **AI-powered auto-detection pipeline** (Google Gemini API).

End-to-end: ingestion → validation → cleaning → staging (CDC-ready) → star-schema warehouse → automated data quality → SQL analytics → universal dashboard.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           TAXIFLOW PIPELINE                                 │
└─────────────────────────────────────────────────────────────────────────────┘

INPUT: data/raw/*.csv | *.parquet
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  DETECT DATASET TYPE                                                        │
│  ├─► Has VendorID + tpep_pickup_datetime + tpep_dropoff_datetime           │
│  │     └─► FIXED NYC TAXI PIPELINE (33 required columns, 13 rules)         │
│  └─► Otherwise                                                              │
│        └─► AI PIPELINE (Gemini API analyzes sample → generates YAML config) │
└─────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  FIXED PIPELINE                          │  AI PIPELINE                      │
│  ├─ Read parquet/CSV                     │  ├─ Read dataset                  │
│  ├─ validate_columns (33 cols)           │  ├─ Gemini: schema + stats → JSON │
│  ├─ validate_dataframe (13 rules)        │  ├─ apply_config: drop, parse,    │
│  │   → valid_df + rejected_df + reasons  │  │   cast, fill nulls, warn        │
│  ├─ clean_dataset (6 steps)              │  ├─ Save cleaned parquet          │
│  ├─ Save data/processed/clean_trips.pq   │  ├─ Load to PG (dynamic table)    │
│  ├─ Load to PG (star schema)             │  ├─ Generic analytics (stats)     │
│  └─ Quality report (JSON)                │  └─ Save analytics JSON           │
└─────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYERED WAREHOUSE (scripts/run_full_warehouse.py)                          │
│  ├─ STAGING: raw → stg_yellow_trips (verbatim + raw_row_hash MD5)           │
│  ├─ TRANSFORM: staging → taxi_trips (NEW hashes only, CDC via hash)         │
│  ├─ DATA QUALITY: completeness/uniqueness/RI → data_quality_audit           │
│  └─ ANALYTICS: 7 SQL queries → reports/analytics/*.csv + summary.json       │
└─────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  DASHBOARD (Streamlit)                                                      │
│  ├─ NYC Taxi Analytics (pre-computed CSVs + live SQL)                       │
│  └─ Universal Mode: auto-discovers ANY table, generic charts, live SQL      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL 16 (or Docker)
- Google API key for AI pipeline (optional): https://aistudio.google.com/apikey

### Local (Python)
```bash
# 1. Clone & install
git clone <repo> && cd TaxiFlow
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# Edit .env with your DB credentials + GOOGLE_API_KEY (optional)

# 3. Run pipeline (auto-detects dataset in data/raw/)
python main.py

# 4. Run full warehouse (staging → transform → DQ → analytics)
python scripts/run_full_warehouse.py

# 5. Launch dashboard
pip install streamlit plotly
streamlit run dashboard/app.py
```

### Docker (Recommended)
```bash
# Start PostgreSQL
docker compose up -d db

# Run full pipeline (ingest → validate → clean → load)
docker compose run --rm pipeline

# Run analytics layer
docker compose run --rm analytics

# Dashboard (connects to container DB)
streamlit run dashboard/app.py
```

---

## Pipeline Modes

### Fixed NYC Taxi Pipeline
- **Input**: `yellow_tripdata_2026-01.parquet` (or any NYC Yellow Taxi parquet)
- **Validation**: 33 required columns, 13 rules (nulls, ranges, business logic)
- **Cleaning**: 6-step pipeline → `data/processed/clean_trips.parquet`
- **Warehouse**: Star schema (`taxi_trips` fact + 4 dimensions)
- **Output**: Quality report, loaded DB, analytics CSVs

### AI Auto-Detection Pipeline
- **Input**: Any CSV/Parquet file
- **AI Analysis**: Gemini REST API analyzes 10-row sample + column stats
- **Generated Config**: Column mappings, validations, null strategies, type casts
- **Applied Cleaning**: Dynamic drop/parse/cast/fill based on config
- **Warehouse**: Dynamic table `dataset_{name}` with inferred types
- **Analytics**: Generic numeric stats + top categorical values

---

## Warehouse Schema (Fixed Pipeline)

| Table | Type | Description |
|-------|------|-------------|
| `taxi_trips` | Fact | 3.7M+ trips, grain = one trip, surrogate `trip_id` |
| `vendors` | Dim | 2 vendors (Creative Mobile, VeriFone) |
| `payment_types` | Dim | 7 payment types (Credit, Cash, No Charge, etc.) |
| `rate_codes` | Dim | 7 rate codes (Standard, JFK, Newark, etc.) |
| `locations` | Dim | 265 NYC taxi zones (borough, zone, service_zone) |

**Change Detection**: `raw_row_hash` (MD5) on staging + fact enables idempotent incremental loads.

**Indexes**: 8 B-tree indexes on fact table (pickup_datetime, locations, vendor, payment, rate, date, hash).

---

## Data Quality Framework

Automated checks logged to `data_quality_audit` table:

| Check Type | Rules | Target |
|------------|-------|--------|
| **Completeness** | 8 critical columns NOT NULL | `taxi_trips` |
| **Uniqueness** | PK `trip_id` unique, `raw_row_hash` unique | `taxi_trips` |
| **Referential Integrity** | 5 FKs → dimension PKs | `taxi_trips` → dims |

Run: `python -m src.dq.checks`

---

## Analytics (7 Queries)

| Query | KPI |
|-------|-----|
| `01_daily_trips` | Trips, avg fare/distance/duration per day |
| `02_hourly_demand` | Pickups by hour, weekday vs weekend |
| `03_zone_summary` | Top pickup/dropoff zones by volume |
| `04_vendor_comparison` | Market share, avg fare, tip % by vendor |
| `05_payment_mix` | Payment type distribution |
| `06_tip_behavior` | Avg tip % by hour & distance bucket |
| `07_speed_analysis` | Avg speed (mph) by hour |

Run: `python -m src.analytics.runner` → `reports/analytics/*.csv` + `analytics_summary.json`

---

## Dashboard

**Two modes in one app**:

1. **NYC Taxi Analytics** — Pre-computed CSVs + live SQL for the 7 queries above
2. **Universal Mode** — Auto-discovers ANY PostgreSQL table:
   - Schema explorer (columns, types, row counts)
   - Numeric distributions (histograms, min/avg/max)
   - Categorical distributions (top-N bar charts)
   - Correlation heatmap (numeric columns)
   - Live SQL editor with results + CSV download

```bash
streamlit run dashboard/app.py
```

---

## Project Structure

```
TaxiFlow/
├── main.py                      # Entry point: auto-detects dataset, routes pipeline
├── scripts/
│   ├── run_full_warehouse.py    # Orchestrator: staging → transform → DQ → analytics
│   ├── clean_uber.py            # Uber dataset cleanup helper
│   └── benchmark_indexes.py     # Index performance benchmarking
├── src/
│   ├── config/settings.py       # Pydantic settings (.env)
│   ├── ingestion/
│   │   ├── reader.py            # Parquet/CSV reader
│   │   └── staging_loader.py    # Raw → stg_yellow_trips (CDC hash)
│   ├── validation/validator.py  # 13 rules, rejection tracking
│   ├── cleaning/cleaner.py      # 6-step cleaning + derived cols
│   ├── etl/transform.py         # Staging → fact (CDC via hash)
│   ├── dq/checks.py             # Completeness/Uniqueness/RI → audit table
│   ├── analytics/runner.py      # Executes sql/analytics/*.sql
│   ├── ai/schema_detector.py    # Gemini API → YAML config
│   ├── database/                # SQLAlchemy models, loader, connection
│   └── reporting/               # Quality report + writer
├── sql/
│   ├── ddl/                     # Staging, star schema, quality audit
│   ├── etl/transform_facts.sql  # Staging → fact (SQL version)
│   ├── analytics/               # 7 analytical queries
│   ├── perf/benchmark_indexes.sql
│   └── views/analytics_views.sql
├── dashboard/app.py             # Universal Streamlit dashboard
├── tests/                       # pytest: reader, validator, cleaner, loader
├── data/raw/                    # Input datasets (gitignored)
├── data/processed/              # Cleaned parquet outputs
├── reports/                     # Quality report + analytics CSVs/JSON
├── logs/                        # Pipeline logs
├── docs/                        # Schemas, performance, handover, conventions
├── docker-compose.yml           # db + pipeline + analytics services
├── Dockerfile
├── requirements.txt
└── pyproject.toml               # Ruff, mypy, pytest config
```

---

## Key Features

| Feature | Implementation |
|---------|----------------|
| **Change Data Capture** | MD5 `raw_row_hash` on every row; staging → fact skips existing hashes |
| **Audit Trail** | `load_runs` table tracks every ETL run (rows seen/inserted/skipped, duration, status) |
| **Rejection Tracking** | Every failed validation row gets `_rejection_reason` column |
| **AI Schema Detection** | Gemini REST API with retry/backoff; generates YAML config |
| **Generic Loader** | `load_any()` dynamically creates tables from DataFrame with inferred types |
| **Performance Benchmarking** | `scripts/benchmark_indexes.py` runs EXPLAIN ANALYZE before/after indexes |
| **Code Quality** | Ruff (lint), mypy (types), pytest (tests), pre-commit ready |

---

## Sample Outputs

**Quality Report** (`reports/quality_report.json`):
```json
{
  "total_records": 3724889,
  "clean_records": 3634121,
  "rejected_records": 90768,
  "success_rate": 97.59,
  "rejection_reasons": {
    "invalid_total_amount": 45231,
    "pickup_not_before_dropoff": 18902,
    "invalid_trip_distance": 12450,
    ...
  }
}
```

**Analytics Summary** (`reports/analytics/analytics_summary.json`):
```json
{
  "total_queries": 7,
  "total_elapsed_s": 2.34,
  "ok": 7,
  "failed": 0,
  "queries": [
    {"name": "01_daily_trips", "rows": 31, "elapsed_s": 0.12, "status": "ok"},
    {"name": "02_hourly_demand", "rows": 168, "elapsed_s": 0.08, "status": "ok"},
    ...
  ]
}
```

---

## Tech Stack

| Layer | Tools |
|-------|-------|
| **Language** | Python 3.11 |
| **Data** | pandas 2.2, pyarrow, numpy |
| **Config** | pydantic, pydantic-settings |
| **Database** | PostgreSQL 16, SQLAlchemy 2.0, psycopg3 |
| **AI** | Google Gemini REST API (requests) |
| **Testing** | pytest 9.1 |
| **Lint/Types** | Ruff, mypy |
| **Container** | Docker, docker-compose |
| **Dashboard** | Streamlit, Plotly (optional) |
| **Serialization** | PyYAML (AI config) |

---

## Extending

| To Add | Do This |
|--------|---------|
| New analytics query | Drop `.sql` in `sql/analytics/` → auto-picked by runner |
| New dataset | Place in `data/raw/` → AI pipeline handles it automatically |
| New validation rule | Add to `src/validation/validator.py` |
| New derived column | Add to `src/cleaning/cleaner.py::add_derived_columns()` |
| New DQ check | Add function in `src/dq/checks.py` → call in `run_all_checks()` |

---

## License

MIT — use freely for learning, portfolios, or production.