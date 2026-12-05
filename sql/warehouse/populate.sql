WITH locations AS (
 SELECT customer_state AS state, lpad(customer_zip_code_prefix,5,'0') AS zip FROM staging.customers
 UNION SELECT seller_state, lpad(seller_zip_code_prefix,5,'0') FROM staging.sellers
 UNION SELECT geolocation_state, lpad(geolocation_zip_code_prefix,5,'0') FROM staging.geolocation
), points AS (
 SELECT DISTINCT geolocation_state AS state, lpad(geolocation_zip_code_prefix,5,'0') AS zip,
       geolocation_lat AS lat, geolocation_lng AS lon
 FROM staging.geolocation
 WHERE geolocation_lat BETWEEN -34 AND 6 AND geolocation_lng BETWEEN -74 AND -34
), centroids AS (
 SELECT state, zip, avg(lat) AS lat, avg(lon) AS lon, count(*) AS samples
 FROM points GROUP BY state, zip
)
INSERT INTO analytics.dim_geography
SELECT state || ':' || zip, state, zip, lat, lon, coalesce(samples,0)
FROM locations LEFT JOIN centroids USING (state, zip);
INSERT INTO analytics.dim_customer
SELECT customer_id, customer_unique_id, customer_state || ':' || lpad(customer_zip_code_prefix,5,'0'), customer_city
FROM staging.customers;
INSERT INTO analytics.dim_seller
SELECT seller_id, seller_state || ':' || lpad(seller_zip_code_prefix,5,'0'), seller_city FROM staging.sellers;
INSERT INTO analytics.dim_product
SELECT product_id, p.product_category_name, coalesce(t.product_category_name_english,p.product_category_name,'unknown'),
 product_name_lenght, product_description_lenght, product_photos_qty, product_weight_g,
 product_length_cm, product_height_cm, product_width_cm
FROM staging.products p LEFT JOIN staging.category_translation t USING (product_category_name);
INSERT INTO analytics.dim_order_status SELECT DISTINCT order_status FROM staging.orders;
INSERT INTO analytics.dim_payment_type SELECT DISTINCT payment_type FROM staging.payments;
WITH source_dates AS (
 SELECT unnest(ARRAY[order_purchase_timestamp,order_approved_at,order_delivered_carrier_date,
                     order_delivered_customer_date,order_estimated_delivery_date])::date AS day FROM staging.orders
 UNION ALL SELECT shipping_limit_date::date FROM staging.order_items
 UNION ALL SELECT review_creation_date::date FROM staging.reviews
 UNION ALL SELECT review_answer_timestamp::date FROM staging.reviews
), span AS (SELECT min(day) AS first_day, max(day) AS last_day FROM source_dates)
INSERT INTO analytics.dim_date
SELECT day::date, extract(year FROM day), extract(quarter FROM day), extract(month FROM day),
 extract(isodow FROM day), date_trunc('month',day)::date, date_trunc('quarter',day)::date
FROM span CROSS JOIN LATERAL generate_series(first_day::timestamp,last_day::timestamp,interval '1 day') AS days(day);
INSERT INTO analytics.fact_orders
SELECT order_id, customer_id, order_purchase_timestamp::date, order_status, order_purchase_timestamp FROM staging.orders;
INSERT INTO analytics.fact_order_items
SELECT order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value FROM staging.order_items;
INSERT INTO analytics.fact_payments
SELECT order_id, payment_sequential, payment_type, payment_installments, payment_value FROM staging.payments;
INSERT INTO analytics.fact_deliveries
SELECT order_id, order_approved_at, order_delivered_carrier_date, order_delivered_customer_date,
 order_estimated_delivery_date FROM staging.orders;
INSERT INTO analytics.fact_reviews
SELECT order_id, review_id, review_score, review_creation_date, review_answer_timestamp FROM staging.reviews;
