# KPI definitions

Filter purchase dates and customer regions first. Dates refer to the recorded calendar dates, with both selected endpoints included. Counts and monetary totals use the active historical or synthetic snapshot. Olist amounts are BRL and demo amounts are illustrative BRL. Monetary reconciliation uses unrounded totals. Dashboard cards round for display.

| Metric | Population and calculation |
|---|---|
| Orders | Count one row per order across all statuses in scope. |
| GMV | Sum item prices, excluding orders with status `canceled` or `unavailable`. Includes other eligible statuses. Item price excludes freight. This is order item value and does not measure settled revenue. |
| Freight charged | Sum item freight charges over the same eligible orders as GMV. Freight is the charge to the customer. |
| Eligible deliveries | Delivered orders with both delivery and estimated dates and a valid lateness flag. Missing outcomes are excluded from both the numerator and denominator. |
| On-time delivery (%) | Eligible orders delivered on or before the estimated calendar date divided by eligible deliveries, multiplied by 100. Return unavailable when the denominator is zero. |
| Late delivery (%) | Eligible orders delivered after the estimated calendar date divided by eligible deliveries, multiplied by 100. |
| Average delivery days | Mean elapsed calendar time in fractional days between purchase and delivery over eligible deliveries with a valid elapsed time. |
| Seller late delivery (%) | Same late definition at distinct seller–order grain. Include sellers with at least 20 eligible orders after filtering. Repeated items from the same seller do not add to the denominator. A multi-seller order contributes to each associated seller, so seller denominators are not additive across sellers. |
| Category GMV and freight | Sum eligible item charges at category grain. Category totals reconcile to order-grain totals under the same scope. |

The canonical definitions live in [order metrics SQL](../sql/metric_orders.sql) and [seller eligibility SQL](../sql/metric_seller_orders.sql). The Streamlit dashboard, KPI and seller API, SQL examples, and CSV exports use these contracts. Local order exports include the eligible money and nullable `is_on_time` flag. Public order exports group by purchase day, region, and status, and include eligible and on-time counts so rates can be recomputed with the correct denominator. The seller export uses the same filtered ranking and percentage as the seller page. Overview trends and GMV anomaly inputs apply the same commerce rule.

The review analysis describes an association between delivery outcomes and reviews. Forecast values are historical evaluations or forecasts from the end of the loaded snapshot. Inventory calculations are simulations.

The PostgreSQL warehouse uses the same [shared order and seller policy](../sql/order_policy.sql). Payment reconciliation deliberately compares independent, all-status order-level payments and item charges, so its figures have a different scope from eligible GMV and freight. [Warehouse data dictionary](data-dictionary.md)
