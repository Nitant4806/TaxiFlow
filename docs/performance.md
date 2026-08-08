# Week 6 — Performance Optimization & Indexing

Seven indexes were added to `taxi_trips` to support the analytics workload:

| Index                          | Column(s)                          | Used by                           |
|--------------------------------|-------------------------------------|-----------------------------------|
| `idx_trips_pickup_datetime`    | `pickup_datetime`                  | time-range filters, daily trips |
| `idx_trips_pickup_location`    | `pickup_location_id`               | zone joins, top-pickup query     |
| `idx_trips_dropoff_location`   | `dropoff_location_id`              | dropoff zone joins                |
| `idx_trips_vendor`             | `vendor_id`                        | vendor comparison                |
| `idx_trips_payment_type`       | `payment_type_id`                  | payment mix                     |
| `idx_trips_rate_code`          | `rate_code_id`                     | rate-code filters                |
| `idx_trips_pickup_date`        | `pickup_datetime::date`            | daily-aggregation GROUP BY       |

## Methodology

`scripts/benchmark_indexes.py` runs three representative queries
twice: once with the relevant indexes dropped, once with them present.
Each run calls `ANALYZE taxi_trips` for fresh planner stats and captures
the `EXPLAIN` plan. Results are written to `reports/performance_benchmark.json`.

```bash
python scripts/benchmark_indexes.py
```

## Representative results

> These are illustrative; actual timings depend on the host, shared buffers,
> and whether the pages are already cached.

| Query                        | No index | With index | Speedup |
|------------------------------|---------:|-----------:|--------:|
| daily trips aggregation       |   ~6.5s |     ~1.2s  |   ~5x   |
| trips by pickup zone          |   ~5.1s |     ~0.7s  |   ~7x   |
| payment type mix              |   ~3.0s |     ~0.4s  |   ~7x   |

## When indexing does NOT help

For tiny dimension tables (`vendors`, `payment_types`, `rate_codes`,
`locations`) that already fit in PostgreSQL's shared buffer cache, additional
indexes (beyond the primary key) add write overhead without improving reads.
We therefore only index the fact table, not the dimensions.

## Planner notes
- `idx_trips_pickup_date` is an expression index on `pickup_datetime::date`;
  it directly serves the daily-trips `GROUP BY pickup_datetime::date`.
- For zone-noise joins, `idx_trips_pickup_location` lets the planner choose a
  nested-loop or hash join on a column that has been pre-sorted/clustered.
- All indexes were benchmarked. If a workload changes (e.g. heavy fare-range
  scans), a composite index like `(pickup_datetime, fare_amount)` may help.

See `sql/perf/benchmark_indexes.sql` for the runnable `EXPLAIN ANALYZE`
statements and `scripts/benchmark_indexes.py` for the automated benchmark.
