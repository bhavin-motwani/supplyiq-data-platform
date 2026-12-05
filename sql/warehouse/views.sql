CREATE OR REPLACE VIEW analytics.order_financials AS
WITH items AS (
 SELECT order_id, sum(price) AS item_value, sum(freight) AS freight, count(*) AS units
 FROM analytics.fact_order_items GROUP BY order_id
), payments AS (
 SELECT order_id, sum(amount) AS payment_amount, count(*) AS payment_records
 FROM analytics.fact_payments GROUP BY order_id
)
SELECT o.order_id, coalesce(i.item_value,0) AS item_value, coalesce(i.freight,0) AS freight,
 coalesce(i.units,0) AS units, coalesce(p.payment_amount,0) AS payment_amount,
 coalesce(p.payment_records,0) AS payment_records
FROM analytics.fact_orders o LEFT JOIN items i USING (order_id) LEFT JOIN payments p USING (order_id);

CREATE OR REPLACE VIEW analytics.order_delivery AS
WITH outcomes AS (
 SELECT o.order_id, o.purchase_date, o.status, o.purchased_at, d.approved_at, d.carrier_at, d.delivered_at, d.estimated_at,
 CASE WHEN d.delivered_at IS NOT NULL THEN (d.delivered_at::date > d.estimated_at::date)::integer END AS late
 FROM analytics.fact_orders o JOIN analytics.fact_deliveries d USING (order_id)
)
SELECT *, {{is_on_time}} AS is_on_time,
 CASE WHEN delivered_at >= purchased_at THEN extract(epoch FROM delivered_at-purchased_at)/86400 END AS delivery_days,
 CASE WHEN status = 'delivered' AND late IS NOT NULL
      THEN greatest(delivered_at::date-estimated_at::date,0) END AS days_late
FROM outcomes;

CREATE OR REPLACE VIEW analytics.order_metrics AS
SELECT o.order_id, o.customer_key, o.purchase_date, o.status, o.purchased_at, g.state AS region,
 {{commerce_eligible}} AS commerce_eligible,
 CASE WHEN {{commerce_eligible}} THEN m.item_value ELSE 0 END AS gmv,
 CASE WHEN {{commerce_eligible}} THEN m.freight ELSE 0 END AS freight,
 m.units, m.payment_amount, m.payment_records, d.is_on_time, d.delivery_days, d.days_late
FROM analytics.fact_orders o JOIN analytics.dim_customer c USING (customer_key)
JOIN analytics.dim_geography g USING (geography_id)
JOIN analytics.order_financials m USING (order_id)
JOIN (SELECT order_id,is_on_time,delivery_days,days_late FROM analytics.order_delivery) d USING (order_id);

CREATE OR REPLACE VIEW analytics.order_reviews AS
SELECT order_id, avg(score) AS review_score, count(*) AS review_count
FROM analytics.fact_reviews GROUP BY order_id;

CREATE OR REPLACE VIEW analytics.seller_shipments AS
WITH seller_orders AS (
 SELECT order_id, seller_key, sum(price) AS seller_item_value, sum(freight) AS seller_freight, count(*) AS units
 FROM analytics.fact_order_items GROUP BY order_id, seller_key
)
SELECT so.order_id, so.seller_key, o.purchase_date, o.status, o.is_on_time, o.delivery_days, o.days_late,
 origin.state AS origin_state, destination.state AS destination_state,
 origin.latitude AS origin_latitude, origin.longitude AS origin_longitude,
 destination.latitude AS destination_latitude, destination.longitude AS destination_longitude,
 so.seller_item_value, so.seller_freight, so.units,
 CASE WHEN origin.latitude IS NOT NULL AND destination.latitude IS NOT NULL THEN
  6371.0088 * 2 * asin(sqrt(least(1.0,greatest(0.0,
   power(sin(radians(destination.latitude-origin.latitude)/2),2)
   + cos(radians(origin.latitude))*cos(radians(destination.latitude))
     * power(sin(radians(destination.longitude-origin.longitude)/2),2)))))
 END AS straight_line_km,
 {{commerce_eligible}} AS commerce_eligible,
 {{minimum_seller_orders}} AS minimum_eligible_orders
FROM seller_orders so JOIN analytics.order_delivery o USING (order_id)
JOIN (SELECT order_id,customer_key FROM analytics.fact_orders) f USING (order_id)
JOIN analytics.dim_seller s USING (seller_key)
JOIN analytics.dim_customer c USING (customer_key)
JOIN analytics.dim_geography origin ON origin.geography_id = s.geography_id
JOIN analytics.dim_geography destination ON destination.geography_id = c.geography_id;

CREATE OR REPLACE VIEW analytics.daily_operations AS
WITH bounds AS (SELECT min(purchase_date) AS first_day, max(purchase_date) AS last_day FROM analytics.fact_orders),
 daily AS (
  SELECT purchase_date, count(*) AS orders, sum(gmv) AS gmv, sum(freight) AS freight,
   count(is_on_time) AS eligible_deliveries, sum(is_on_time) AS on_time
  FROM analytics.order_metrics GROUP BY purchase_date
 )
SELECT d.date_key AS day, coalesce(orders,0) AS orders, coalesce(gmv,0) AS gmv,
 coalesce(freight,0) AS freight, coalesce(eligible_deliveries,0) AS eligible_deliveries,
 coalesce(on_time,0) AS on_time
FROM analytics.dim_date d CROSS JOIN bounds b LEFT JOIN daily f ON f.purchase_date=d.date_key
WHERE d.date_key BETWEEN b.first_day AND b.last_day;

CREATE OR REPLACE VIEW analytics.monthly_operations AS
SELECT date_trunc('month',day)::date AS month, sum(orders) AS orders, sum(gmv) AS gmv, sum(freight) AS freight,
 count(*) AS observed_calendar_days, count(*) FILTER (WHERE orders>0) AS active_days,
 (count(*) = extract(day FROM date_trunc('month',min(day))+interval '1 month - 1 day')
  AND count(*) FILTER (WHERE orders>0) >= 0.8*count(*)) AS comparable
FROM analytics.daily_operations GROUP BY 1;

CREATE OR REPLACE VIEW analytics.repeat_customers AS
SELECT c.customer_unique_id, count(*) AS orders, min(o.purchase_date) AS first_purchase,
 max(o.purchase_date) AS last_purchase, sum(m.item_value) AS gmv
FROM analytics.fact_orders o JOIN analytics.dim_customer c USING (customer_key)
JOIN analytics.order_financials m USING (order_id)
WHERE {{commerce_eligible}} GROUP BY c.customer_unique_id;

CREATE OR REPLACE VIEW analytics.payment_reconciliation AS
SELECT o.order_id, o.purchase_date, o.status, o.item_value, o.freight, o.payment_amount,
 o.units, o.payment_records, o.payment_amount-o.item_value-o.freight AS difference
FROM (SELECT f.purchase_date,f.status,m.* FROM analytics.fact_orders f
      JOIN analytics.order_financials m USING (order_id)) o;

CREATE OR REPLACE VIEW analytics.customer_cohort_activity AS
WITH comparable_orders AS (
 SELECT c.customer_unique_id, date_trunc('month',o.purchase_date)::date AS active_month
 FROM analytics.fact_orders o JOIN analytics.dim_customer c USING (customer_key)
 WHERE {{commerce_eligible}}
), customer_months AS (
 SELECT DISTINCT customer_unique_id, active_month FROM comparable_orders
)
SELECT customer_unique_id, min(active_month) OVER (PARTITION BY customer_unique_id) AS cohort_month, active_month
FROM customer_months;
