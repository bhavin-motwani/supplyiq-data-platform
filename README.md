# SupplyIQ

SupplyIQ is a supply chain and logistics analytics platform built with PostgreSQL, Python, Streamlit, and Plotly. It combines an order-grain KPI layer, a dimensional warehouse, 27 business SQL analyses, and an interactive dashboard.

![SupplyIQ Executive Overview showing verified aggregate historical metrics](docs/screenshots/historical-executive-overview.png)

[Logistics screenshot](docs/screenshots/historical-logistics.png) · [Dashboard guide](docs/dashboard.md) · [Architecture](docs/architecture.md) · [Schema and ER diagram](docs/warehouse-schema.md) · [Data sources and licensing](docs/data-sources.md)

## Why I built SupplyIQ

I wanted to explore a practical analytics problem: how to connect sales, delivery, and payment data without counting the same order more than once. SupplyIQ gives me a way to show how those decisions carry through from warehouse design to the metrics an analyst sees on a dashboard.

## What I focused on

- I used the Olist data to demonstrate dimensional modeling, transactional ingestion, and reconciliation across orders, items, and payments.
- I defined shared KPIs in SQL and brought them into Streamlit so users can explore service, freight, and payment patterns against the same definitions.
- I evaluated query performance with PostgreSQL execution plans and documented the delivery model's results against a simple baseline.

## Features

- **Business intelligence** covers executive KPIs, shipment lanes and service performance, seller and product rankings, customer retention and RFM segmentation, and payment reconciliation.
- **Advanced analytics** includes delivery and satisfaction statistics, an experimental delay classifier, a seasonal-naive order forecast, and an inventory simulator with optional economic order quantity.
- **Platform operations** include validation and ingestion history, benchmark results, automated aggregate insights with optional external AI, and a FastAPI interface for readiness, KPIs, seller metrics, and inventory simulation.
- **Data engineering** ingests all nine Olist files into PostgreSQL staging, builds five fact tables and seven dimensions, reconciles source and target counts and amounts, and publishes the warehouse in a transaction. The public demo uses a separate read-only synthetic database.

## Architecture and profiles

~~~mermaid
flowchart LR
    CSV["Nine local Olist CSVs"] --> STG["PostgreSQL typed staging"]
    STG --> VALID["Validation and reconciliation"]
    VALID --> WH["Five facts + seven dimensions"]
    WH --> SQL["27 SQL analyses and reporting views"]
    SQL --> LOCAL["Local Streamlit historical dashboard"]
    CSV --> KPI["Validated order-grain snapshot and shared KPI rules"]
    KPI --> LOCAL
    KPI --> API["Optional local FastAPI"]
    FIX["Committed synthetic generator"] --> TEMP["Temporary read-only SQLite snapshot"]
    TEMP --> PUBLIC["Public Streamlit dashboard"]
~~~

PostgreSQL is the historical warehouse. Python, pandas, SQLAlchemy and psycopg handle ingestion and query access. Streamlit and Plotly power reporting. scikit-learn and SciPy provide the existing experimental and statistical baselines. Pytest and GitHub Actions cover reliability and dashboard behavior.

| Profile | Data and scope |
|---|---|
| Local historical | Explicit `SUPPLYIQ_PROFILE=local` uses the configured PostgreSQL snapshot. Ten pages include detailed logistics, customers and payments. |
| Public synthetic | Default for `app.py`. Eight pages use a deterministic 5,000-order demo with aggregate-only exports and automated insights. The app starts without database or AI credentials. |

## Measured results

| Verification | Result |
|---|---|
| Historical PostgreSQL snapshot | 99,441 orders, 112,650 order items, 1,000,163 staged geolocation rows |
| Validation | Seven snapshot checks and 49 passing warehouse validation and informational entries |
| Test suites | 23 automated tests passed with SQLite and PostgreSQL 16. All eight public pages passed a clean-checkout smoke test. All ten historical pages also passed smoke testing. |
| Business SQL validation | All 27 analyses ran successfully against the full historical dataset in an isolated PostgreSQL database. |
| Selected warehouse query timings | Canceled-order lookup 5.567 → 0.041 ms, debit-card summary 8.580 → 4.150 ms, ZIP-state customer lookup 5.110 → 0.040 ms, customer order history 5.330 → 0.014 ms |
| Local Chrome render | Executive Overview 3.78 s, first Logistics navigation 2.08 s |

