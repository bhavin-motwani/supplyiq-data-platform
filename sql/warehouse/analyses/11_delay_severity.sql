WITH banded AS (
 SELECT region,CASE WHEN days_late=0 THEN '0 days' WHEN days_late<=3 THEN '1–3 days'
                    WHEN days_late<=7 THEN '4–7 days' ELSE '8+ days' END AS delay_band
 FROM analytics.order_metrics WHERE is_on_time IS NOT NULL
)
SELECT region,delay_band,count(*) AS deliveries,
       100.0*count(*)/sum(count(*)) OVER (PARTITION BY region) AS regional_share_pct
FROM banded GROUP BY 1,2 ORDER BY 1,2;
