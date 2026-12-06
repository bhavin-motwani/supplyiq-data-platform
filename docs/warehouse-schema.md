# PostgreSQL warehouse schema

SupplyIQ keeps the application snapshot tables and views in `public`. The warehouse owns two separate namespaces. `staging` has nine typed, full-source tables loaded by PostgreSQL `COPY`. `analytics` has the dimensions, facts, reporting views, and refresh metadata. One transaction serializes a refresh with the application snapshot loader, validates staging and published data, and publishes a complete snapshot. Failed refreshes roll back. The audit records the attempted stage in a separate transaction.

## Fact and dimension relationships

```mermaid
erDiagram
    DIM_GEOGRAPHY ||--o{ DIM_CUSTOMER : locates
    DIM_GEOGRAPHY ||--o{ DIM_SELLER : locates
    DIM_CUSTOMER ||--o{ FACT_ORDERS : places
    DIM_ORDER_STATUS ||--o{ FACT_ORDERS : classifies
    DIM_DATE ||--o{ FACT_ORDERS : dates_purchase
    FACT_ORDERS ||--o{ FACT_ORDER_ITEMS : contains
    FACT_ORDERS ||--o{ FACT_PAYMENTS : records
    FACT_ORDERS ||--|| FACT_DELIVERIES : tracks
    FACT_ORDERS ||--o{ FACT_REVIEWS : receives
    DIM_PRODUCT ||--o{ FACT_ORDER_ITEMS : identifies
    DIM_SELLER ||--o{ FACT_ORDER_ITEMS : sells
    DIM_PAYMENT_TYPE ||--o{ FACT_PAYMENTS : classifies
```

| Table | Grain and primary key | Relationships and constraints |
|---|---|---|
| `fact_orders` | One order, `order_id` | Required customer, date, and status FKs. Purchase calendar date equals timestamp cast to date. |
| `fact_order_items` | One item sequence within an order, `(order_id,item_number)` | Order, seller, product FKs. Positive item ordinal, nonnegative cent-precision price and freight. |
| `fact_payments` | One payment sequence within an order, `(order_id,payment_number)` | Order and payment type FKs. Positive sequence, nonnegative installments and amounts. Zero installments and zero amount occur in source. |
| `fact_deliveries` | One recorded fulfillment lifecycle per order, `order_id` | Order FK. Promise timestamp required. Approval, carrier and delivery timestamps can be absent. One row is enforced by reconciliation. |
| `fact_reviews` | One source review within an order, `(order_id,review_id)` | Order FK and score 1–5. A review ID can recur across orders. Comments are confined to private staging. |
| `dim_customer` | One source checkout identity, `customer_key` | Required geography FK. Reusable `customer_unique_id` is used at shopper grain for repeat, cohort and RFM metrics. |
| `dim_product` | One product, `product_key` | Source category plus optional translated label. Unknown categories use `unknown`. Attributes may be null. |
| `dim_seller` | One seller, `seller_key` | Required geography FK. |
| `dim_date` | One calendar date, `date_key` | Continuous range across event and deadline dates. Purchase uses a physical FK. Other date roles join on the corresponding timestamp cast to date. |
| `dim_geography` | One Brazilian state and normalized five-character ZIP prefix, `geography_id` | Unique `(state,zip_prefix)`. Nullable coordinates require zero valid samples. Centroids use distinct coordinate pairs inside an explicit approximate national bounding box. |
| `dim_order_status` | One source order status, `status` | Conformed statuses validated against the known source set. |
| `dim_payment_type` | One source payment type, `payment_type` | Actual methods include `not_defined`. |

Facts reuse stable Olist business keys to make reconciliation traceable. The order fact is the common parent for facts at their natural grains. Dimension attributes are snapshot attributes. There are no slowly changing dimension versions or fabricated events. FKs prevent orphan facts and dimensions, and joining raw facts across order ID alone can still multiply measures. Use the order-grain reporting views or preaggregate every child relation before combining it.

## Validation and access

`warehouse_quality` records source-to-staging counts, source fingerprints, fact and dimension counts, valid source timestamp ranges and ZIPs, cent precision, order and seller-order grains, and independent item, freight, and payment sums. Unknown geography coverage is informational. Where the application snapshot is present, the refresh also compares each order's status, region, purchase day, eligible GMV, eligible freight, and delivery outcome, plus key membership. Streamlit exposes warehouse analytics only when the last successful build agrees with the active application snapshot version.

Keep staging and base facts private. Reporting pages use aggregated SQL outputs and omit shopper IDs and comment text. The public profile cannot load or read this PostgreSQL warehouse.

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