Query timings are warm-cache medians from seven measured local runs per configuration using `EXPLAIN ANALYZE`. See the [benchmark methodology and plans](docs/warehouse-benchmarks.md).

**Delivery prediction is experimental and does not outperform its baseline.** On the chronological historical holdout of 19,294 orders, the classifier's average precision was **0.03455**, below the constant-score prevalence baseline of **0.03493**. This result supports demonstration and evaluation only. The demand forecast is a separate seasonal-naive baseline. [Dashboard methodology](docs/dashboard.md)

## Quick start with synthetic data

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
SUPPLYIQ_PROFILE=public python -m streamlit run app.py --server.port 8502
~~~

Open http://localhost:8502. A fresh checkout generates the built-in fixture once in temporary storage, then serves it from read-only SQLite. A separately prepared local `data/demo.db`, when present, is opened read-only. You can create that reusable fixture explicitly with `SUPPLYIQ_PROFILE=demo python -m supplyiq --init-demo`. Docker Compose runs the same public entry point on port 8501. See [.env.example](.env.example) for explicit local settings.

## Historical PostgreSQL workspace

Use a dedicated local PostgreSQL 16 database. For a fresh setup, download the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), review the [data notice](docs/data-sources.md), and extract the nine source files into `data/raw/`.

~~~bash
source .venv/bin/activate
export SUPPLYIQ_PROFILE=local
export DATABASE_URL=postgresql+psycopg:///supplyiq

# First-time setup on a new database
createdb supplyiq
python -m supplyiq --olist data/raw
python -m supplyiq --warehouse data/raw

# Launch against the configured snapshot
python -m streamlit run app.py
~~~

For an existing loaded workspace, skip the first-time setup commands. Back up and test restoration before intentionally refreshing a historical database. Run the warehouse loader after a snapshot refresh so both layers reconcile. Streamlit and FastAPI use the same [KPI definitions](docs/kpis.md).

~~~bash
psql -X -d supplyiq -f sql/warehouse/analysis.sql
python -m uvicorn api:app --port 8000
~~~

See the [27 business analyses](docs/business-sql.md) and [data dictionary](docs/data-dictionary.md). **AI & Automated Insights** labels rule-based briefs **Automated analytical insights**. The public profile always uses this deterministic mode and requires no API keys or external AI services. Local users can opt into external AI by setting `OPENAI_API_KEY` and `OPENAI_MODEL`. A successful nonempty response is labeled **AI-generated insights**. External AI may incur API charges and has yet to be live-tested.

## Tests

~~~bash
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Include PostgreSQL coverage with dedicated local test databases
createdb supplyiq_demo_test
createdb supplyiq_warehouse_test
SUPPLYIQ_TEST_POSTGRES_URL=postgresql+psycopg:///supplyiq_demo_test \
SUPPLYIQ_TEST_WAREHOUSE_URL=postgresql+psycopg:///supplyiq_warehouse_test \
python -m pytest -q
~~~

## Public deployment

Streamlit Community Cloud can build from `main`, launch `app.py` with Python 3.12, and use an empty secrets configuration. See the [deployment runbook](docs/deployment.md) for exact steps and verification. No live URL has been assigned.

## Known limitations

Historical aggregate distribution requires a separate licensing, privacy, and reconciliation review. The public demo is synthetic. Shipping distances are ZIP-centroid straight-line estimates. Forecasts and the classifier are experimental, inventory is simulated, and external AI is optional and has yet to be live-tested. Streamlit Community Cloud runtime and resource usage remain to be verified after deployment.
