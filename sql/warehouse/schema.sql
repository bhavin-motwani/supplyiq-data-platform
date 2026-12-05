CREATE SCHEMA IF NOT EXISTS analytics;
CREATE TABLE IF NOT EXISTS analytics.dim_geography (
 geography_id text PRIMARY KEY, state text NOT NULL CHECK (state ~ '^[A-Z]{2}$'),
 zip_prefix text NOT NULL CHECK (zip_prefix ~ '^[0-9]{5}$'),
 latitude double precision, longitude double precision, coordinate_samples integer NOT NULL CHECK (coordinate_samples >= 0),
 UNIQUE (state, zip_prefix),
 CHECK (geography_id = state || ':' || zip_prefix),
 CHECK ((coordinate_samples = 0 AND latitude IS NULL AND longitude IS NULL)
     OR (coordinate_samples > 0 AND latitude IS NOT NULL AND longitude IS NOT NULL
         AND latitude BETWEEN -34 AND 6 AND longitude BETWEEN -74 AND -34))
);
CREATE TABLE IF NOT EXISTS analytics.dim_customer (
 customer_key text PRIMARY KEY, customer_unique_id text NOT NULL,
 geography_id text NOT NULL REFERENCES analytics.dim_geography, city text NOT NULL
);
CREATE TABLE IF NOT EXISTS analytics.dim_seller (
 seller_key text PRIMARY KEY, geography_id text NOT NULL REFERENCES analytics.dim_geography, city text NOT NULL
);
CREATE TABLE IF NOT EXISTS analytics.dim_product (
 product_key text PRIMARY KEY, source_category text, category text NOT NULL,
 name_length integer, description_length integer, photos integer, weight_g integer,
 length_cm integer, height_cm integer, width_cm integer
);
CREATE TABLE IF NOT EXISTS analytics.dim_date (
 date_key date PRIMARY KEY, year_number smallint NOT NULL, quarter_number smallint NOT NULL,
 month_number smallint NOT NULL, iso_weekday smallint NOT NULL,
 month_start date NOT NULL, quarter_start date NOT NULL
);
CREATE TABLE IF NOT EXISTS analytics.dim_order_status (status text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS analytics.dim_payment_type (payment_type text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS analytics.fact_orders (
 order_id text PRIMARY KEY,
 customer_key text NOT NULL REFERENCES analytics.dim_customer,
 purchase_date date NOT NULL REFERENCES analytics.dim_date,
 status text NOT NULL REFERENCES analytics.dim_order_status,
 purchased_at timestamp NOT NULL,
 CHECK (purchase_date = purchased_at::date)
);
CREATE TABLE IF NOT EXISTS analytics.fact_order_items (
 order_id text REFERENCES analytics.fact_orders, item_number integer CHECK (item_number > 0),
 product_key text NOT NULL REFERENCES analytics.dim_product,
 seller_key text NOT NULL REFERENCES analytics.dim_seller,
 shipping_limit_at timestamp NOT NULL,
 price numeric(14,2) NOT NULL CHECK (price >= 0),
 freight numeric(14,2) NOT NULL CHECK (freight >= 0),
 PRIMARY KEY (order_id, item_number)
);
CREATE TABLE IF NOT EXISTS analytics.fact_payments (
 order_id text REFERENCES analytics.fact_orders, payment_number integer CHECK (payment_number > 0),
 payment_type text NOT NULL REFERENCES analytics.dim_payment_type,
 installments integer NOT NULL CHECK (installments >= 0),
 amount numeric(14,2) NOT NULL CHECK (amount >= 0),
 PRIMARY KEY (order_id, payment_number)
);
CREATE TABLE IF NOT EXISTS analytics.fact_deliveries (
 order_id text PRIMARY KEY REFERENCES analytics.fact_orders,
 approved_at timestamp, carrier_at timestamp, delivered_at timestamp, estimated_at timestamp NOT NULL
);
CREATE TABLE IF NOT EXISTS analytics.fact_reviews (
 order_id text REFERENCES analytics.fact_orders, review_id text,
 score smallint NOT NULL CHECK (score BETWEEN 1 AND 5),
 created_at timestamp NOT NULL, answered_at timestamp NOT NULL,
 PRIMARY KEY (order_id, review_id)
);
CREATE TABLE IF NOT EXISTS analytics.warehouse_runs (
 run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, started_at timestamptz NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(), succeeded boolean NOT NULL,
 stage text NOT NULL, detail text NOT NULL, legacy_snapshot text
);
CREATE TABLE IF NOT EXISTS analytics.warehouse_quality (
 check_name text PRIMARY KEY, passed boolean NOT NULL, observed text NOT NULL, expected text NOT NULL
);
