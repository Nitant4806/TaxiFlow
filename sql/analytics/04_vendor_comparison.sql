-- 04_vendor_comparison.sql
-- Market share, avg fare, avg distance, and tip behavior per vendor.
--
-- Source: taxi_trips JOIN vendors
-- Output columns: vendor_id, vendor_name, trips, market_share_pct, avg_fare,
--                 avg_distance, avg_tip_pct

WITH vendor_stats AS (
    SELECT
        t.vendor_id,
        v.vendor_name,
        COUNT(*)                                       AS trips,
        ROUND(AVG(t.fare_amount)::numeric, 2)           AS avg_fare,
        ROUND(AVG(t.trip_distance)::numeric, 2)         AS avg_distance,
        ROUND(AVG(
            CASE WHEN t.fare_amount > 0
                 THEN t.tip_amount / t.fare_amount * 100
                 ELSE 0 END
        )::numeric, 2)                                  AS avg_tip_pct
    FROM taxi_trips t
    JOIN vendors v ON v.vendor_id = t.vendor_id
    GROUP BY t.vendor_id, v.vendor_name
)
SELECT
    vendor_id,
    vendor_name,
    trips,
    ROUND(
        100.0 * trips / SUM(trips) OVER (), 2
    )                  AS market_share_pct,
    avg_fare,
    avg_distance,
    avg_tip_pct
FROM vendor_stats
ORDER BY trips DESC;
