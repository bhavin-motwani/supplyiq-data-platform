WITH products AS (
 SELECT i.product_key,sum(i.price) AS gmv
 FROM analytics.fact_order_items i JOIN analytics.order_metrics o USING (order_id)
 WHERE o.commerce_eligible GROUP BY 1
), ranked AS (
 SELECT *, sum(gmv) OVER (ORDER BY gmv DESC,product_key ROWS UNBOUNDED PRECEDING) AS running_gmv,
        sum(gmv) OVER () AS total_gmv, row_number() OVER (ORDER BY gmv DESC,product_key) AS product_rank
 FROM products
)
SELECT product_rank, product_key, gmv, running_gmv/nullif(total_gmv,0) AS cumulative_share,
       (running_gmv-gmv)<0.8*total_gmv AS in_first_eighty_percent
FROM ranked ORDER BY product_rank;
