SELECT day,orders,gmv,avg(orders) OVER seven AS orders_daily_avg_7d,
       sum(gmv) OVER twenty_eight AS gmv_28d,
       100.0*sum(on_time) OVER twenty_eight/nullif(sum(eligible_deliveries) OVER twenty_eight,0) AS on_time_pct_28d,
       count(*) OVER twenty_eight AS days_in_window
FROM analytics.daily_operations
WINDOW seven AS (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),
       twenty_eight AS (ORDER BY day ROWS BETWEEN 27 PRECEDING AND CURRENT ROW)
ORDER BY day;
