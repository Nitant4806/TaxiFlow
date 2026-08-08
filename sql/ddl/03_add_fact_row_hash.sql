-- Week 4 — Migration: add raw_row_hash to the fact table for SCD change
-- detection (rows whose hash already exists are skipped on re-runs).
--
-- Run via:  psql -U postgres -d taxiflow -f sql/ddl/03_add_fact_row_hash.sql

ALTER TABLE taxi_trips ADD COLUMN IF NOT EXISTS raw_row_hash VARCHAR(32);
CREATE INDEX IF NOT EXISTS idx_trips_raw_row_hash ON taxi_trips (raw_row_hash);
