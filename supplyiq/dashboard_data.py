"""Read-only, scoped datasets for dashboard charts and exports."""

from datetime import timedelta
from hashlib import sha256

import pandas as pd
import streamlit as st

from .core import delay_model, engine, forecast, profile, query
from .metrics import _scope, metric_query
from .warehouse import warehouse_ready


def snapshot():
    runs = query('SELECT MAX(loaded_at) AS loaded_at FROM pipeline_runs')
    loaded_at = str(runs.loaded_at.iloc[0])
    database = engine().url.render_as_string(hide_password=False)
    token = sha256(f'{profile()}|{database}|{loaded_at}'.encode()).hexdigest()
    sources, regions, bounds = snapshot_metadata(token)
    if profile() == 'public' and sources != ('synthetic demo',):
        raise ValueError('The public profile requires a synthetic snapshot')
    warehouse = warehouse_ready()
    if warehouse:
        version = query('SELECT MAX(run_id) AS run_id FROM analytics.warehouse_runs WHERE succeeded').run_id.iloc[0]
        token = sha256(f'{token}|{version}'.encode()).hexdigest()
    return token, sources, regions, bounds, loaded_at, warehouse


@st.cache_data(ttl=180, max_entries=16, show_spinner=False)
def snapshot_metadata(token):
    sources = metric_query("""
        SELECT source,MIN(purchase_date) AS first_day,MAX(purchase_date) AS last_day
        FROM analytics_orders GROUP BY source ORDER BY source
    """)
    if sources.empty:
        return (), (), ()
    regions = query('SELECT DISTINCT region FROM orders WHERE region IS NOT NULL ORDER BY region')
    bounds = (pd.Timestamp(sources.first_day.min()).date(), pd.Timestamp(sources.last_day.max()).date())
    return tuple(sources.source), tuple(regions.region), bounds


@st.cache_data(ttl=180, max_entries=96, show_spinner=False)
def scoped_query(token, statement, regions, dates, *, warehouse=False, sellers=False):
    clause, params = _scope(regions, dates)
    sql = statement.replace('{scope}', clause)
    return query(sql, params) if warehouse else metric_query(sql, params, sellers=sellers)


@st.cache_data(ttl=180, max_entries=96, show_spinner=False)
def daily_metrics(token, regions, dates):
    frame = scoped_query(token, """
        SELECT CAST(SUBSTR(CAST(o.purchase_date AS TEXT),1,10) AS TEXT) AS day,
            COUNT(*) AS orders, SUM(o.commerce_eligible) AS commerce_orders,
            SUM(o.eligible_gmv) AS gmv, SUM(o.eligible_freight) AS freight,
            COUNT(o.is_on_time) AS eligible_deliveries, COALESCE(SUM(o.is_on_time),0) AS on_time,
            COUNT(CASE WHEN o.is_on_time IS NOT NULL THEN o.delivery_days END) AS duration_count,
            COALESCE(SUM(CASE WHEN o.is_on_time IS NOT NULL THEN o.delivery_days END),0) AS duration_sum
        FROM analytics_orders o WHERE {scope} GROUP BY 1 ORDER BY 1
    """, regions, dates)
    frame['day'] = pd.to_datetime(frame.day)
    return frame


def summarize(daily):
    values = daily.drop(columns='day').sum()
    def ratio(numerator, denominator):
        return float(values[numerator] / values[denominator]) if values[denominator] else None
    timely = ratio('on_time', 'eligible_deliveries')
    return {
        'orders': int(values.orders), 'gmv': float(values.gmv), 'freight': float(values.freight),
        'aov': ratio('gmv', 'commerce_orders'), 'on_time_pct': 100 * timely if timely is not None else None,
        'delivery_days': ratio('duration_sum', 'duration_count'),
        'eligible_deliveries': int(values.eligible_deliveries), 'on_time': int(values.on_time),
    }


def comparison_period(dates, bounds):
    start, end = map(pd.Timestamp, dates)
    if not start.is_month_start or not end.is_month_end:
        return None
    months = (end.year - start.year) * 12 + end.month - start.month + 1
    previous_start = (start - pd.DateOffset(months=months)).date()
    previous_end = start.date() - timedelta(days=1)
    return (previous_start, previous_end) if previous_start >= bounds[0] and end.date() <= bounds[1] else None


def sufficient_coverage(daily, dates):
    all_days = pd.date_range(*dates, freq='D').to_series().groupby(lambda d: d.to_period('M')).size()
    active = daily.groupby(daily.day.dt.to_period('M')).size().reindex(all_days.index, fill_value=0)
    return bool((active >= 0.8 * all_days).all())


