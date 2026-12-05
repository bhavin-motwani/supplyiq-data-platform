WITH scored AS (
 SELECT seller_key,count(is_on_time) AS eligible_orders,
        100.0*avg(1-is_on_time) AS late_pct, sum(seller_item_value) AS eligible_delivery_item_value
 FROM analytics.seller_shipments WHERE is_on_time IS NOT NULL
 GROUP BY seller_key HAVING count(*)>=max(minimum_eligible_orders)
)
SELECT *, dense_rank() OVER (ORDER BY late_pct) AS delivery_rank
FROM scored ORDER BY delivery_rank,seller_key;
