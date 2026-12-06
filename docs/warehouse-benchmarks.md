# PostgreSQL warehouse optimization benchmark

Measured on local Homebrew PostgreSQL 16.16 using an isolated benchmark database with all nine Olist sources. The tested facts contain 99,441 orders, 112,650 items, and 103,886 payments. Primary keys, uniqueness constraints, and their indexes remain in both runs. The benchmark temporarily removes only the four secondary indexes, then recreates those indexes. The transaction is rolled back after measurement. Warehouse ingestion analyzes the tables after loading.

Each case uses `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`, two warm-up executions per configuration, and the median of seven subsequent execution times. Buffer figures are hit-plus-read blocks from the last measured plan. They count accesses and can include repeated access to a page. Setup, index build time, server-to-client result transfer, and concurrent sessions are outside the timings.

| Representative query | Before (ms) | After (ms) | Shared blocks before → after | Observed access path |
|---|---:|---:|---:|---|
| Canceled orders in June–August 2018 | 5.567 | 0.041 | 1,526 → 147 | Sequential scan → index-only scan on status and purchase date |
| Debit card payment total, installments and distinct orders | 8.580 | 4.150 | 1,181 → 875 | Sequential scan → bitmap index and heap scans |
| Customer count for ZIP-state key `RJ:22790` | 5.110 | 0.040 | 1,450 → 137 | Sequential scan → bitmap index and heap scans |
| One checkout customer's chronological order history | 5.330 | 0.014 | 1,530 → 8 | Orders sequential scan and sort → ordered index-only lookup |

The status/date index serves selective order cohorts and counts. The payment type/order index narrows the payment rows before aggregation. The geography key index supports a selective ZIP-state lookup. The customer/date index supports ordered order history without scanning the fact. Broad scans can still be appropriate for full-history reports. The benchmark measures eligible access paths for representative selective queries and does not predict end-to-end dashboard latency. Indexes add write and storage cost. No partitioning was added for this workload.

## RFM query shape

An early RFM plan was observed still running after approximately 90 seconds and was canceled. An intermediate plan estimated one row after joining the order fact on four correlated fields and put the percentile aggregation on the inner side of a nested loop. The final implementation joins facts at the order key, computes per-customer input from only the necessary facts, and materializes the percentile cutoffs once. A separate final `EXPLAIN (ANALYZE, BUFFERS)` completed in **689.110 ms** on the full isolated dataset. The canceled run supplies no completed baseline timing.

## Reproduce

```bash
SUPPLYIQ_PROFILE=local DATABASE_URL=postgresql+psycopg:///supplyiq_warehouse_dev \
  python -m supplyiq.warehouse_benchmark
```

The benchmark command accepts only database names starting with `supplyiq_warehouse_` to keep index experiments off the primary historical database.

## Local dashboard performance

In a local clean-checkout Chrome run, the server health endpoint responded in 0.72 s and the first Overview completed 3.49 s after process launch. Server RSS was 222.6 MiB at the Overview and 226.5 MiB after export and automated insights. The temporary SQLite snapshot was 1,265,664 bytes. Python 3.12 Linux wheel resolution was checked locally. These figures describe the local run.
