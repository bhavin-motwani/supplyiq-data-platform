SELECT CASE WHEN o.is_on_time=1 THEN 'on time' ELSE 'late' END AS delivery_outcome,
       count(*) AS eligible_deliveries,count(r.order_id) AS reviewed_orders,avg(r.review_score) AS avg_review,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY r.review_score) AS median_review
FROM analytics.order_metrics o LEFT JOIN analytics.order_reviews r USING (order_id)
WHERE o.is_on_time IS NOT NULL GROUP BY 1 ORDER BY 1;
