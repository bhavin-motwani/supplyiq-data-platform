"""Filtered, aggregate-only datasets for the local Streamlit dashboard."""

from .core import query
from .metrics import _scope


def customer_summary(regions, dates):
    clause, params = _scope(regions, dates)
    return query(f"""
        WITH per_customer AS (
         SELECT c.customer_unique_id,count(*) AS orders,sum(o.gmv) AS gmv
         FROM analytics.order_metrics o JOIN analytics.dim_customer c USING (customer_key)
         WHERE o.commerce_eligible AND {clause} GROUP BY 1
        )
        SELECT count(*) AS customers,count(*) FILTER (WHERE orders>1) AS repeat_customers,
          100.0*count(*) FILTER (WHERE orders>1)/nullif(count(*),0) AS repeat_pct,
          sum(gmv)/nullif(sum(orders),0) AS average_order_value
        FROM per_customer
    """, params)


def cohort_retention():
    from .warehouse import SQL_DIR

    return query((SQL_DIR / 'analyses' / '15_cohort_retention.sql').read_text())


def payment_summaries(regions, dates):
    clause, params = _scope(regions, dates)
    methods = query(f"""
        SELECT p.payment_type, p.installments, count(*) AS payment_records,
               count(DISTINCT p.order_id) AS orders, sum(p.amount) AS payment_amount
        FROM analytics.fact_payments p JOIN analytics.order_metrics o USING (order_id)
        WHERE {clause} GROUP BY 1,2 ORDER BY payment_amount DESC
    """, params)
    reconciliation = query(f"""
        SELECT o.status,count(*) AS orders,count(*) FILTER (WHERE r.payment_records=0) AS without_payment,
               sum(r.payment_amount) AS payments,sum(r.item_value+r.freight) AS item_and_freight,
               count(*) FILTER (WHERE abs(r.difference)>0.01) AS differences_over_cent,
               sum(r.difference) AS net_difference
        FROM analytics.order_metrics o JOIN analytics.payment_reconciliation r USING (order_id)
        WHERE {clause} GROUP BY 1 ORDER BY orders DESC
    """, params)
    return methods, reconciliation


def delivery_percentiles(regions, dates):
    clause, params = _scope(regions, dates)
    return query(f"""
        SELECT o.region,count(o.is_on_time) AS eligible_deliveries,
          percentile_cont(0.5) WITHIN GROUP (ORDER BY o.delivery_days) AS median_days,
          percentile_cont(0.9) WITHIN GROUP (ORDER BY o.delivery_days) AS p90_days,
          avg(o.days_late) FILTER (WHERE o.is_on_time=0) AS avg_days_late
        FROM analytics.order_metrics o WHERE o.is_on_time IS NOT NULL AND {clause}
        GROUP BY 1 ORDER BY eligible_deliveries DESC
    """, params)


def geographic_lanes(regions, dates):
    clause, params = _scope(regions, dates)
    return query(f"""
        WITH shipments AS (
         SELECT *,destination_state AS region FROM analytics.seller_shipments
        )
        SELECT origin_state,destination_state,count(*) AS seller_orders,
               count(straight_line_km) AS mapped_seller_orders,avg(straight_line_km) AS avg_straight_line_km,
               avg(seller_freight) AS avg_freight,count(is_on_time) AS eligible_deliveries,
               avg(delivery_days) FILTER (WHERE is_on_time IS NOT NULL) AS avg_delivery_days,
               100.0*avg(is_on_time) AS on_time_pct
        FROM shipments o WHERE commerce_eligible AND {clause}
        GROUP BY 1,2 ORDER BY seller_orders DESC,origin_state,destination_state
    """, params)
