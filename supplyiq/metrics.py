"""Shared business populations for local, API, export, and SQL consumers."""

from datetime import timedelta

import pandas as pd
from sqlalchemy import text

from .core import ROOT, engine, query

DEFINITIONS = {
    'analytics_orders': ROOT / 'sql' / 'metric_orders.sql',
    'analytics_seller_orders': ROOT / 'sql' / 'metric_seller_orders.sql',
}


def render_order_policy(sql):
    policy = (ROOT / 'sql' / 'order_policy.sql').read_text()
    sections = dict(section.split('\n', 1) for section in policy.split('-- ')[1:])
    for name, expression in sections.items():
        sql = sql.replace('{{' + name + '}}', expression.strip())
    return sql


def metric_query(statement, params=None, *, sellers=False):
    definitions = DEFINITIONS if sellers else {'analytics_orders': DEFINITIONS['analytics_orders']}
    ctes = ', '.join(f'{name} AS ({render_order_policy(path.read_text())})' for name, path in definitions.items())
    return query(f'WITH {ctes} {statement}', params)


def _install_views(connection):
    for name, path in reversed(list(DEFINITIONS.items())):
        connection.execute(text(f'DROP VIEW IF EXISTS {name}'))
    for name, path in DEFINITIONS.items():
        connection.execute(text(f'CREATE VIEW {name} AS {render_order_policy(path.read_text())}'))


def install_views():
    """Opt-in additive SQL views for use from a database client."""
    from .core import _lock_snapshot
    with engine().begin() as connection:
        _lock_snapshot(connection)
        _install_views(connection)


def _scope(regions, dates):
    params = {f'region{index}': region for index, region in enumerate(regions or ())}
    placeholders = ', '.join(f':{key}' for key in params)
    clause = f'o.region IN ({placeholders})' if params else ('1 = 1' if regions is None else '1 = 0')
    if len(dates) == 2:
        start = pd.Timestamp(dates[0])
        end = pd.Timestamp(dates[1] + timedelta(days=1))
        if engine().dialect.name == 'sqlite':
            params.update(start=start.date().isoformat(), end=end.date().isoformat())
        else:
            params.update(start=start.to_pydatetime(), end=end.to_pydatetime())
        clause += ' AND o.purchase_date >= :start AND o.purchase_date < :end'
    return clause, params


def seller_performance(regions, dates):
    clause, params = _scope(regions, dates)
    return metric_query(f"""
        SELECT seller_id, COUNT(*) AS eligible_orders, AVG(1.0 - is_on_time) * 100 AS late_pct
        FROM analytics_seller_orders AS o
        WHERE {clause}
        GROUP BY seller_id
        HAVING COUNT(*) >= MAX(minimum_eligible_orders)
        ORDER BY late_pct DESC, seller_id
    """, params, sellers=True)


def category_performance(regions, dates):
    clause, params = _scope(regions, dates)
    return metric_query(f"""
        SELECT p.category, SUM(i.price) AS gmv, SUM(i.freight) AS freight
        FROM order_items AS i
        JOIN products AS p ON p.product_id = i.product_id
        JOIN analytics_orders AS o ON o.order_id = i.order_id
        WHERE o.commerce_eligible = 1 AND {clause}
        GROUP BY p.category ORDER BY gmv DESC, p.category
    """, params)


def export_orders(frame, *, public=False):
    columns = ['purchase_date', 'region', 'status', 'eligible_gmv', 'eligible_freight', 'is_on_time']
    if public:
        return (frame.assign(purchase_date=frame.purchase_date.dt.normalize())
                .groupby(['purchase_date', 'region', 'status'], dropna=False)
                .agg(orders=('order_id', 'size'), gmv=('eligible_gmv', 'sum'),
                     freight=('eligible_freight', 'sum'), eligible_deliveries=('is_on_time', 'count'),
                     on_time_deliveries=('is_on_time', 'sum')).reset_index())
    return (frame[['order_id', *columns, 'delivery_days', 'item_count', 'source']]
            .rename(columns={'eligible_gmv': 'gmv', 'eligible_freight': 'freight'}))
