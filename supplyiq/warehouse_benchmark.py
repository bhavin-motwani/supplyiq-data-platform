"""Reproduce the isolated PostgreSQL before/after index benchmark."""

import json
import re
from statistics import median

from sqlalchemy import text

from .warehouse import SQL_DIR, _require_postgres, _run_sql

QUERIES = {
    'recent canceled orders': """
        SELECT count(*) FROM analytics.fact_orders
        WHERE status='canceled' AND purchase_date BETWEEN DATE '2018-06-01' AND DATE '2018-08-31'
    """,
    'debit payment summary': """
        SELECT count(DISTINCT order_id),sum(amount),avg(installments)
        FROM analytics.fact_payments WHERE payment_type='debit_card'
    """,
    'customer geography lookup': """
        SELECT count(*) FROM analytics.dim_customer
        WHERE geography_id='RJ:22790'
    """,
    'customer order history': """
        SELECT purchase_date FROM analytics.fact_orders
        WHERE customer_key=(SELECT min(customer_key) FROM analytics.dim_customer)
        ORDER BY purchase_date
    """,
}


def _measure(connection):
    results = {}
    for name, sql in QUERIES.items():
        plans = [connection.scalar(text('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + sql))[0]
                 for _ in range(9)][2:]
        last = plans[-1]['Plan']
        results[name] = {
            'execution_median_ms': median(plan['Execution Time'] for plan in plans),
            'planning_median_ms': median(plan['Planning Time'] for plan in plans),
            'shared_blocks': last.get('Shared Hit Blocks', 0) + last.get('Shared Read Blocks', 0),
            'plan': last,
        }
    return results


def benchmark():
    database = _require_postgres()
    if not (database.url.database or '').startswith('supplyiq_warehouse_'):
        raise ValueError('Benchmark only on a dedicated supplyiq_warehouse_* database')
    with database.connect() as connection:
        with connection.begin():
            names = re.findall(r'CREATE INDEX IF NOT EXISTS (\w+)', (SQL_DIR / 'indexes.sql').read_text())
            for name in names:
                connection.execute(text(f'DROP INDEX IF EXISTS analytics.{name}'))
            before = _measure(connection)
            _run_sql(connection, 'indexes.sql')
            after = _measure(connection)
            connection.rollback()
    return {'before': before, 'after': after}


if __name__ == '__main__':
    print(json.dumps(benchmark(), indent=2))