REGIONAL = """
    SELECT o.region, COUNT(*) AS orders, SUM(o.eligible_gmv) AS gmv,
      SUM(o.eligible_freight) AS freight, COUNT(o.is_on_time) AS eligible_deliveries,
      100.0*AVG(o.is_on_time) AS on_time_pct,
      AVG(CASE WHEN o.is_on_time IS NOT NULL THEN o.delivery_days END) AS delivery_days
    FROM analytics_orders o WHERE {scope} GROUP BY 1 ORDER BY 2 DESC
"""
CATEGORIES = """
    SELECT p.category, SUM(i.price) AS gmv, SUM(i.freight) AS freight, COUNT(*) AS units
    FROM order_items i JOIN products p ON p.product_id=i.product_id
    JOIN analytics_orders o ON o.order_id=i.order_id
    WHERE o.commerce_eligible=1 AND {scope} GROUP BY 1 ORDER BY 2 DESC,1
"""
CATEGORY_TRENDS = """
    SELECT SUBSTR(CAST(o.purchase_date AS TEXT),1,7) AS month, p.category, COUNT(*) AS units
    FROM order_items i JOIN products p ON p.product_id=i.product_id
    JOIN analytics_orders o ON o.order_id=i.order_id
    WHERE o.commerce_eligible=1 AND {scope} GROUP BY 1,2 ORDER BY 1,2
"""
PRODUCTS = """
    SELECT i.product_id, SUM(i.price) AS gmv FROM order_items i
    JOIN analytics_orders o ON o.order_id=i.order_id WHERE o.commerce_eligible=1 AND {scope}
    GROUP BY 1 ORDER BY 2 DESC,1
"""
SELLERS = """
    SELECT seller_id, COUNT(*) AS eligible_orders, 100.0*AVG(is_on_time) AS on_time_pct,
        100.0*AVG(1.0-is_on_time) AS late_pct
    FROM analytics_seller_orders o WHERE {scope} GROUP BY 1
    HAVING COUNT(*) >= MAX(minimum_eligible_orders) ORDER BY on_time_pct DESC,eligible_orders DESC,seller_id
"""
RATINGS = """
    SELECT purchase_date, status, late, review_score, is_on_time
    FROM analytics_orders o WHERE {scope}
      AND is_on_time IS NOT NULL AND review_score IS NOT NULL
"""
EXPORT = """
    SELECT SUBSTR(CAST(o.purchase_date AS TEXT),1,10) AS purchase_date, region, status,
      COUNT(*) AS orders, SUM(eligible_gmv) AS gmv, SUM(eligible_freight) AS freight,
      COUNT(is_on_time) AS eligible_deliveries, COALESCE(SUM(is_on_time),0) AS on_time_deliveries
    FROM analytics_orders o WHERE {scope} GROUP BY 1,2,3 ORDER BY 1,2,3
"""
ORDER_EXPORT = """
    SELECT order_id,purchase_date,region,status,eligible_gmv AS gmv,eligible_freight AS freight,
      is_on_time,delivery_days,item_count,source
    FROM analytics_orders o WHERE {scope} ORDER BY purchase_date,order_id
"""


@st.cache_data(ttl=3600, max_entries=4, show_spinner=False)
def evaluate_baselines(token):
    sql = """
        SELECT order_id,purchase_date,region,gmv,freight,item_count,status,late
        FROM analytics_orders
    """
    if profile() == 'public':
        sql += " WHERE source = 'synthetic demo'"
    frame = metric_query(sql)
    frame['purchase_date'] = pd.to_datetime(frame.purchase_date, format='mixed')
    results = {}
    for key, function in (('delay', delay_model), ('forecast', forecast)):
        try:
            results[key] = function(frame)
        except ValueError as error:
            results[key] = str(error)
    if profile() == 'public' and not isinstance(results['delay'], str):
        scores, _ = results['delay']
        results['delay'] = scores, None
    return results


