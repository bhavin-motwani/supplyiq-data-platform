SELECT count(*) AS customers,count(*) FILTER (WHERE orders>1) AS repeat_customers,
       100.0*count(*) FILTER (WHERE orders>1)/nullif(count(*),0) AS repeat_customer_pct
FROM analytics.repeat_customers;
