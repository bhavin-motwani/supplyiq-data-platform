SELECT date_trunc('month',o.purchase_date)::date AS month,count(*) AS orders,
       count(r.order_id) AS reviewed_orders,100.0*count(r.order_id)/count(*) AS coverage_pct,
       avg(r.review_score) AS avg_order_review,
       100.0*count(*) FILTER (WHERE r.review_score>=4)/nullif(count(r.order_id),0) AS favorable_pct
FROM analytics.fact_orders o LEFT JOIN analytics.order_reviews r USING (order_id)
GROUP BY 1 ORDER BY 1;
