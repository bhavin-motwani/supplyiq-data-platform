# Deployment

[Open the SupplyIQ live demo](https://supplyiq-data-platform.streamlit.app/).

The hosted demo runs on Streamlit Community Cloud and uses a deterministic synthetic dataset of 5,000 orders. The local historical PostgreSQL warehouse uses real-world Olist e-commerce data. The hosted app does not connect to that warehouse.

## Hosting configuration

| Setting | Value |
|---|---|
| Repository and branch | `bhavin-motwani/supplyiq-data-platform`, `main` |
| Entrypoint and runtime | `app.py`, Python 3.12 |
| Dependencies and theme | `requirements.txt`, `.streamlit/config.toml` |
| Profile and credentials | `public` by default. No application secrets or external services required. |

On a fresh checkout, the public profile builds its fixture in temporary storage and serves it from read-only SQLite. The demo can rebuild on restart. Public exports contain aggregates. Raw Olist files, databases, backups, and credentials are excluded from deployment. The [data and licensing notes](data-sources.md) cover Olist’s attribution, noncommercial, and share-alike terms.

## Verification

A clean local checkout started without a database URL, secrets, or a data directory. All eight public pages passed smoke tests, writes to the public database were rejected, and the 23-test suite passed with PostgreSQL coverage. [Local performance measurements](warehouse-benchmarks.md#local-dashboard-performance) describe the test environment. Hosted performance and Docker runtime behavior were outside those checks.

See the [README](../README.md#quick-start-with-synthetic-data) for local setup and the [warehouse schema](warehouse-schema.md#local-postgresql-backup-and-restore) for database recovery.
