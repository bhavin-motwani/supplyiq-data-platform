WITH dates AS (
 SELECT unnest(ARRAY[order_purchase_timestamp,order_approved_at,order_delivered_carrier_date,
   order_delivered_customer_date,order_estimated_delivery_date]) AS stamp FROM staging.orders
 UNION ALL SELECT shipping_limit_date FROM staging.order_items
 UNION ALL SELECT review_creation_date FROM staging.reviews
 UNION ALL SELECT review_answer_timestamp FROM staging.reviews
), money AS (
 SELECT price AS amount FROM staging.order_items UNION ALL SELECT freight_value FROM staging.order_items
 UNION ALL SELECT payment_value FROM staging.payments
), zips AS (
 SELECT customer_zip_code_prefix AS prefix FROM staging.customers
 UNION ALL SELECT seller_zip_code_prefix FROM staging.sellers
 UNION ALL SELECT geolocation_zip_code_prefix FROM staging.geolocation
), results AS (
 SELECT 'valid_source_timestamp_range' AS name,count(*) AS invalid FROM dates
 WHERE stamp IS NOT NULL AND (stamp < TIMESTAMP '2010-01-01' OR stamp >= TIMESTAMP '2031-01-01')
 UNION ALL SELECT 'finite_money_at_cent_precision',count(*) FROM money
 WHERE amount < 0 OR amount >= 'Infinity'::numeric OR amount <> round(amount,2)
 UNION ALL SELECT 'valid_zip_prefix_format',count(*) FROM zips WHERE prefix !~ '^[0-9]{1,5}$'
)
SELECT name,invalid=0 AS passed,invalid::text AS observed,'0' AS expected FROM results;
