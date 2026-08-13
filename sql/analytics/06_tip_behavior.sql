-- 06_tip_behavior.sql
-- Average tip % by pickup hour and distance bucket.
--
-- Source: taxi_trips
-- Output columns: pickup_hour, distance_bucket, trips, avg_tip_pct, avg_tip_amount

SELECT
    EXTRACT(HOUR FROM pickup_datetime)::int   AS pickup_hour,
    CASE
        WHEN trip_distance = 0            THEN '0_zero'
        WHEN trip_distance <= 2            THEN '1_short (<=2mi)'
        WHEN trip_distance <= 6            THEN '2_medium (2-6mi)'
        WHEN trip_distance <= 15           THEN '3_long (6-15mi)'
        ELSE                                    '4_xlong (>15mi)'
    END                                       AS distance_bucket,
    COUNT(*)                                  AS trips,
    ROUND(AVG(tip_amount)::numeric, 2)         AS avg_tip_amount,
    ROUND(AVG(
        CASE WHEN fare_amount > 0
             THEN tip_amount / fare_amount * 100
             ELSE 0 END
    )::numeric, 2)                            AS avg_tip_pct
FROM taxi_trips
GROUP BY EXTRACT(HOUR FROM pickup_datetime),
    CASE
        WHEN trip_distance = 0            THEN '0_zero'
        WHEN trip_distance <= 2            THEN '1_short (<=2mi)'
        WHEN trip_distance <= 6            THEN '2_medium (2-6mi)'
        WHEN trip_distance <= 15           THEN '3_long (6-15mi)'
        ELSE                                    '4_xlong (>15mi)'
    END
ORDER BY pickup_hour, distance_bucket;
