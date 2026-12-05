CREATE SCHEMA IF NOT EXISTS staging;
CREATE TABLE IF NOT EXISTS staging.customers (
 customer_id text NOT NULL, customer_unique_id text NOT NULL, customer_zip_code_prefix text NOT NULL,
 customer_city text NOT NULL, customer_state text NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.geolocation (
 geolocation_zip_code_prefix text NOT NULL, geolocation_lat double precision NOT NULL,
 geolocation_lng double precision NOT NULL, geolocation_city text NOT NULL, geolocation_state text NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.order_items (
 order_id text NOT NULL, order_item_id integer NOT NULL, product_id text NOT NULL, seller_id text NOT NULL,
 shipping_limit_date timestamp NOT NULL, price numeric NOT NULL, freight_value numeric NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.payments (
 order_id text NOT NULL, payment_sequential integer NOT NULL, payment_type text NOT NULL,
 payment_installments integer NOT NULL, payment_value numeric NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.reviews (
 review_id text NOT NULL, order_id text NOT NULL, review_score integer NOT NULL,
 review_comment_title text, review_comment_message text, review_creation_date timestamp NOT NULL,
 review_answer_timestamp timestamp NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.orders (
 order_id text NOT NULL, customer_id text NOT NULL, order_status text NOT NULL,
 order_purchase_timestamp timestamp NOT NULL, order_approved_at timestamp,
 order_delivered_carrier_date timestamp, order_delivered_customer_date timestamp,
 order_estimated_delivery_date timestamp NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.products (
 product_id text NOT NULL, product_category_name text, product_name_lenght integer,
 product_description_lenght integer, product_photos_qty integer, product_weight_g integer,
 product_length_cm integer, product_height_cm integer, product_width_cm integer
);
CREATE TABLE IF NOT EXISTS staging.sellers (
 seller_id text NOT NULL, seller_zip_code_prefix text NOT NULL, seller_city text NOT NULL, seller_state text NOT NULL
);
CREATE TABLE IF NOT EXISTS staging.category_translation (
 product_category_name text NOT NULL, product_category_name_english text NOT NULL
);
