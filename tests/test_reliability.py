import os
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from api import metrics as api_metrics, sellers as api_sellers
from supplyiq import core
from supplyiq.metrics import category_performance, export_orders, install_views, seller_performance


@pytest.fixture(params=['sqlite', 'postgresql'])
def database(request, tmp_path, monkeypatch):
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'local')
    if request.param == 'sqlite':
        target = f'sqlite:///{tmp_path}/demo.db'
        monkeypatch.setenv('DATABASE_URL', target)
        yield target
        return
    url = os.getenv('SUPPLYIQ_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('Set SUPPLYIQ_TEST_POSTGRES_URL to an isolated PostgreSQL test database')
    parsed = make_url(url)
    if not parsed.database or not parsed.database.startswith('supplyiq_demo_test'):
        pytest.fail('PostgreSQL test database name must start with supplyiq_demo_test')
    admin = create_engine(parsed, hide_parameters=True)
    schema = 'snapshot_test_' + uuid4().hex
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA {schema}'))
    target = parsed.update_query_dict({'options': f'-csearch_path={schema}'}).render_as_string(hide_password=False)
    monkeypatch.setenv('DATABASE_URL', target)
    try:
        yield target
    finally:
        core.engine(target).dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA {schema} CASCADE'))
        admin.dispose()


@pytest.fixture
def mixed_orders(monkeypatch):
    orders, items, products = core.sample(24)
    orders['region'] = 'SP'
    orders['estimated_date'] = orders.purchase_date + timedelta(days=5)
    orders['delivered_date'] = orders.estimated_date
    orders.loc[0, 'delivered_date'] += timedelta(days=1)
    orders.loc[20, 'delivered_date'] = pd.NaT
    orders.loc[21, 'status'] = 'canceled'
    orders.loc[22, 'status'] = 'unavailable'
    orders.loc[23, 'status'] = 'shipped'
    items['seller_id'] = 'main'
    items[['price', 'freight']] = [10.0, 2.0]
    extra = items.iloc[[0, 0]].copy()
    extra['item_id'] = [2, 3]
    extra['seller_id'] = ['main', 'secondary']
    items = pd.concat([items, extra], ignore_index=True)
    monkeypatch.setattr(core, 'sample', lambda: (orders.copy(), items.copy(), products.copy()))
    return orders, items, products


def test_shared_metrics(database, mixed_orders):
    assert all(core.load(demo=True, target=database).values())
    install_views()
    assert all(core.load(demo=True, target=database).values())
    frame = core.orders()
    kpis = core.kpis(frame)
    assert kpis == api_metrics()
    assert kpis['orders'] == 24
    assert kpis['gmv'] == 240
    assert kpis['freight'] == 48
    assert kpis['on_time_pct'] == 95
    dates = (frame.purchase_date.min().date(), frame.purchase_date.max().date())
    sellers = seller_performance(['SP'], dates)
    assert sellers.seller_id.tolist() == ['main']
    assert sellers.eligible_orders.tolist() == [20]
    assert sellers.late_pct.iloc[0] == pytest.approx(5)
    assert api_sellers(region=["SP"], start=dates[0], end=dates[1]) == sellers.to_dict("records")
    assert api_metrics(region=["RJ"])["orders"] == 0
    assert seller_performance(['RJ'], dates).empty
    assert category_performance(['SP'], dates).gmv.sum() == kpis['gmv']
    latest = frame.purchase_date.max().date()
    assert category_performance(['SP'], (latest, latest)).gmv.sum() == frame.loc[
        frame.purchase_date.dt.date.eq(latest), 'eligible_gmv'].sum()
    local = export_orders(frame)
    public = export_orders(frame, public=True)
    assert 'customer_id' not in local and 'order_id' not in public
    assert public.purchase_date.eq(public.purchase_date.dt.normalize()).all()
    assert local.gmv.sum() == public.gmv.sum() == kpis['gmv']
    assert public.on_time_deliveries.sum() == 19
    assert public.eligible_deliveries.sum() == 20
    statements = (core.ROOT / 'sql' / 'analysis.sql').read_text().split(';')
    results = [core.query(statement) for statement in statements if statement.strip()]
    assert results[0].gmv.sum() == kpis['gmv']
    assert results[1].eligible_deliveries.sum() == 20
    assert results[2].eligible_orders.tolist() == [20]
    assert results[2].late_pct.iloc[0] == pytest.approx(5)
    assert results[3].gmv.sum() == kpis['gmv']


def test_invalid_reload_is_audited(database, mixed_orders, monkeypatch):
    core.load(demo=True, target=database)
    original = core.orders()
    orders, items, products = mixed_orders
    items.loc[0, 'product_id'] = 'missing'
    with pytest.raises(ValueError, match='item_product_fk'):
        core.load(demo=True, target=database)
    pd.testing.assert_frame_equal(original, core.orders())
    attempts = core.query('SELECT succeeded, detail FROM ingestion_attempts ORDER BY started_at')
    assert attempts.succeeded.astype(bool).tolist() == [True, False]
    assert 'data validation' in attempts.detail.iloc[-1]

    # An error after table replacement must roll back DDL and data on both engines.
    original_to_sql = pd.DataFrame.to_sql

    def fail_on_quality(frame, name, *args, **kwargs):
        if name == 'quality_checks':
            raise RuntimeError('simulated publication failure')
        return original_to_sql(frame, name, *args, **kwargs)

    items.loc[0, 'product_id'] = products.product_id.iloc[0]
    monkeypatch.setattr(pd.DataFrame, 'to_sql', fail_on_quality)
    with pytest.raises(RuntimeError, match='publication failure'):
        core.load(demo=True, target=database)
    pd.testing.assert_frame_equal(original, core.orders())


def test_source_mismatch_and_explicit_demo(database, monkeypatch):
    with pytest.raises(ValueError, match='explicit synthetic'):
        core.load()
    with pytest.raises(ValueError, match='separate SQLite'):
        core.load(demo=True, target=core.HISTORICAL_URL)
    monkeypatch.setattr(core, 'olist', lambda _: core.sample(30))
    core.load('fixture', target=database)
    with pytest.raises(ValueError, match='different data source'):
        core.load(demo=True, target=database)
    assert core.orders().source.unique().tolist() == ['historical Olist']
    assert len(core.orders()) == 30


def test_public_read_only(tmp_path, monkeypatch):
    path = tmp_path / 'demo.db'
    target = f'sqlite:///{path}'
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'local')
    core.load(demo=True, target=target)
    monkeypatch.setattr(core, 'DEMO_DB', path)
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'public')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://ignored/supplyiq')
    assert len(core.orders()) == 5000
    with pytest.raises(ValueError, match='read-only'):
        core.load(demo=True, target=target)
    with pytest.raises(Exception, match='readonly database'):
        with core.engine().begin() as connection:
            connection.execute(text('DELETE FROM orders'))