REGION_COORDS = """
    SELECT state AS region, AVG(latitude) AS latitude, AVG(longitude) AS longitude
    FROM analytics.dim_geography WHERE coordinate_samples>0 GROUP BY 1
"""
LANES = """
    WITH shipments AS (
      SELECT *,destination_state AS region FROM analytics.seller_shipments
    )
    SELECT origin_state,destination_state,COUNT(*) AS seller_orders,
      COUNT(straight_line_km) AS mapped,AVG(straight_line_km) AS straight_line_km,
      SUM(seller_freight) AS freight,100.0*AVG(is_on_time) AS on_time_pct,
      COUNT(is_on_time) AS eligible_deliveries
    FROM shipments o WHERE commerce_eligible AND {scope}
    GROUP BY 1,2 ORDER BY 3 DESC,1,2
"""
DISTANCE = """
    WITH shipments AS (
      SELECT *,destination_state AS region FROM analytics.seller_shipments
    )
    SELECT FLOOR(straight_line_km/100)*100 AS km_band, COUNT(*) AS seller_orders,
      AVG(seller_freight) AS average_freight,
      AVG(CASE WHEN is_on_time IS NOT NULL THEN delivery_days END) AS average_delivery_days,
      COUNT(is_on_time) AS eligible_deliveries
    FROM shipments o WHERE commerce_eligible AND straight_line_km IS NOT NULL AND {scope}
    GROUP BY 1 ORDER BY 1
"""
DELIVERY_DETAIL = """
    SELECT o.region, percentile_cont(0.5) WITHIN GROUP (ORDER BY o.delivery_days) AS median_days,
      percentile_cont(0.9) WITHIN GROUP (ORDER BY o.delivery_days) AS p90_days,
      COUNT(*) FILTER (WHERE o.days_late BETWEEN 1 AND 3) AS "1–3 days",
      COUNT(*) FILTER (WHERE o.days_late BETWEEN 4 AND 7) AS "4–7 days",
      COUNT(*) FILTER (WHERE o.days_late>=8) AS "8+ days"
    FROM analytics.order_metrics o WHERE o.is_on_time IS NOT NULL AND {scope}
    GROUP BY 1 ORDER BY 1
"""
FULFILLMENT = """
    WITH orders AS (
      SELECT d.*,g.state AS region FROM analytics.order_delivery d
      JOIN analytics.fact_orders f USING (order_id)
      JOIN analytics.dim_customer c USING (customer_key)
      JOIN analytics.dim_geography g USING (geography_id)
    ), segments AS (
      SELECT leg,extract(epoch FROM end_at-start_at)/3600 AS hours
      FROM orders o CROSS JOIN LATERAL (VALUES
        ('Purchase to approval',o.purchased_at,o.approved_at),
        ('Approval to carrier',o.approved_at,o.carrier_at),
        ('Carrier to delivery',o.carrier_at,o.delivered_at)
      ) AS steps(leg,start_at,end_at)
      WHERE o.status='delivered' AND {scope}
    )
    SELECT leg,COUNT(*) FILTER (WHERE hours>=0) AS valid_segments,
      COUNT(*) FILTER (WHERE hours<0) AS reversed_segments,
      percentile_cont(0.5) WITHIN GROUP (ORDER BY hours) FILTER (WHERE hours>=0) AS median_hours,
      percentile_cont(0.9) WITHIN GROUP (ORDER BY hours) FILTER (WHERE hours>=0) AS p90_hours
    FROM segments GROUP BY 1
"""
DELIVERY_HISTOGRAM = """
    SELECT CAST(o.delivery_days AS INTEGER) AS days, COUNT(*) AS deliveries
    FROM analytics_orders o WHERE o.is_on_time IS NOT NULL AND o.delivery_days IS NOT NULL AND {scope}
    GROUP BY 1 ORDER BY 1
"""
CUSTOMER_DISTRIBUTION = """
    WITH customers AS (
      SELECT customer_unique_id,COUNT(*) AS frequency,SUM(o.gmv) AS gmv,MAX(o.purchase_date) AS last_purchase
      FROM analytics.order_metrics o JOIN analytics.dim_customer c USING (customer_key)
      WHERE o.commerce_eligible AND {scope} GROUP BY 1
    ), dated AS MATERIALIZED (
      SELECT *,MAX(last_purchase) OVER ()-last_purchase AS recency FROM customers
    ), thresholds AS MATERIALIZED (
      SELECT percentile_disc(.25) WITHIN GROUP (ORDER BY recency) AS recent,
        percentile_disc(.75) WITHIN GROUP (ORDER BY recency) AS lapse,
        percentile_disc(.75) WITHIN GROUP (ORDER BY gmv) AS high_value FROM dated
    )
    SELECT CASE WHEN frequency>=2 AND recency<=recent AND gmv>=high_value THEN 'High-value repeat'
      WHEN frequency>=2 AND recency>lapse THEN 'Lapsed repeat'
      WHEN frequency>=2 THEN 'Other repeat'
      WHEN recency<=recent THEN 'Recent single-order' ELSE 'Other single-order' END AS segment,
      WIDTH_BUCKET(gmv,ARRAY[0,50,100,200,500,1000,2000]) AS spending_band,
      COUNT(*) AS customers,COUNT(*) FILTER (WHERE frequency>1) AS repeat_customers,
      SUM(gmv) AS gmv,SUM(frequency) AS commerce_orders
    FROM dated CROSS JOIN thresholds GROUP BY 1,2 ORDER BY 1,2
"""
CUSTOMER_REGIONS = """
    SELECT o.region,COUNT(DISTINCT c.customer_unique_id) AS customers
    FROM analytics.order_metrics o JOIN analytics.dim_customer c USING (customer_key)
    WHERE o.commerce_eligible AND {scope} GROUP BY 1 ORDER BY 2 DESC
"""
SATISFACTION = """
    SELECT SUBSTR(CAST(o.purchase_date AS TEXT),1,7) AS month,COUNT(*) AS orders,
      COUNT(r.review_score) AS reviewed_orders,AVG(r.review_score) AS review_score
    FROM analytics.order_metrics o LEFT JOIN analytics.order_reviews r USING (order_id)
    WHERE {scope} GROUP BY 1 ORDER BY 1
"""
PAYMENT_TRENDS = """
    SELECT SUBSTR(CAST(o.purchase_date AS TEXT),1,7) AS month,p.payment_type,
      COUNT(*) AS records,SUM(p.amount) AS payment_amount
    FROM analytics.fact_payments p JOIN analytics.order_metrics o USING (order_id)
    WHERE {scope} GROUP BY 1,2 ORDER BY 1,2
"""
