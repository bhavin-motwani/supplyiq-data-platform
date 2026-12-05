# Warehouse data dictionary

All nine historical CSVs are ingested from the original files. Source names and column definitions are kept in [staging SQL](../sql/warehouse/staging.sql). Fact/dimension types and nullability are in [warehouse DDL](../sql/warehouse/schema.sql).

| Source file | Staging table | Modeled attributes |
|---|---|---|
| `olist_orders_dataset.csv` | `orders` | Order and checkout IDs, status, purchase timestamp, approval, carrier handoff, delivery and estimated delivery. |
| `olist_order_items_dataset.csv` | `order_items` | Order-and-item sequence, product, seller, shipping limit timestamp, cent-precision item value and customer freight. |
| `olist_order_payments_dataset.csv` | `payments` | Order-and-payment sequence, payment method, installment count and recorded amount. |
| `olist_order_reviews_dataset.csv` | `reviews` | Order-and-review identity, integer satisfaction score, creation and response timestamps. Source titles and comments remain in private staging. |
| `olist_customers_dataset.csv` | `customers` | Checkout customer key, persistent shopper key, state, city and ZIP prefix. |
| `olist_products_dataset.csv` | `products` | Product category, name and description length, photo count, weight in grams, dimensions in centimeters. |
| `olist_sellers_dataset.csv` | `sellers` | Seller ID, city, state and ZIP prefix. |
| `olist_geolocation_dataset.csv` | `geolocation` | Reported state and ZIP prefix, latitude/longitude and city. Distinct coordinate pairs within the stated bounding box feed ZIP-state centroids. Invalid points remain in staging. |
| `product_category_name_translation.csv` | `category_translation` | One source category to English label mapping. Untranslated labels retain their source label. |

## Reporting columns

- **`order_financials`** has one row per order. Item value, freight, and item units are aggregated separately from recorded payment amount and payment count. Zero item/payment totals indicate no records or zero recorded values. Counts distinguish those cases.
- **`order_delivery`** has one row per order. `is_on_time` is nullable and applies to delivered orders with measured outcomes. `delivery_days` is elapsed fractional days. `days_late` is nonnegative calendar days past the promised day for eligible deliveries.
- **`order_metrics`** has one row per order. `commerce_eligible` excludes canceled and unavailable orders. The shared policy governs GMV and freight; payment amounts retain all statuses. `region` is the customer state.
- **`order_reviews`** averages the available score records per order and keeps review count. An order without a review has no row in this view.
- **`seller_shipments`** contains one seller–order pair. `seller_item_value`, `seller_freight`, and `units` come from that seller's line items. Delivery timing belongs to the whole order and can be associated with several sellers. `straight_line_km` is a Haversine distance between ZIP-state centroids using a mean Earth radius of 6,371.0088 km. Null means a centroid is unavailable. Zero can mean the same centroid. These values do not measure routes or identify an address.
- **`daily_operations`** contains one calendar day between the first and last observed purchase with zero-filled days. **`monthly_operations`** counts active purchase days and marks a month comparable if the calendar month is wholly inside the observed span and at least 80% of its days have an order. This coverage heuristic does not establish source completeness.
- **`payment_reconciliation`** computes recorded payment minus all-status item value plus freight (subtracting both charges). Refunds, discounts, taxes and accounting settlement events are not provided as independent facts.
- **`repeat_customers`** and **`customer_cohort_activity`** use commerce-eligible purchases and the persistent shopper key. The latter deduplicates to one customer per active calendar month and assigns the first observed eligible month as cohort.

See [KPI definitions](kpis.md) for the application contract and [schema and ER diagram](warehouse-schema.md) for key relationships.
