# SupplyIQ

SupplyIQ is a supply chain and logistics analytics platform built with PostgreSQL, Python, Streamlit, and Plotly. It combines an order-grain KPI layer, a dimensional warehouse, 27 business SQL analyses, and an interactive dashboard.

![SupplyIQ Executive Overview showing verified aggregate historical metrics](docs/screenshots/historical-executive-overview.png)

[Logistics screenshot](docs/screenshots/historical-logistics.png) · [Dashboard guide](docs/dashboard.md) · [Architecture](docs/architecture.md) · [Schema and ER diagram](docs/warehouse-schema.md) · [Data sources and licensing](docs/data-sources.md)

## Features

- **Business intelligence** covers executive KPIs, shipment lanes and service performance, seller and product rankings, customer retention and RFM segmentation, and payment reconciliation.
- **Advanced analytics** includes delivery and satisfaction statistics, an experimental delay classifier, a seasonal-naive order forecast, and an inventory simulator with optional economic order quantity.
- **Platform operations** include validation and ingestion history, benchmark results, automated aggregate insights with optional external AI, and a FastAPI interface for readiness, KPIs, seller metrics, and inventory simulation.
- **Data engineering** ingests all nine Olist files into PostgreSQL staging, builds five fact tables and seven dimensions, reconciles source and target counts and amounts, and publishes the warehouse in a transaction. The public demo uses a separate read-only synthetic database.

## Measured results

| Verification | Result |
|---|---|
| Historical PostgreSQL snapshot | 99,441 orders, 112,650 order items, 1,000,163 staged geolocation rows |
| Validation | Seven snapshot checks and 49 passing warehouse validation and informational entries |
| Test suites | 17 automated tests passed with SQLite and PostgreSQL 16. Ten historical and eight synthetic profile pages passed smoke tests. |
| Selected warehouse query timings | Canceled-order lookup 5.567 → 0.041 ms, debit-card summary 8.580 → 4.150 ms, ZIP-state customer lookup 5.110 → 0.040 ms, customer order history 5.330 → 0.014 ms |
| Local Chrome render | Executive Overview 3.78 s, first Logistics navigation 2.08 s |

Query timings are warm-cache medians from seven measured local runs per configuration using `EXPLAIN ANALYZE`. See the [benchmark methodology and plans](docs/warehouse-benchmarks.md).

**Delivery prediction is experimental and does not outperform its baseline.** On the chronological historical holdout of 19,294 orders, the classifier's average precision was **0.03455**, below the constant-score prevalence baseline of **0.03493**. This result supports demonstration and evaluation only. The demand forecast is a separate seasonal-naive baseline. [Dashboard methodology](docs/dashboard.md)

## Quick start with synthetic data

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
SUPPLYIQ_PROFILE=demo python -m supplyiq --init-demo
SUPPLYIQ_PROFILE=public python -m streamlit run app.py --server.port 8502
~~~

Open http://localhost:8502. The initializer builds `data/demo.db`. The public profile uses the fixed synthetic snapshot and aggregate-only exports. `docker compose up --build` provides an alternative demo on port 8501. The optional Compose PostgreSQL service uses local port 5433. See [deployment notes](docs/deployment.md) and [.env.example](.env.example) for configuration.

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

See the [27 business analyses](docs/business-sql.md), [data dictionary](docs/data-dictionary.md), and [roadmap](docs/roadmap.md). **AI & Automated Insights** labels rule-based briefs **Automated analytical insights**. The public profile always uses this deterministic mode and requires no API keys or external AI services. Local users can opt into external AI by setting `OPENAI_API_KEY` and `OPENAI_MODEL`. A successful nonempty response is labeled **AI-generated insights**. External AI may incur API charges and has yet to be live-tested.

## Tests

~~~bash
python -m pytest -q

# Include PostgreSQL coverage with dedicated local test databases
createdb supplyiq_demo_test
createdb supplyiq_warehouse_test
SUPPLYIQ_TEST_POSTGRES_URL=postgresql+psycopg:///supplyiq_demo_test \
SUPPLYIQ_TEST_WAREHOUSE_URL=postgresql+psycopg:///supplyiq_warehouse_test \
python -m pytest -q
~~~
