WITH customers AS MATERIALIZED (
 SELECT orders,gmv,max(last_purchase) OVER ()-last_purchase AS recency_days
 FROM analytics.repeat_customers
), cutoffs AS MATERIALIZED (
 SELECT percentile_disc(0.25) WITHIN GROUP (ORDER BY recency_days) AS recent_days,
        percentile_disc(0.75) WITHIN GROUP (ORDER BY recency_days) AS lapsed_days,
        percentile_disc(0.75) WITHIN GROUP (ORDER BY gmv) AS high_value
 FROM customers
), segments AS (
 SELECT *,CASE WHEN orders>=2 AND recency_days<=recent_days AND gmv>=high_value THEN 'high-value repeat'
               WHEN orders>=2 AND recency_days>lapsed_days THEN 'lapsed repeat'
               WHEN orders>=2 THEN 'other repeat'
               WHEN recency_days<=recent_days THEN 'recent single-order' ELSE 'other single-order' END AS segment
 FROM customers CROSS JOIN cutoffs
)
SELECT segment,count(*) AS customers,avg(recency_days) AS avg_recency_days,
       avg(orders) AS avg_frequency,sum(gmv) AS item_value FROM segments GROUP BY 1 ORDER BY customers DESC;
