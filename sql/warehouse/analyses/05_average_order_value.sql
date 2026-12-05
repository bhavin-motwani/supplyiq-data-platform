SELECT date_trunc('month',purchase_date)::date AS month,
       count(*) FILTER (WHERE commerce_eligible) AS eligible_orders, sum(gmv) AS gmv,
       sum(gmv)/nullif(count(*) FILTER (WHERE commerce_eligible),0) AS average_order_value
FROM analytics.order_metrics GROUP BY 1 ORDER BY 1;
