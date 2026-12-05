SELECT date_trunc('quarter',month)::date AS quarter, sum(orders) AS orders, sum(gmv) AS gmv,
       count(*)=3 AND bool_and(comparable) AS comparable
FROM analytics.monthly_operations GROUP BY 1 ORDER BY 1;
