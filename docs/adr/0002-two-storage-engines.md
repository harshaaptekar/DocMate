# ADR 0002 — Postgres for app data, DuckDB over Parquet for analytics

**Status:** Accepted (Dec 2026)

## Context
DocMate stores two very different kinds of data:
1. App data (users, files, chunks, quizzes): many small reads/writes, needs transactions.
2. User spreadsheets (up to 1 GB): few large scans like "sum sales by region".

## Decision
- **Postgres** (+ pgvector, tsvector) for app data, text chunks and search.
- Spreadsheets and extracted tables are converted to **Parquet** in S3 and queried with **DuckDB** running inside the api/worker process.

## Why
- Parquet is columnar: a query reading 2 of 40 columns reads ~5% of the file.
- DuckDB runs in-process (no server to pay for) and scans Parquet in parallel.
- Loading every user sheet into Postgres would bloat the database and make large aggregations slow.

## Consequences
- Generated SQL runs in DuckDB only, opened read-only, after a sqlglot safety check.
- Hot Parquet files are cached on local disk (`/tmp` on Lambda).
- Two query engines to understand — documented as a deliberate trade-off.
