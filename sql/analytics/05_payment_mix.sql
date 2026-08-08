-- 05_payment_mix.sql
-- Distribution of payment types with trip counts and fare totals.
--
-- Source: taxi_trips JOIN payment_types
-- Output columns: payment_type_id, payment_name, trips, share_pct, total_fare

WITH payment_stats AS (
    SELECT
        t.payment_type_id,
        p.payment_name,
        COUNT(*)                              AS trips,
        SUM(t.fare_amount)                    AS total_fare
    FROM taxi_trips t
    JOIN payment_types p ON p.payment_type_id = t.payment_type_id
    GROUP BY t.payment_type_id, p.payment_name
)
SELECT
    payment_type_id,
    payment_name,
    trips,
    ROUND(100.0 * trips / SUM(trips) OVER (), 2) AS share_pct,
    ROUND(total_fare::numeric, 2)                AS total_fare
FROM payment_stats
ORDER BY trips DESC;
