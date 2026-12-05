WITH method AS (
 SELECT payment_type,count(*) AS payment_records,count(DISTINCT order_id) AS orders,sum(amount) AS amount
 FROM analytics.fact_payments GROUP BY 1
)
SELECT *,100*amount/nullif(sum(amount) OVER (),0) AS recorded_amount_share_pct
FROM method ORDER BY amount DESC;
