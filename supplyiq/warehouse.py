"""Transactional PostgreSQL warehouse ingestion and read models."""

import csv
import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path

from psycopg import sql
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from .core import ROOT, _lock_snapshot, engine, profile, query
from .metrics import render_order_policy

SQL_DIR = ROOT / 'sql' / 'warehouse'
SOURCES = {
    'customers': 'olist_customers_dataset.csv',
    'geolocation': 'olist_geolocation_dataset.csv',
    'order_items': 'olist_order_items_dataset.csv',
    'payments': 'olist_order_payments_dataset.csv',
    'reviews': 'olist_order_reviews_dataset.csv',
    'orders': 'olist_orders_dataset.csv',
    'products': 'olist_products_dataset.csv',
    'sellers': 'olist_sellers_dataset.csv',
    'category_translation': 'product_category_name_translation.csv',
}
TABLES = {
    'fact_orders': 'orders', 'fact_order_items': 'order_items', 'fact_payments': 'payments',
    'fact_deliveries': 'orders', 'fact_reviews': 'reviews', 'dim_customer': 'customers',
    'dim_product': 'products', 'dim_seller': 'sellers', 'dim_date': None,
    'dim_geography': None, 'dim_order_status': None, 'dim_payment_type': None,
}


class WarehouseValidationError(ValueError):
    pass


def _run_sql(connection, filename):
    statement = render_order_policy((SQL_DIR / filename).read_text())
    with connection.connection.driver_connection.cursor() as cursor:
        cursor.execute(statement, prepare=False)


def _require_postgres():
    if profile() != 'local' or engine().dialect.name != 'postgresql':
        raise ValueError('Warehouse administration requires the local PostgreSQL profile')
    return engine()


def _copy_file(connection, table, path):
    columns = tuple(connection.execute(text("""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema='staging' AND table_name=:table ORDER BY ordinal_position
    """), {'table': table}).scalars())
    with path.open(encoding='utf-8-sig', newline='') as source:
        records = csv.reader(source, strict=True)
        if tuple(next(records, ())) != columns:
            raise WarehouseValidationError(f'Unexpected CSV header: {table}')
        source_rows = sum(1 for _ in records)
    if not source_rows:
        raise WarehouseValidationError(f'Empty source: {table}')
    digest = hashlib.sha256()
    copy_sql = sql.SQL('COPY {}.{} FROM STDIN WITH (FORMAT CSV, HEADER TRUE)').format(
        sql.Identifier('staging'), sql.Identifier(table),
    )
    with path.open('rb') as source, connection.connection.driver_connection.cursor() as cursor:
        with cursor.copy(copy_sql) as copy:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
                copy.write(chunk)
        copied = cursor.rowcount
    return source_rows, copied, digest.hexdigest()


def _legacy_snapshot(connection):
    if not connection.scalar(text("SELECT to_regclass('public.order_metrics') IS NOT NULL")):
        return None
    sources = set(connection.execute(text('SELECT DISTINCT source FROM public.orders')).scalars())
    if sources != {'historical Olist'}:
        raise WarehouseValidationError('The existing application snapshot must be historical Olist')
    mismatch = connection.scalar(text("""
        SELECT count(*) FROM public.order_metrics l
        FULL JOIN analytics.order_metrics w USING (order_id)
        WHERE l.order_id IS NULL OR w.order_id IS NULL
          OR l.status IS DISTINCT FROM w.status OR l.region IS DISTINCT FROM w.region
          OR l.purchase_date::date IS DISTINCT FROM w.purchase_date
          OR round((CASE WHEN w.commerce_eligible THEN l.gmv ELSE 0 END)::numeric,2) IS DISTINCT FROM w.gmv
          OR round((CASE WHEN w.commerce_eligible THEN l.freight ELSE 0 END)::numeric,2) IS DISTINCT FROM w.freight
          OR (CASE WHEN l.status = 'delivered' AND l.late IN (0,1) THEN 1-l.late END)
             IS DISTINCT FROM w.is_on_time
    """))
    if mismatch:
        raise WarehouseValidationError('Warehouse differs from the existing application snapshot')
    return connection.scalar(text('SELECT max(loaded_at)::text FROM public.pipeline_runs'))


