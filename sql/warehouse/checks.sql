WITH metrics AS (
 SELECT
 (SELECT sum(price) FROM staging.order_items) AS raw_price,
 (SELECT sum(price) FROM analytics.fact_order_items) AS fact_price,
 (SELECT sum(freight_value) FROM staging.order_items) AS raw_freight,
 (SELECT sum(freight) FROM analytics.fact_order_items) AS fact_freight,
 (SELECT sum(payment_value) FROM staging.payments) AS raw_payments,
 (SELECT sum(amount) FROM analytics.fact_payments) AS fact_payments,
 (SELECT sum(payment_amount) FROM analytics.order_financials) AS mart_payments,
 (SELECT sum(item_value) FROM analytics.order_financials) AS mart_items,
 (SELECT sum(freight) FROM analytics.order_financials) AS mart_freight,
 (SELECT count(*) FROM analytics.order_financials) AS order_mart_rows,
 (SELECT count(*) FROM analytics.fact_orders) AS order_rows,
 (SELECT count(*) FROM analytics.seller_shipments) AS shipment_rows,
 (SELECT count(DISTINCT (order_id,seller_key)) FROM analytics.fact_order_items) AS expected_shipments,
 (SELECT count(*) FROM staging.category_translation) AS translation_rows,
 (SELECT count(DISTINCT product_category_name) FROM staging.category_translation) AS translation_keys,
 (SELECT count(*) FROM staging.geolocation WHERE geolocation_lat NOT BETWEEN -34 AND 6
         OR geolocation_lng NOT BETWEEN -74 AND -34) AS excluded_points,
 (SELECT count(*) FROM analytics.dim_geography WHERE coordinate_samples=0) AS missing_coordinates,
 (SELECT count(*) FROM analytics.seller_shipments WHERE straight_line_km IS NULL) AS unmapped_shipments,
 (SELECT count(*) FROM analytics.fact_orders WHERE purchase_date NOT BETWEEN DATE '2010-01-01' AND DATE '2030-12-31') AS invalid_dates,
 (SELECT count(*) FROM staging.orders WHERE order_status NOT IN
  ('approved','canceled','created','delivered','invoiced','processing','shipped','unavailable')) AS unknown_statuses,
 (SELECT count(*) FROM staging.orders WHERE order_delivered_customer_date < order_purchase_timestamp
  OR order_estimated_delivery_date < order_purchase_timestamp) AS reversed_delivery
)
SELECT name, observed=expected OR expected IS NULL AS passed, observed, coalesce(expected,'informational') AS expected
FROM metrics CROSS JOIN LATERAL (VALUES
 ('item_value_at_fact',trim_scale(raw_price)::text,trim_scale(fact_price)::text),
 ('freight_at_fact',trim_scale(raw_freight)::text,trim_scale(fact_freight)::text),
 ('payments_at_fact',trim_scale(raw_payments)::text,trim_scale(fact_payments)::text),
 ('payment_join_safety',trim_scale(fact_payments)::text,trim_scale(mart_payments)::text),
 ('item_join_safety',trim_scale(fact_price)::text,trim_scale(mart_items)::text),
 ('freight_join_safety',trim_scale(fact_freight)::text,trim_scale(mart_freight)::text),
 ('order_mart_grain',order_mart_rows::text,order_rows::text),
 ('seller_shipment_grain',shipment_rows::text,expected_shipments::text),
 ('unique_category_translation',translation_keys::text,translation_rows::text),
 ('valid_purchase_date_range',invalid_dates::text,'0'),
 ('known_order_statuses',unknown_statuses::text,'0'),
 ('chronological_delivery',reversed_delivery::text,'0'),
 ('out_of_bounds_geolocation_rows',excluded_points::text,NULL),
 ('geographies_without_coordinates',missing_coordinates::text,NULL),
 ('shipments_without_distance',unmapped_shipments::text,NULL)
) AS checks(name,observed,expected);
