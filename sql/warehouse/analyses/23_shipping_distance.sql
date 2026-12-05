WITH bands AS (
 SELECT *,CASE WHEN straight_line_km<100 THEN 'under 100 km' WHEN straight_line_km<500 THEN '100–499 km'
               WHEN straight_line_km<1000 THEN '500–999 km' WHEN straight_line_km>=1000 THEN '1000+ km'
               ELSE 'unknown' END AS distance_band
 FROM analytics.seller_shipments WHERE commerce_eligible
)
SELECT distance_band,count(*) AS shipments,avg(seller_freight) AS avg_freight,
       avg(delivery_days) FILTER (WHERE is_on_time IS NOT NULL) AS avg_delivery_days,
       count(is_on_time) AS eligible_deliveries,100.0*avg(is_on_time) AS on_time_pct
FROM bands GROUP BY 1 ORDER BY shipments DESC;
