SELECT c.month, c.gmv, p.gmv AS prior_year_gmv,
       100.0*(c.gmv-p.gmv)/nullif(p.gmv,0) AS yoy_gmv_growth_pct
FROM analytics.monthly_operations c JOIN analytics.monthly_operations p
 ON p.month=c.month-interval '1 year'
WHERE c.comparable AND p.comparable ORDER BY c.month;
