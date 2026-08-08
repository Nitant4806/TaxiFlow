-- Week 4 — ETL transformation logic (reference).
-- The Python transform (src/etl/transform.py) orchestrates this, but the
-- core business-rule SQL is documented here for review.
--
-- 1. Resolve foreign keys (vendor / payment / ratecode / locations must exist).
-- 2. Apply business rules (derived columns, unknown-ratecode handling).
-- 3. Hashing for change detection: only rows whose raw_row_hash is new are
--    promoted to the warehouse fact table.

-- ---------------------------------------------------------------------------
-- Promote only NEW rows (change detection via hash)
-- ---------------------------------------------------------------------------
WITH new_rows AS (
    SELECT s.*
    FROM stg_yellow_trips s
    LEFT JOIN taxi_trips f ON f.raw_row_hash = s.raw_row_hash
    WHERE f.trip_id IS NULL
)
-- INSERT INTO taxi_trips (...) SELECT ... FROM new_rows;   -- executed by Python
SELECT COUNT(*) AS rows_to_promote FROM new_rows;

-- ---------------------------------------------------------------------------
-- Business rule: rate code 99 = Unknown when source RatecodeID is missing
-- (applied in Python cleaning layer; shown here for reference).
-- ---------------------------------------------------------------------------
SELECT
    CASE
        WHEN NULLIF(RatecodeID, '') IS NULL THEN 99
        ELSE NULLIF(RatecodeID, '')::SMALLINT
    END AS rate_code_id,
    COUNT(*)
FROM stg_yellow_trips
GROUP BY 1
ORDER BY 2 DESC;
