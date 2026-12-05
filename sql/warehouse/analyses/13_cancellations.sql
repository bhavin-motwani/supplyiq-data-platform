SELECT date_trunc('month',purchase_date)::date AS month,count(*) AS orders,
       count(*) FILTER (WHERE status='canceled') AS canceled,
       count(*) FILTER (WHERE status='unavailable') AS unavailable,
       100.0*count(*) FILTER (WHERE status='canceled')/count(*) AS cancellation_pct
FROM analytics.fact_orders GROUP BY 1 ORDER BY 1;
