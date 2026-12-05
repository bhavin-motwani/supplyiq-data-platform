SELECT region,sum(gmv) AS gmv,sum(freight) AS freight,
       100*sum(freight)/nullif(sum(gmv),0) AS freight_to_gmv_pct
FROM analytics.order_metrics GROUP BY 1 ORDER BY 4 DESC NULLS LAST;
