# Architecture

```mermaid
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
```

## Data grains

- `orders` has one row per order with source, status, order dates, region, customer key, averaged review score, and delivery fields.
- `order_items` has one row per order and item ID. `products` has one row per product ID.
- `order_metrics` aggregates items before joining to orders. Monetary columns in this base view contain all item charges. The analytics layer applies the shared business population.
- `analytics_orders` applies commerce eligibility and defines the delivery outcome. `analytics_seller_orders` deduplicates order–seller pairs and includes only eligible delivery outcomes. The application embeds these SQL definitions as CTEs so existing snapshots can be read without schema changes. Administrators can install the same definitions as views for SQL clients.
- `quality_checks` contains the most recent successful check results. `pipeline_runs` retains successful snapshot runs. `ingestion_attempts` records outcomes after target verification, including failures and their stage, when the target is writable. Existing snapshots show their original check results until explicitly reloaded.

## Snapshot safety

The importer reconciles raw and normalized counts, checks relationships and timestamps, and verifies published table counts, item totals, and order-view grain. PostgreSQL uses a transaction-scoped advisory lock and SQLite uses an immediate writer transaction to serialize snapshot publication. Failed publication rolls back both DDL and data. Failed attempts are recorded in a separate transaction after rollback. A failed connection or protected-target refusal cannot be recorded in the target without making a write to it.

Application queries use a pooled connection by URL. Normal file-backed SQLite reads use read-only mode. PostgreSQL application queries use read-only transactions. The dashboard defaults to the public profile. It reads the synthetic SQLite snapshot in read-only mode and generates it once per process in a temporary directory when the local demo file is absent. Keep history, demo databases, dump files, and raw sources outside hosted artifacts.

## Model scope

The delay model is evaluated chronologically on delivered orders with known labels using region, order item value, freight charged and item count. The forecast is a seasonal-naive order-count baseline. Inventory inputs are scenario assumptions. See [KPI definitions](kpis.md) for the scope of reported aggregates.

## Dimensional warehouse

The explicit PostgreSQL warehouse loader streams nine typed sources into `staging` and builds fact and dimension snapshots in `analytics`. Warehouse facts preserve order, item, payment, review and fulfillment grains. The order metrics view aggregates payments and items independently before joining. The public and SQLite app paths continue to use the order-grain analytical snapshot.

The warehouse compares its order metrics to the existing historical application snapshot before publication. The local dashboard uses this verified warehouse version to extend logistics, customer and payment analytics. See the [warehouse schema](warehouse-schema.md) and [data dictionary](data-dictionary.md).

## Dashboard presentation

`app.py` coordinates profile-aware navigation and shared filters. `dashboard_data.py` defines scoped, parameterized datasets and bounded caches. `dashboard_pages.py` organizes reports, and `dashboard_ui.py` supplies visual primitives. The cache keys separate database/profile identities and incorporate the latest successful snapshot versions. State and purchase-date filters are passed as bound parameters. Full-frame model evaluation runs only by request. Public mode cannot reach PostgreSQL warehouse tables and only offers aggregate downloads. See the [dashboard guide and screenshots](dashboard.md).
