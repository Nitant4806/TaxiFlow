-- Week 2 — Staging layer + control tables
-- Run via:  psql -U postgres -d taxiflow -f sql/ddl/01_staging.sql

-- ---------------------------------------------------------------------------
-- stg_yellow_trips : verbatim raw copy of the source parquet.
-- VARCHAR/TEXT everywhere, no NOT NULL, no FKs -> a clean auditable mirror
-- of the source before any transformation.
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS stg_yellow_trips CASCADE;

CREATE TABLE stg_yellow_trips (
    stg_trip_id          BIGSERIAL   PRIMARY KEY,
    VendorID             TEXT,
    tpep_pickup_datetime TEXT,
    tpep_dropoff_datetime TEXT,
    passenger_count      TEXT,
    trip_distance        TEXT,
    RatecodeID           TEXT,
    store_and_fwd_flag   TEXT,
    PULocationID         TEXT,
    DOLocationID         TEXT,
    payment_type         TEXT,
    fare_amount          TEXT,
    extra                TEXT,
    mta_tax              TEXT,
    tip_amount           TEXT,
    tolls_amount         TEXT,
    improvement_surcharge TEXT,
    total_amount         TEXT,
    congestion_surcharge TEXT,
    Airport_fee          TEXT,
    cbd_congestion_fee   TEXT,
    raw_row_hash         VARCHAR(32) NOT NULL,   -- MD5 over all source columns
    _loaded_at           TIMESTAMP   NOT NULL DEFAULT now()
);

CREATE INDEX idx_stg_yellow_raw_hash ON stg_yellow_trips (raw_row_hash);

-- ---------------------------------------------------------------------------
-- load_runs : one row per ingestion/ETL run for traceability.
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS load_runs CASCADE;

CREATE TABLE load_runs (
    run_id         BIGSERIAL   PRIMARY KEY,
    layer          VARCHAR(20) NOT NULL,          -- 'staging' | 'warehouse'
    source_table   VARCHAR(100),
    target_table   VARCHAR(100),
    rows_seen      BIGINT      NOT NULL DEFAULT 0,
    rows_inserted  BIGINT      NOT NULL DEFAULT 0,
    rows_skipped   BIGINT      NOT NULL DEFAULT 0,
    started_at     TIMESTAMP   NOT NULL DEFAULT now(),
    finished_at    TIMESTAMP,
    duration_s     NUMERIC(10,3),
    status         VARCHAR(20) NOT NULL DEFAULT 'running',  -- running|success|failed
    message        TEXT
);
