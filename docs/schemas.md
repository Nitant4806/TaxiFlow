# TaxiFlow — Schema Design & Data Dictionary

## Source
NYC Taxi & Limousine Commission — Yellow Tripdata (Jan 2026).
`data/raw/yellow_tripdata_2026-01.parquet` (3,724,889 raw rows).
Reference data: `data/raw/taxi_zone_lookup.csv` (265 zones).

## Layers
TaxiFlow follows a three-layer warehouse pattern:

```
RAW (parquet/csv)
    │   src/ingestion/staging_loader.py
    ▼
STAGING  (stg_yellow_trips)  — verbatim copy, VARCHAR-heavy, no constraints
    │   src/etl/transform.py  + sql/etl/
    ▼
WAREHOUSE (fact_taxi_trips + dim_*) — typed, validated, referentially integral
    │   src/dq/checks.py
    ▼
ANALYTICS  (sql/views, sql/analytics, dashboard/)
```

## Star schema (warehouse layer)

```
              dim_vendor ──┐
                           │
dim_payment_type ──────────┤
                           │
       dim_ratecode ───────┤
                           ▼
        dim_location ─── fact_taxi_trips ─── dim_location (dropoff)
              │                  │
              └──────────────────┘  (pickup and dropoff both FK to dim_location)
```

`fact_taxi_trips` is the single fact grain = one completed taxi trip.

## Tables

### dim_vendor
| Column       | Type     | Notes                          |
|--------------|----------|--------------------------------|
| vendor_id    | SMALLINT | PK (natural key; 1, 2)         |
| vendor_name  | VARCHAR  |                                |

### dim_payment_type
| Column            | Type     | Notes                  |
|-------------------|----------|------------------------|
| payment_type_id   | SMALLINT | PK (1-6)               |
| payment_name      | VARCHAR  |                        |

### dim_ratecode
| Column          | Type     | Notes                       |
|-----------------|----------|------------------------------|
| rate_code_id    | SMALLINT | PK (1-6, 99 = unknown)        |
| rate_name       | VARCHAR  |                              |

### dim_location
| Column        | Type   | Notes                          |
|---------------|--------|--------------------------------|
| location_id   | INT    | PK (NYC zone id, 1-265)        |
| borough       | VARCHAR|                                |
| zone          | VARCHAR|                                |
| service_zone  | VARCHAR|                                |

### stg_yellow_trips  (staging — raw load target)
All columns land as VARCHAR/TEXT to preserve the source verbatim; no NOT NULL,
no FKs. A `raw_row_hash` (MD5 over all source columns) supports change
detection. `_loaded_at` is the ingest timestamp.

### fact_taxi_trips  (warehouse)
Surrogate key `trip_id SERIAL`. All FKs to dims. Numeric columns typed as
NUMERIC. Derived columns (`trip_duration_min`, `pickup_hour`, `pickup_day`,
`pickup_date`, `is_weekend`, `speed_mph`, `tip_pct`) added at transform time.

### load_runs  (control table)
Every run of ingestion or warehousing inserts one row with `run_id`, row counts,
start/end timestamps, and status — for traceability.

### data_quality_audit  (control table)
Each DQ check logs: `check_id`, `run_id`, `check_name`, `layer`
(staging|warehouse), `table`, `rule`, `expected`, `actual`, `passed`, `message`.

## Surrogate key policy
Fact table uses a SERIAL surrogate (`trip_id`); source row hash is recorded for
dedup/SCD. Dimensions retain their natural business key as the PK (they are
small, stable reference sets), which lets BI tools drill through directly.

## Referential integrity
`fact_taxi_trips` foreign keys are declared on the table; the DQ layer
(Week 5) ALSO runs an explicit RI check and logs results to
`data_quality_audit` so orphaned facts are caught and reported even when
FK constraints are temporarily relaxed for bulk loads.

## Indexes (see docs/performance.md and sql/perf/)
Seven indexes on `fact_taxi_trips` to support the analytics workload
(pickup_datetime, locations, vendor, payment_type, rate_code, pickup_date).
Benchmarked Week 6.
