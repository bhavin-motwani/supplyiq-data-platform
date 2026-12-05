SELECT p.category, count(*) AS units, count(DISTINCT i.order_id) AS category_orders,
       sum(i.price) AS gmv, sum(i.freight) AS freight,
       dense_rank() OVER (ORDER BY sum(i.price) DESC) AS gmv_rank
FROM analytics.fact_order_items i JOIN analytics.dim_product p USING (product_key)
JOIN analytics.order_metrics o USING (order_id)
WHERE o.commerce_eligible GROUP BY p.category ORDER BY gmv_rank,p.category;
