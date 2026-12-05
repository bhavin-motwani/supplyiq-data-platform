SELECT region,count(*) AS orders,count(is_on_time) AS eligible_deliveries,
       100.0*avg(is_on_time) AS on_time_pct,
       avg(delivery_days) FILTER (WHERE is_on_time IS NOT NULL) AS avg_delivery_days
FROM analytics.order_metrics GROUP BY 1 ORDER BY eligible_deliveries DESC;
