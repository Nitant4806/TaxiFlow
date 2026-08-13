# Data Dictionary — Source Columns

Source: `yellow_tripdata_2026-01.parquet` (NYC TLC Yellow Trip Record Data).

| Source column                | dtype        | Business meaning                                                       | Nullable | Domain                                          |
|------------------------------|--------------|------------------------------------------------------------------------|----------|-------------------------------------------------|
| `VendorID`                   | int32        | TPEP provider (1=Creative Mobile Tech, 2=VeriFone)                     | No       | {1, 2}                                          |
| `tpep_pickup_datetime`       | datetime64   | Trip pickup timestamp                                                  | No       | within month                                    |
| `tpep_dropoff_datetime`      | datetime64   | Trip dropoff timestamp                                                 | No       | ≥ pickup                                        |
| `passenger_count`            | float64      | Passenger count (driver-entered)                                       | Yes      | 1–9; null → assume 1                           |
| `trip_distance`              | float64      | Trip distance in miles (taximeter)                                     | No       | > 0, ≤ 100                                      |
| `RatecodeID`                 | float64      | Final rate code (1=Standard, 2=JFK, 3=Newark, 4=Nassau, 5=Negotiated, 6=Group) | Yes | {1-6, 99}; null → 99 (Unknown)                   |
| `store_and_fwd_flag`         | str          | Y = store & forward (no signal); N = sent in real-time                 | Yes      | {Y, N}; null → N                                |
| `PULocationID`               | int32        | Pickup TLC taxi zone id (FK → locations.location_id)                  | No       | 1-265                                            |
| `DOLocationID`               | int32        | Dropoff TLC taxi zone id                                              | No       | 1-265                                            |
| `payment_type`               | int64        | 1=Credit, 2=Cash, 3=No charge, 4=Dispute, 5=Unknown, 6=Voided          | No       | {1-6}; 0 = unknown sentinel → remap to 5         |
| `fare_amount`                | float64      | Time-and-distance fare (USD)                                          | No       | 0 ≤ x ≤ 500                                      |
| `extra`                      | float64      | Misc extras & surcharges                                               | No       |                                                 |
| `mta_tax`                    | float64      | MTA tax (USD)                                                          | No       |                                                 |
| `tip_amount`                 | float64      | Tip amount (credit-card only)                                         | No       | 0 ≤ x ≤ 200                                      |
| `tolls_amount`               | float64      | Tolls paid (USD)                                                       | No       | 0 ≤ x ≤ 100                                      |
| `improvement_surcharge`      | float64      | Improvement surcharge ($0.30 since 2015)                              | No       |                                                 |
| `total_amount`               | float64      | Total charged to passenger                                            | No       | 0 ≤ x ≤ 600                                      |
| `congestion_surcharge`       | float64      | Congestion surcharge (USD)                                            | Yes      | null → 0.0                                        |
| `Airport_fee`                | float64      | JFK/LGA airport access fee (USD)                                      | Yes      | null → 0.0                                        |
| `cbd_congestion_fee`         | float64      | CBD (Manhattan) congestion fee                                         | No       |                                                 |

Columns dropped at the warehouse boundary because they are flagged/audit
fields not needed for analytics: `store_and_fwd_flag` (kept in staging for
provenance but not promoted to `fact_taxi_trips`).

## Notes on missing data
~1.08M rows (29%) have `payment_type == 0`, `RatecodeID` null and
`store_and_fwd_flag` null — the same records, likely vendor-2 meter batches
without metadata. Retained (don't drop 29%); missing values are imputed:
`payment_type → 5` (Unknown), `RatecodeID → 99`, `store_and_fwd_flag → 'N'`.

## Derived columns (added at cleaning/transform time)
| Column              | Type    | Definition                                              |
|---------------------|---------|----------------------------------------------------------|
| `trip_duration_min` | float   | (dropoff - pickup) in minutes                            |
| `pickup_hour`       | int     | hour-of-day 0-23                                          |
| `pickup_day`        | int     | day-of-week 0=Mon..6=Sun                                   |
| `pickup_date`        | date    | DATE(pickup_datetime)                                     |
| `is_weekend`        | int     | 1 if Sat/Sun else 0                                       |
| `speed_mph`         | float   | trip_distance / duration_hours; 0 if duration = 0         |
| `tip_pct`           | float   | tip_amount / fare_amount * 100 when fare_amount > 0      |
| `raw_row_hash`      | varchar(32) | MD5 over the row's source columns (staging only)          |