def test_invalid_source_inputs(tmp_path):
    orders, items, products = core.sample(2)
    assert not core.validate(orders.iloc[:0], items.iloc[:0], products.iloc[:0])['nonempty']
    orders.loc[0, 'delivered_date'] = orders.purchase_date.iloc[0] - timedelta(days=1)
    assert not core.validate(orders, items, products)['delivery_date_order']

    def csv(name, contents):
        Path(tmp_path, f'olist_{name}_dataset.csv').write_text(contents)

    csv('orders', 'order_id,customer_id,order_purchase_timestamp,order_estimated_delivery_date,order_delivered_customer_date,order_status\n'
                  'o,c,invalid,2018-01-03 00:00:00,,shipped\n')
    csv('customers', 'customer_id,customer_unique_id,customer_state\nother,unique,SP\n')
    with pytest.raises(ValueError, match='missing customers'):
        core.olist(tmp_path)
    csv('customers', 'customer_id,customer_unique_id,customer_state\nc,unique,SP\n')
    csv('order_reviews', 'order_id,review_score\no,5\n')
    with pytest.raises(ValueError, match='Invalid source timestamp in purchase_date'):
        core.olist(tmp_path)


def test_missing_snapshot_read_does_not_create_database(tmp_path, monkeypatch):
    from sqlalchemy.exc import OperationalError

    path = tmp_path / 'missing.db'
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'local')
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{path}')
    with pytest.raises(OperationalError):
        core.orders()
    assert not path.exists()