def _record_run(connection, started, succeeded, stage, detail, legacy_snapshot=None):
    connection.execute(text("""
        INSERT INTO analytics.warehouse_runs (started_at,succeeded,stage,detail,legacy_snapshot)
        VALUES (:started,:succeeded,:stage,:detail,:legacy_snapshot)
    """), dict(started=started, succeeded=succeeded, stage=stage, detail=detail,
               legacy_snapshot=legacy_snapshot))


def load_warehouse(source_dir):
    """Publish warehouse tables atomically without writing to the app's public schema."""
    database = _require_postgres()
    source_dir = Path(source_dir)
    started = datetime.now(timezone.utc)
    stage = 'warehouse schema'
    try:
        with database.begin() as connection:
            _lock_snapshot(connection)
            _run_sql(connection, 'staging.sql')
            _run_sql(connection, 'schema.sql')
            tables = [f'staging.{name}' for name in SOURCES] + [f'analytics.{name}' for name in TABLES]
            connection.execute(text('TRUNCATE ' + ', '.join(tables)))
            stage = 'source copy'
            quality = []
            source_counts = {}
            for table, filename in SOURCES.items():
                count, copied, checksum = _copy_file(connection, table, source_dir / filename)
                source_counts[table] = count
                staged = connection.scalar(text(f'SELECT count(*) FROM staging.{table}'))
                quality.append((f'source_to_staging_{table}', count == copied == staged, str(staged), str(count)))
                quality.append((f'sha256_{table}', True, checksum, 'source fingerprint'))

            stage = 'source validation'
            quality.extend(connection.execute(text((SQL_DIR / 'source_checks.sql').read_text())).all())
            failed = [name for name, passed, _, _ in quality if not passed]
            if failed:
                raise WarehouseValidationError(', '.join(failed))

            stage = 'dimensional load'
            _run_sql(connection, 'populate.sql')
            _run_sql(connection, 'views.sql')
            stage = 'reconciliation'
            counts = {}
            for table, source in TABLES.items():
                counts[table] = count = connection.scalar(text(f'SELECT count(*) FROM analytics.{table}'))
                expected = source_counts[source] if source else count
                quality.append((f'grain_count_{table}', count == expected and count > 0, str(count), str(expected)))
            quality.extend(connection.execute(text((SQL_DIR / 'checks.sql').read_text())).all())
            legacy_snapshot = _legacy_snapshot(connection)
            if legacy_snapshot:
                quality.append(('legacy_application_parity', True, '0', '0'))

            failed = [name for name, passed, _, _ in quality if not passed]
            if failed:
                raise WarehouseValidationError(', '.join(failed))
            connection.execute(text('DELETE FROM analytics.warehouse_quality'))
            connection.execute(text("""
                INSERT INTO analytics.warehouse_quality (check_name,passed,observed,expected)
                VALUES (:name,:passed,:observed,:expected)
            """), [dict(name=name, passed=passed, observed=observed, expected=expected)
                   for name, passed, observed, expected in quality])
            _run_sql(connection, 'indexes.sql')
            for table in TABLES:
                connection.execute(text(f'ANALYZE analytics.{table}'))
            _record_run(connection, started, True, 'published', 'Reconciled warehouse snapshot', legacy_snapshot)
    except Exception as error:
        try:
            with database.begin() as connection:
                _lock_snapshot(connection)
                _run_sql(connection, 'schema.sql')
                _record_run(connection, started, False, stage, type(error).__name__)
        except Exception:
            logging.getLogger(__name__).error('Could not record warehouse ingestion failure')
        raise
    return {'sources': source_counts, 'warehouse': counts, 'checks': len(quality)}


def warehouse_ready():
    if profile() != 'local' or engine().dialect.name != 'postgresql':
        return False
    try:
        available = query("""
            SELECT to_regclass('analytics.order_metrics') IS NOT NULL
               AND to_regclass('analytics.warehouse_runs') IS NOT NULL
               AND to_regclass('public.pipeline_runs') IS NOT NULL AS ready
        """)
        if not available.ready.iloc[0]:
            return False
        return bool(query("""
            SELECT coalesce((
                SELECT legacy_snapshot = (SELECT max(loaded_at)::text FROM public.pipeline_runs)
                FROM analytics.warehouse_runs WHERE succeeded ORDER BY run_id DESC LIMIT 1
            ),false) AS ready
        """).ready.iloc[0])
    except ProgrammingError as error:
        if getattr(error.orig, 'sqlstate', None) != '42501':
            raise
        return False
