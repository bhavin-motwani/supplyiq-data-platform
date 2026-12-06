# Deployment

## Streamlit Community Cloud

Deploy the synthetic edition from a reviewed `main` commit. Community Cloud installs the root `requirements.txt`, uses `.streamlit/config.toml`, and launches `app.py`. The entry point defaults to `public` when `SUPPLYIQ_PROFILE` is unset. The repository requires no service credentials, extra Linux packages, or prebuilt database artifacts for this path. Leave the app's Secrets field empty. [Community Cloud deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Dependency setup](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

1. Review and push the deployment changes to `bhavin-motwani/supplyiq-data-platform` on `main`.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with the GitHub account that can deploy the repository.
3. Select **Create app**, then **Yup, I have an app**.
4. Enter **Repository** `bhavin-motwani/supplyiq-data-platform`, **Branch** `main`, and **Main file path** `app.py`. Choose an available subdomain if desired.
5. Open **Advanced settings**, select **Python 3.12**, and leave **Secrets** empty. Save the settings and select **Deploy**.
6. After the build, open the URL assigned by Streamlit. Confirm the synthetic source label, 5,000 orders on the unfiltered Overview, and the checks below. Use that verified URL when adding a portfolio link.

### Public startup and verification

The host generates the deterministic fixture in a private, process-local temporary directory on first access and serves it over a read-only SQLite connection. Restarts can rebuild it from code. A locally prepared `data/demo.db` remains supported for explicit local preview. Public mode ignores historical connection settings and external AI credentials. It provides aggregate-only exports and has no write or import controls.

- Check all eight pages across the Business Intelligence, Advanced Analytics, and Platform workspaces.
- Apply a customer-state filter and a date range, try an empty selection, and download the filtered aggregate CSV. Verify columns and totals.
- Generate an **Automated analytical insights** brief. Confirm Predictive Analytics identifies the classifier as experimental and reports baseline comparisons when evaluated.
- Restart the hosted app and confirm a successful synthetic cold start. Keep the assigned URL out of the README until this verification is complete.

To reproduce a public launch locally from a checkout with no datasets, install `requirements.txt` in Python 3.12 and run `python -m streamlit run app.py` with `SUPPLYIQ_PROFILE` unset. The optional Docker profile runs the same entry point.

## Public data decision

The public release serves synthetic data. Olist's CC BY-NC-SA 4.0 terms require appropriate attribution and constrain commercial use and redistribution of adapted material. Aggregation alone does not settle those obligations or eliminate disclosure risks. A future historical aggregate edition requires a review of the intended use and distribution terms, approved tables with small-group suppression, and reconciliation against the warehouse. Keep the nine original files and PostgreSQL warehouse local. [Data sources and licensing](data-sources.md)

## Preflight evidence

A clean clone plus the deployment patch launched with no checkout data directory, local database URL, or secrets file. All eight public pages passed the smoke test, and attempted writes failed on the read-only connection. All 23 automated tests passed with PostgreSQL enabled. In one local clean-checkout Chrome run, the server health endpoint responded in 0.72 s and the first Overview completed 3.49 s from process launch. Server RSS was 222.6 MiB at the Overview and 226.5 MiB after export and automated insights. The generated SQLite snapshot was 1,265,664 bytes. The Python 3.12 Linux wheel resolution was checked locally. Docker and Community Cloud builds remain unverified.

The dependency review moved pytest to development requirements and raised its minimum to 9.0.3 for CVE-2025-71176. The follow-up audit of the resolved Python dependencies found no known advisories. This is a point-in-time check. The source and reachable Git history were scanned for common credential patterns and private dataset artifacts. The two intentional localhost CI connection strings are for the disposable test service.

## Local PostgreSQL backup and restore

The original PostgreSQL snapshot retained 99,441 orders and 112,650 items with all seven original checks passing after warehouse publication. A full Olist reload in a separate restored database passed all 13 expanded checks.

Run with a PostgreSQL 16 client and local socket authentication where configured. Before reloading historical data, write a private-format dump into an ignored directory and restore to a new scratch database.

```bash
umask 077
mkdir -p data/backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
pg_dump -Fc -d supplyiq -f "data/backups/supplyiq-${stamp}.dump"
createdb "supplyiq_restore_${stamp}"
pg_restore --exit-on-error -d "supplyiq_restore_${stamp}" "data/backups/supplyiq-${stamp}.dump"
psql -X -d "supplyiq_restore_${stamp}" -v ON_ERROR_STOP=1 -c \
  'SELECT (SELECT count(*) FROM orders) AS orders, (SELECT count(*) FROM order_items) AS items;'
```
