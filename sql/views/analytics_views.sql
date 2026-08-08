-- Week 7 — Analytical views for stakeholder reporting.
-- Recreate with:  psql -U postgres -d taxiflow -f sql/views/analytics_views.sql

-- v_daily_trips : trips & avg fare/distance per day
CREATE OR REPLACE VIEW v_daily_trips AS
SELECT
    pickup_datetime::date                       AS pickup_date,
    COUNT(*)                                    AS trips,
    ROUND(AVG(fare_amount)::numeric, 2)          AS avg_fare,
    ROUND(AVG(trip_distance)::numeric, 2)        AS avg_distance,
    ROUND(AVG(
        EXTRACT(EPOCH FROM (dropoff_datetime - pickup_datetime)) / 60
    )::numeric, 2)                              AS avg_duration_min
FROM taxi_trips
GROUP BY pickup_datetime::date;

-- v_hourly_demand : pickups per hour (weekday vs weekend)
CREATE OR REPLACE VIEW v_hourly_demand AS
SELECT
    EXTRACT(HOUR FROM pickup_datetime)::int     AS pickup_hour,
    CASE WHEN EXTRACT(DOW FROM pickup_datetime) IN (0, 6)
         THEN 1 ELSE 0 END                       AS is_weekend,
    COUNT(*)                                     AS trips,
    ROUND(AVG(fare_amount)::numeric, 2)          AS avg_fare
FROM taxi_trips
GROUP BY pickup_hour, is_weekend;

-- v_zone_performance : top pickup zones with avg fare/distance
CREATE OR REPLACE VIEW v_zone_performance AS
SELECT
    l.borough,
    l.zone,
    COUNT(*)                                     AS trips,
    ROUND(AVG(t.fare_amount)::numeric, 2)        AS avg_fare,
    ROUND(AVG(t.trip_distance)::numeric, 2)      AS avg_distance
FROM taxi_trips t
JOIN locations l ON l.location_id = t.pickup_location_id
GROUP BY l.borough, l.zone;

-- v_vendor_market_share : market share + avg fare per vendor
CREATE OR REPLACE VIEW v_vendor_market_share AS
SELECT
    v.vendor_name,
    COUNT(*)                                     AS trips,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS market_share_pct,
    ROUND(AVG(t.fare_amount)::numeric, 2)        AS avg_fare
FROM taxi_trips t
JOIN vendors v ON v.vendor_id = t.vendor_id
GROUP BY v.vendor_name;
