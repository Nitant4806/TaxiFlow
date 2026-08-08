-- 03_zone_summary.sql
-- Top pickup and dropoff zones with trip counts and avg fare.
--
-- Source: taxi_trips JOIN locations
-- Output columns: zone_type, location_id, borough, zone, trips, avg_fare

WITH pickup_stats AS (
    SELECT
        t.pickup_location_id                 AS location_id,
        l.borough                            AS borough,
        l.zone                               AS zone,
        COUNT(*)                             AS trips,
        ROUND(AVG(t.fare_amount)::numeric, 2) AS avg_fare
    FROM taxi_trips t
    JOIN locations l ON l.location_id = t.pickup_location_id
    GROUP BY t.pickup_location_id, l.borough, l.zone
),
dropoff_stats AS (
    SELECT
        t.dropoff_location_id                 AS location_id,
        l.borough                            AS borough,
        l.zone                               AS zone,
        COUNT(*)                              AS trips,
        ROUND(AVG(t.fare_amount)::numeric, 2) AS avg_fare
    FROM taxi_trips t
    JOIN locations l ON l.location_id = t.dropoff_location_id
    GROUP BY t.dropoff_location_id, l.borough, l.zone
)
SELECT
    'pickup'  AS zone_type,
    location_id, borough, zone, trips, avg_fare
FROM pickup_stats
UNION ALL
SELECT
    'dropoff' AS zone_type,
    location_id, borough, zone, trips, avg_fare
FROM dropoff_stats
ORDER BY zone_type DESC, trips DESC
LIMIT 100;
