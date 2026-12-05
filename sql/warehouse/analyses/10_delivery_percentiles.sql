SELECT region,count(delivery_days) AS measured_deliveries,
       percentile_cont(0.50) WITHIN GROUP (ORDER BY delivery_days) AS median_days,
       percentile_cont(0.90) WITHIN GROUP (ORDER BY delivery_days) AS p90_days
FROM analytics.order_metrics WHERE is_on_time IS NOT NULL GROUP BY 1 ORDER BY 1;
