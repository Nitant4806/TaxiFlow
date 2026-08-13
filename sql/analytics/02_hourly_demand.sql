-- 02_hourly_demand.sql
-- Pickup volume by hour of day, split weekday vs weekend.
--
-- Source: taxi_trips
-- Output columns: pickup_hour, is_weekend, trips, avg_fare

SELECT
    EXTRACT(HOUR FROM pickup_datetime)::int AS pickup_hour,
    CASE WHEN EXTRACT(DOW FROM pickup_datetime) IN (0, 6)
         THEN 1 ELSE 0 END                  AS is_weekend,
    COUNT(*)                                AS trips,
    ROUND(AVG(fare_amount)::numeric, 2)     AS avg_fare
FROM taxi_trips
GROUP BY EXTRACT(HOUR FROM pickup_datetime),
    CASE WHEN EXTRACT(DOW FROM pickup_datetime) IN (0, 6) THEN 1 ELSE 0 END
ORDER BY pickup_hour, is_weekend;
