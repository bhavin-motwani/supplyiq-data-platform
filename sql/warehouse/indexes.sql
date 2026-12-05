CREATE INDEX IF NOT EXISTS warehouse_order_status_purchase_idx
 ON analytics.fact_orders (status, purchase_date) INCLUDE (order_id);
CREATE INDEX IF NOT EXISTS warehouse_payment_type_order_idx
 ON analytics.fact_payments (payment_type, order_id) INCLUDE (amount, installments);
CREATE INDEX IF NOT EXISTS warehouse_customer_region_idx
 ON analytics.dim_customer (geography_id);
CREATE INDEX IF NOT EXISTS warehouse_order_customer_date_idx
 ON analytics.fact_orders (customer_key, purchase_date);
