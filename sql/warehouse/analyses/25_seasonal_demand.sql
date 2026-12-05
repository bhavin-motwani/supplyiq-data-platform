SELECT extract(month FROM d.day)::int AS month_number,extract(isodow FROM d.day)::int AS iso_weekday,
       count(*) AS calendar_days,avg(d.orders) AS mean_daily_orders,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY d.orders) AS median_daily_orders
FROM analytics.daily_operations d JOIN analytics.monthly_operations m
 ON m.month=date_trunc('month',d.day)::date AND m.comparable
GROUP BY 1,2 ORDER BY 1,2;
