-- 01_daily_trips.sql
-- Trips, avg fare, avg distance, and avg duration per day.
--
-- Source: taxi_trips
-- Output columns: pickup_date, trips, avg_fare, avg_distance, avg_duration_min

SELECT
    pickup_datetime::date                   AS pickup_date,
    COUNT(*)                                AS trips,
    ROUND(AVG(fare_amount)::numeric, 2)     AS avg_fare,
    ROUND(AVG(trip_distance)::numeric, 2)   AS avg_distance,
    ROUND(AVG(
        EXTRACT(EPOCH FROM (dropoff_datetime - pickup_datetime)) / 60
    )::numeric, 2)                          AS avg_duration_min
FROM taxi_trips
GROUP BY pickup_datetime::date
ORDER BY pickup_date;
