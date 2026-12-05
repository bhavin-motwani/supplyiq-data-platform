import csv
import os
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

from supplyiq.core import query
from supplyiq.warehouse import SOURCES, SQL_DIR, load_warehouse, warehouse_ready

# Inputs deliberately include multiple items, payment methods and reviews per order,
# one repeated review ID across orders, and duplicate and invalid geo coordinates.
ROWS = {
    'customers': [
        ['c1', 'buyer', '1000', 'Sao Paulo', 'SP'], ['c2', 'buyer', '20000', 'Rio', 'RJ'],
    ],
    'geolocation': [
        ['1000', -23, -46, 'Sao Paulo', 'SP'], ['1000', -23, -46, 'Sao Paulo', 'SP'],
        ['1000', -25, -46, 'Sao Paulo', 'SP'], ['1000', 99, -46, 'Sao Paulo', 'SP'],
        ['20000', -22, -43, 'Rio', 'RJ'],
    ],
    'order_items': [
        ['o1', 1, 'p', 's1', '2018-01-05', '10.00', '2.00'],
        ['o1', 2, 'p', 's1', '2018-01-05', '20.00', '3.00'],
        ['o1', 3, 'p', 's2', '2018-01-05', '10.00', '1.00'],
        ['o2', 1, 'p', 's1', '2018-02-05', '5.00', '2.00'],
    ],
    'payments': [
        ['o1', 1, 'credit_card', 2, '40.00'],
        ['o1', 2, 'voucher', 0, '6.00'],
        ['o2', 1, 'voucher', 1, '7.00'],
    ],
    'reviews': [
        ['r', 'o1', 4, None, 'example\ntext', '2018-01-07', '2018-01-08'],
        ['r2', 'o1', 2, None, None, '2018-01-07', '2018-01-08'],
        ['r', 'o2', 5, None, None, '2018-02-07', '2018-02-08'],
    ],
    'orders': [
        ['o1', 'c1', 'delivered', '2018-01-01', '2018-01-02', '2018-01-03', '2018-01-06', '2018-01-05'],
        ['o2', 'c2', 'canceled', '2018-02-01', None, None, None, '2018-02-05'],
    ],
    'products': [['p', 'br', 1, 1, 1, 100, 10, 10, 10]],
    'sellers': [['s1', '1000', 'Sao Paulo', 'SP'], ['s2', '20000', 'Rio', 'RJ']],
    'category_translation': [['br', 'translated']],
}

HEADERS = {'customers': ['customer_id',
               'customer_unique_id',
               'customer_zip_code_prefix',
               'customer_city',
               'customer_state'],
 'geolocation': ['geolocation_zip_code_prefix',
                 'geolocation_lat',
                 'geolocation_lng',
                 'geolocation_city',
                 'geolocation_state'],
 'order_items': ['order_id',
                 'order_item_id',
                 'product_id',
                 'seller_id',
                 'shipping_limit_date',
                 'price',
                 'freight_value'],
 'payments': ['order_id', 'payment_sequential', 'payment_type', 'payment_installments', 'payment_value'],
 'reviews': ['review_id',
             'order_id',
             'review_score',
             'review_comment_title',
             'review_comment_message',
             'review_creation_date',
             'review_answer_timestamp'],
 'orders': ['order_id',
            'customer_id',
            'order_status',
            'order_purchase_timestamp',
            'order_approved_at',
            'order_delivered_carrier_date',
            'order_delivered_customer_date',
            'order_estimated_delivery_date'],
 'products': ['product_id',
              'product_category_name',
              'product_name_lenght',
              'product_description_lenght',
              'product_photos_qty',
              'product_weight_g',
              'product_length_cm',
              'product_height_cm',
              'product_width_cm'],
 'sellers': ['seller_id', 'seller_zip_code_prefix', 'seller_city', 'seller_state'],
 'category_translation': ['product_category_name', 'product_category_name_english']}

@pytest.fixture
def warehouse_db(monkeypatch):
    url = os.getenv('SUPPLYIQ_TEST_WAREHOUSE_URL')
    if not url:
        pytest.skip('Set SUPPLYIQ_TEST_WAREHOUSE_URL to an isolated test database')
    database = make_url(url).database or ''
    if not database.startswith(('supplyiq_warehouse_test', 'supplyiq_demo_test')):
        pytest.fail('Warehouse test database name is outside the dedicated test namespace')
    monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'local')


def _sources(directory):
    for table, rows in ROWS.items():
        filename = Path(directory) / SOURCES[table]
        with filename.open('w', encoding='utf-8', newline='') as output:
            writer = csv.writer(output)
            writer.writerow(HEADERS[table])
            writer.writerows(rows)


def test_public_profile_rejects_warehouse_writes(monkeypatch, tmp_path):
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'public')
    assert not warehouse_ready()
    with pytest.raises(ValueError, match='local PostgreSQL profile'):
        load_warehouse(tmp_path)


def test_warehouse_reconciles_and_rolls_back(warehouse_db, tmp_path):
    _sources(tmp_path)
    result = load_warehouse(tmp_path)
    assert result['sources'] == {name: len(rows) for name, rows in ROWS.items()}
    assert result['warehouse']['fact_orders'] == 2
    assert result['warehouse']['fact_order_items'] == 4
    assert result['warehouse']['fact_payments'] == 3
    assert result['warehouse']['fact_reviews'] == 3
    assert result['warehouse']['dim_geography'] == 2
    assert all(query('SELECT passed FROM analytics.warehouse_quality').passed)

    amounts = query('SELECT * FROM analytics.order_metrics ORDER BY order_id')
    assert amounts.gmv.tolist() == [40, 0]
    assert amounts.freight.tolist() == [6, 0]
    assert amounts.payment_amount.tolist() == [46, 7]
    assert query('SELECT difference FROM analytics.payment_reconciliation').difference.tolist() == [0, 0]
    assert query("SELECT review_score FROM analytics.order_reviews WHERE order_id='o1'").iloc[0, 0] == 3
    shipping = query("SELECT * FROM analytics.seller_shipments WHERE order_id='o1' ORDER BY seller_key")
    assert shipping.units.tolist() == [2, 1]
    assert shipping.straight_line_km.iloc[0] == 0
    assert 300 < shipping.straight_line_km.iloc[1] < 450
    geo = query("SELECT * FROM analytics.dim_geography WHERE geography_id='SP:01000'").iloc[0]
    assert (geo.coordinate_samples, geo.latitude) == (2, -24)
    assert query('SELECT count(*) AS n FROM analytics.repeat_customers').n.iloc[0] == 1

    for analysis in sorted((SQL_DIR / 'analyses').glob('*.sql')):
        query(analysis.read_text())
    assert len(list((SQL_DIR / 'analyses').glob('*.sql'))) == 27
    assert load_warehouse(tmp_path)['warehouse'] == result['warehouse']

    item_file = tmp_path / SOURCES['order_items']
    item_file.write_text(item_file.read_text().replace(',p,s1,', ',missing_product,s1,', 1))
    # A dimensional FK failure aborts publication and records an unsuccessful run.
    from psycopg.errors import ForeignKeyViolation
    with pytest.raises(ForeignKeyViolation):
        load_warehouse(tmp_path)
    assert query('SELECT count(*) AS n FROM analytics.fact_order_items').n.iloc[0] == 4
    assert not query('SELECT succeeded FROM analytics.warehouse_runs ORDER BY run_id DESC LIMIT 1').succeeded.iloc[0]
