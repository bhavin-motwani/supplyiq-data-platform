WITH segments AS (
 SELECT date_trunc('month',purchase_date)::date AS month, leg,
        extract(epoch FROM end_at-start_at)/3600 AS hours
 FROM analytics.order_delivery CROSS JOIN LATERAL (VALUES
  ('purchase to approval',purchased_at,approved_at),('approval to carrier',approved_at,carrier_at),
  ('carrier to delivery',carrier_at,delivered_at)
 ) steps(leg,start_at,end_at)
 WHERE status='delivered'
)
SELECT month,leg,count(*) AS delivered_orders,count(*) FILTER (WHERE hours>=0) AS valid_segments,
       count(*) FILTER (WHERE hours<0) AS reversed_segments,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY hours) FILTER (WHERE hours>=0) AS median_hours,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY hours) FILTER (WHERE hours>=0) AS p90_hours
FROM segments GROUP BY 1,2 ORDER BY 1,2;
