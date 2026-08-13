-- 07_speed_analysis.sql
-- Average trip speed (mph) by pickup hour and by pickup zone.
--
-- Source: taxi_trips JOIN locations
-- Output columns: pickup_hour, trips, avg_speed_mph
--                 (and a second result set: zone-level speed)

-- By hour
SELECT
    EXTRACT(HOUR FROM pickup_datetime)::int AS pickup_hour,
    COUNT(*)                                AS trips,
    ROUND(AVG(
        trip_distance /
        NULLIF(
            EXTRACT(EPOCH FROM (dropoff_datetime - pickup_datetime)) / 3600.0,
            0
        )
    )::numeric, 2)                          AS avg_speed_mph
FROM taxi_trips
GROUP BY EXTRACT(HOUR FROM pickup_datetime)
ORDER BY pickup_hour;
