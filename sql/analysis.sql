-- Install shared views with python -m supplyiq --install-analytics.
SELECT region, COUNT(*) AS orders, SUM(eligible_gmv) AS gmv, SUM(eligible_freight) AS freight
FROM analytics_orders GROUP BY region ORDER BY gmv DESC;

SELECT region, COUNT(is_on_time) AS eligible_deliveries,
       AVG(1.0 - is_on_time) * 100 AS late_pct, AVG(delivery_days) AS avg_days
FROM analytics_orders WHERE is_on_time IS NOT NULL GROUP BY region;

SELECT seller_id, COUNT(*) AS eligible_orders, AVG(1.0 - is_on_time) * 100 AS late_pct
FROM analytics_seller_orders GROUP BY seller_id
HAVING COUNT(*) >= MAX(minimum_eligible_orders) ORDER BY late_pct DESC, seller_id;

SELECT p.category,
       SUM(i.price) AS gmv, SUM(i.freight) AS freight
FROM order_items i JOIN products p ON i.product_id = p.product_id
JOIN analytics_orders o ON i.order_id = o.order_id
WHERE o.commerce_eligible = 1
GROUP BY p.category ORDER BY gmv DESC;

WITH customer_orders AS (SELECT customer_id, COUNT(*) AS orders FROM orders GROUP BY customer_id)
SELECT SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(*), 0) AS repeat_customer_fraction
FROM customer_orders;

SELECT order_id, region, eligible_gmv AS gmv,
       DENSE_RANK() OVER (PARTITION BY region ORDER BY eligible_gmv DESC) AS regional_rank
FROM analytics_orders;
