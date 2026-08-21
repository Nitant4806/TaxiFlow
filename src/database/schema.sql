-- =============================================================
-- TaxiFlow Schema
-- PostgreSQL DDL matching src/database/models.py
-- Run via: psql -U postgres -d taxiflow -f src/database/schema.sql
-- =============================================================

-- Drop existing tables (idempotent re-run)
DROP TABLE IF EXISTS taxi_trips CASCADE;
DROP TABLE IF EXISTS locations CASCADE;
DROP TABLE IF EXISTS rate_codes CASCADE;
DROP TABLE IF EXISTS payment_types CASCADE;
DROP TABLE IF EXISTS vendors CASCADE;

-- -------------------------------------------------------------
-- Vendors (1 = Creative Mobile Technologies, 2 = VeriFone Inc.)
-- -------------------------------------------------------------
CREATE TABLE vendors (
    vendor_id   SMALLINT      PRIMARY KEY,
    vendor_name VARCHAR(100)  NOT NULL UNIQUE
);

-- -------------------------------------------------------------
-- Payment types (1=Credit, 2=Cash, 3=No charge, 4=Dispute,
--                 5=Unknown, 6=Voided)
-- -------------------------------------------------------------
CREATE TABLE payment_types (
    payment_type_id SMALLINT     PRIMARY KEY,
    payment_name    VARCHAR(50)  NOT NULL UNIQUE
);

-- -------------------------------------------------------------
-- Rate codes (1=Standard, 2=JFK, 3=Newark, 4=Nassau/Westchester,
--             5=Negotiated, 6=Group, 99=Other/Unknown)
-- -------------------------------------------------------------
CREATE TABLE rate_codes (
    rate_code_id SMALLINT     PRIMARY KEY,
    rate_name    VARCHAR(100) NOT NULL UNIQUE
);

-- -------------------------------------------------------------
-- Locations (NYC taxi zones, 265 zones)
-- -------------------------------------------------------------
CREATE TABLE locations (
    location_id  INT          PRIMARY KEY,
    borough      VARCHAR(50)  NOT NULL,
    zone         VARCHAR(100) NOT NULL,
    service_zone VARCHAR(100) NOT NULL
);

-- -------------------------------------------------------------
-- Taxi trips (fact table, ~3.6M rows per month)
-- -------------------------------------------------------------
CREATE TABLE taxi_trips (
    trip_id                SERIAL        PRIMARY KEY,
    vendor_id              SMALLINT      NOT NULL REFERENCES vendors(vendor_id),
    pickup_datetime        TIMESTAMP     NOT NULL,
    dropoff_datetime       TIMESTAMP     NOT NULL,
    passenger_count        SMALLINT,
    trip_distance          NUMERIC(8,2)  NOT NULL,
    rate_code_id           SMALLINT      REFERENCES rate_codes(rate_code_id),
    pickup_location_id     INT           NOT NULL REFERENCES locations(location_id),
    dropoff_location_id    INT           NOT NULL REFERENCES locations(location_id),
    payment_type_id        SMALLINT      NOT NULL REFERENCES payment_types(payment_type_id),
    fare_amount            NUMERIC(10,2) NOT NULL,
    extra                  NUMERIC(10,2) NOT NULL,
    mta_tax                NUMERIC(10,2) NOT NULL,
    tip_amount             NUMERIC(10,2) NOT NULL,
    tolls_amount           NUMERIC(10,2) NOT NULL,
    improvement_surcharge  NUMERIC(10,2) NOT NULL,
    total_amount           NUMERIC(10,2) NOT NULL,
    congestion_surcharge   NUMERIC(10,2),
    airport_fee            NUMERIC(10,2),
    cbd_congestion_fee     NUMERIC(10,2) NOT NULL,
    raw_row_hash           VARCHAR(32),
    trip_duration_min      NUMERIC(10,2),
    pickup_hour            SMALLINT,
    pickup_day             SMALLINT,
    pickup_date            DATE,
    is_weekend             SMALLINT,
    speed_mph              NUMERIC(8,2),
    tip_pct                NUMERIC(6,2)
);

-- -------------------------------------------------------------
-- Indexes for analytics query performance
-- -------------------------------------------------------------
CREATE INDEX idx_trips_pickup_datetime ON taxi_trips (pickup_datetime);
CREATE INDEX idx_trips_pickup_location ON taxi_trips (pickup_location_id);
CREATE INDEX idx_trips_dropoff_location ON taxi_trips (dropoff_location_id);
CREATE INDEX idx_trips_vendor ON taxi_trips (vendor_id);
CREATE INDEX idx_trips_payment_type ON taxi_trips (payment_type_id);
CREATE INDEX idx_trips_rate_code ON taxi_trips (rate_code_id);
CREATE INDEX idx_trips_pickup_date ON taxi_trips (pickup_date);
CREATE INDEX idx_trips_raw_row_hash ON taxi_trips (raw_row_hash);
