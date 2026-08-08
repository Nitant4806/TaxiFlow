-- Week 6 — Performance tuning reference SQL.
-- Run EXPLAIN ANALYZE manually to inspect query plans.

-- 1. Daily trips aggregation (uses idx_trips_pickup_date / pickup_datetime)
EXPLAIN ANALYZE
SELECT pickup_datetime::date AS d, COUNT(*), AVG(fare_amount)
FROM taxi_trips
GROUP BY pickup_datetime::date
ORDER BY 1;

-- 2. Filter by pickup zone (uses idx_trips_pickup_location)
EXPLAIN ANALYZE
SELECT pickup_location_id, COUNT(*) AS trips
FROM taxi_trips
WHERE pickup_location_id = 132   -- JFK
GROUP BY pickup_location_id;

-- 3. Payment mix (uses idx_trips_payment_type)
EXPLAIN ANALYZE
SELECT payment_type_id, COUNT(*)
FROM taxi_trips
GROUP BY payment_type_id;

-- 4. Join fact to dim_location (idx_trips_pickup_location feeds the join)
EXPLAIN ANALYZE
SELECT l.borough, COUNT(*) AS trips
FROM taxi_trips t
JOIN locations l ON l.location_id = t.pickup_location_id
GROUP BY l.borough
ORDER BY trips DESC;

-- Inspect current indexes
SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'taxi_trips';
