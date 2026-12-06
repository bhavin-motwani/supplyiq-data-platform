import os
from datetime import timedelta
from functools import lru_cache
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from scipy.stats import norm, mannwhitneyu

ROOT = Path(__file__).resolve().parents[1]

DEMO_DB = ROOT / 'data' / 'demo.db'
DEMO_URL = f'sqlite:///{DEMO_DB}'
HISTORICAL_URL = f'sqlite:///{ROOT / "data" / "supplyiq.db"}'
_PUBLIC_INIT_LOCK = Lock()


def profile():
    value = os.getenv('SUPPLYIQ_PROFILE', 'local')
    if value not in {'local', 'demo', 'public'}:
        raise ValueError('Invalid SUPPLYIQ_PROFILE')
    return value


@lru_cache(maxsize=8)
def _engine(url):
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


@lru_cache(maxsize=1)
def _temporary_public_snapshot():
    """Build the deterministic fixture once per process in a private directory."""
    directory = TemporaryDirectory(prefix='supplyiq-public-')
    snapshot = Path(directory.name) / 'demo.db'
    writer = create_engine(f'sqlite:///{snapshot}', hide_parameters=True)
    try:
        _load_snapshot(writer, path=None, demo=True)
    except Exception:
        writer.dispose()
        directory.cleanup()
        raise
    writer.dispose()
    return directory


def _public_engine():
    snapshot = DEMO_DB
    if not snapshot.is_file():
        with _PUBLIC_INIT_LOCK:
            snapshot = Path(_temporary_public_snapshot().name) / 'demo.db'
    return _engine(f'sqlite:///{snapshot.resolve().as_uri()}?mode=ro&uri=true')


def engine(target=None):
    mode = profile()
    if mode == 'public':
        if target is not None:
            raise ValueError('The public profile uses a fixed read-only database')
        return _public_engine()
    if target is None:
        target = (os.getenv('SUPPLYIQ_DEMO_DATABASE_URL', DEMO_URL) if mode == 'demo'
                  else os.getenv('DATABASE_URL', HISTORICAL_URL))
    if target.startswith('postgresql://'):
        target = target.replace('postgresql://', 'postgresql+psycopg://', 1)
    return _engine(target)


def sample(n=5000, seed=42):
    r=np.random.default_rng(seed)
    dates=pd.Timestamp('2024-01-01')+pd.to_timedelta(r.integers(0,365,n),unit='D')
    region=r.choice(['SP','RJ','MG','BA','AM'],n)
    promised=r.integers(5,18,n)
    actual=np.maximum(1,promised+r.integers(-7,5,n)+(region=='AM')*3)
    orders=pd.DataFrame({'order_id':[f'o{i}' for i in range(n)],'customer_id':[f'c{i}' for i in r.integers(0,3500,n)],'purchase_date':dates,'estimated_date':dates+pd.to_timedelta(promised,unit='D'),'delivered_date':dates+pd.to_timedelta(actual,unit='D'),'status':'delivered','region':region,'review_score':np.clip(5-(actual>promised)*2+r.integers(-1,1,n),1,5)})
    products=pd.DataFrame({'product_id':[f'p{i}' for i in range(100)],'category':r.choice(['electronics','home','fashion','sports','beauty'],100),'weight_g':r.integers(100,5000,100)})
    items=pd.DataFrame({'order_id':orders.order_id,'item_id':1,'product_id':r.choice(products.product_id,n),'seller_id':[f's{i}' for i in r.integers(0,30,n)],'price':r.uniform(20,500,n).round(2),'freight':r.uniform(5,65,n).round(2)})
    return orders,items,products

def olist(path):
    path=Path(path)
    def read(name): return pd.read_csv(path/f'olist_{name}_dataset.csv')
    raw_orders = read('orders')
    customers = read('customers')[['customer_id', 'customer_unique_id', 'customer_state']]
    if customers.customer_id.isna().any() or not raw_orders.customer_id.isin(customers.customer_id).all():
        raise ValueError('Source orders reference missing customers')
    o = raw_orders.merge(customers, on='customer_id', how='left', validate='many_to_one')
    raw_reviews = read('order_reviews')
    if not raw_reviews.order_id.isin(raw_orders.order_id.dropna()).all():
        raise ValueError('Source reviews reference missing orders')
    reviews = raw_reviews.groupby('order_id', as_index=False).review_score.mean()
    o=o.merge(reviews,on='order_id',how='left').rename(columns={'customer_id':'source_customer_id','customer_unique_id':'customer_id','customer_state':'region','order_purchase_timestamp':'purchase_date','order_estimated_delivery_date':'estimated_date','order_delivered_customer_date':'delivered_date','order_status':'status'})
    o=o[['order_id','customer_id','purchase_date','estimated_date','delivered_date','status','region','review_score']]
    for column in ['purchase_date', 'estimated_date', 'delivered_date']:
        parsed = pd.to_datetime(o[column], format='%Y-%m-%d %H:%M:%S', errors='coerce')
        if (o[column].notna() & parsed.isna()).any():
            raise ValueError(f'Invalid source timestamp in {column}')
        o[column] = parsed
    raw_items = read('order_items')
    raw_products = read('products')
    i=raw_items.rename(columns={'order_item_id':'item_id','freight_value':'freight'})[['order_id','item_id','product_id','seller_id','price','freight']]
    p=raw_products.rename(columns={'product_category_name':'category','product_weight_g':'weight_g'})[['product_id','category','weight_g']]
    translation=path/'product_category_name_translation.csv'
    if translation.exists():
        mapping=pd.read_csv(translation).set_index('product_category_name').product_category_name_english
        p['category']=p.category.map(mapping).fillna(p.category)
    p['category']=p.category.fillna('unknown')
    if (len(o), len(i), len(p)) != (len(raw_orders), len(raw_items), len(raw_products)):
        raise ValueError('Source CSV counts do not match normalized counts')
    return o,i,p

STATUSES = {'approved', 'canceled', 'created', 'delivered', 'invoiced',
            'processing', 'shipped', 'unavailable'}


def validate(o, i, p):
    money = i[['price', 'freight']]
    checks = {
        'unique_orders': o.order_id.notna().all() and o.order_id.is_unique,
        'unique_items': i[['order_id', 'item_id']].notna().all().all()
                        and not i[['order_id', 'item_id']].duplicated().any(),
        'unique_products': p.product_id.notna().all() and p.product_id.is_unique,
        'item_order_fk': i.order_id.isin(o.order_id.dropna()).all(),
        'item_product_fk': i.product_id.isin(p.product_id.dropna()).all(),
        'nonnegative_values': np.isfinite(money).all().all() and (money >= 0).all().all(),
        'purchase_dates': o.purchase_date.notna().all(),
        'nonempty': all(len(frame) > 0 for frame in (o, i, p)),
        'valid_statuses': o.status.isin(STATUSES).all(),
        'customer_keys': o.customer_id.notna().all(),
        'delivery_date_order': all(
            (o[col].isna() | (o[col] >= o.purchase_date)).all()
            for col in ('estimated_date', 'delivered_date')
        ),
    }
    return {key: bool(value) for key, value in checks.items()}


def _lock_snapshot(connection):
    if connection.dialect.name == 'postgresql':
        connection.execute(text('SELECT pg_advisory_xact_lock(145217086)'))
    elif connection.dialect.name == 'sqlite':
        connection.exec_driver_sql('BEGIN IMMEDIATE')


def _guard_demo_target(target):
    if not target:
        raise ValueError('Synthetic initialization requires an explicit demo target')
    url = make_url(target)
    if url.get_backend_name() == 'sqlite':
        reserved = {ROOT / 'data' / name for name in ('supplyiq.db', 'supplyiq_backup.db')}
        if not url.database or url.database.startswith('file:') or url.query or url.database == ':memory:':
            raise ValueError('Use a separate SQLite demo file path without URI options')
        path = Path(url.database).resolve()
        if path in reserved or any(
            original.exists() and path.exists() and path.samefile(original) for original in reserved
        ):
            raise ValueError('Choose a separate SQLite demo database')
    elif url.get_backend_name() == 'postgresql':
        # A distinct database name also prevents aliases for the historical connection.
        if url.database != 'supplyiq_demo' and not (url.database or '').startswith('supplyiq_demo_'):
            raise ValueError('Use a separate PostgreSQL database named supplyiq_demo or supplyiq_demo_*')
    else:
        raise ValueError('Supported demo targets are SQLite and PostgreSQL')


def _check_source(connection, source):
    if not inspect(connection).has_table('orders'):
        return
    sources = set(connection.execute(text('SELECT DISTINCT source FROM orders')).scalars())
    if sources - {source}:
        raise ValueError('Target already contains a different data source')


def _record_attempt(connection, source, started, succeeded, detail):
    connection.execute(text("""
        CREATE TABLE IF NOT EXISTS ingestion_attempts (
            started_at TEXT NOT NULL, source TEXT NOT NULL,
            succeeded BOOLEAN NOT NULL, detail TEXT NOT NULL
        )
    """))
    connection.execute(text("""
        INSERT INTO ingestion_attempts (started_at, source, succeeded, detail)
        VALUES (:started, :source, :succeeded, :detail)
    """), dict(started=started, source=source, succeeded=succeeded, detail=detail))


def load(path=None, *, demo=False, target=None):
    if profile() == 'public':
        raise ValueError('The public profile is read-only')
    if demo == (path is not None):
        raise ValueError('Choose either historical Olist input or explicit synthetic initialization')
    if demo:
        _guard_demo_target(target)
    elif target is None and profile() == 'demo':
        raise ValueError('Select the local profile or an explicit historical target')
    return _load_snapshot(engine(target), path, demo)


def _load_snapshot(database, path, demo):
    source = 'synthetic demo' if demo else 'historical Olist'
    started = pd.Timestamp.now(tz='UTC').isoformat()
    start = time.monotonic()
    stage = 'target verification'
    try:
        with database.begin() as connection:
            _lock_snapshot(connection)
            _check_source(connection, source)
            stage = 'source parsing'
            o, i, p = sample() if demo else olist(path)
            stage = 'data validation'
            checks = validate(o, i, p)
            failed = [key for key, passed in checks.items() if not passed]
            if failed:
                raise ValueError('Data validation failed: ' + ', '.join(failed))
            stage = 'snapshot publication'
            o['source'] = source
            known_dates = o.delivered_date.notna() & o.estimated_date.notna()
            o['late'] = ((o.delivered_date.dt.normalize() > o.estimated_date.dt.normalize())
                         .astype(int).where(known_dates))
            o['delivery_days'] = (o.delivered_date - o.purchase_date).dt.total_seconds() / 86400

            from .metrics import DEFINITIONS, _install_views
            views = set(inspect(connection).get_view_names())
            installed = views.intersection(DEFINITIONS)
            for name in reversed(DEFINITIONS):
                if name in installed:
                    connection.execute(text(f'DROP VIEW {name}'))
            connection.execute(text('DROP VIEW IF EXISTS order_metrics'))
            tables = {'orders': o, 'order_items': i, 'products': p}
            for name, frame in tables.items():
                frame.to_sql(name, connection, if_exists='replace', index=False, chunksize=1000)
            for statement in (
                'CREATE UNIQUE INDEX orders_pk ON orders(order_id)',
                'CREATE UNIQUE INDEX items_pk ON order_items(order_id,item_id)',
                'CREATE UNIQUE INDEX products_pk ON products(product_id)',
                'CREATE INDEX orders_date_idx ON orders(purchase_date)',
                'CREATE INDEX items_seller_idx ON order_items(seller_id)',
                """CREATE VIEW order_metrics AS
                   SELECT o.*, COALESCE(i.gmv,0) AS gmv, COALESCE(i.freight,0) AS freight,
                          COALESCE(i.item_count,0) AS item_count
                   FROM orders o LEFT JOIN (
                       SELECT order_id, SUM(price) AS gmv, SUM(freight) AS freight,
                              COUNT(*) AS item_count FROM order_items GROUP BY order_id
                   ) i ON o.order_id=i.order_id""",
            ):
                connection.execute(text(statement))
            if installed:
                _install_views(connection)
            checks['source_to_target_counts'] = all(
                connection.scalar(text(f'SELECT COUNT(*) FROM {name}')) == len(frame)
                for name, frame in tables.items()
            )
            counts = connection.execute(text(
                'SELECT COUNT(*), COUNT(DISTINCT order_id), COALESCE(SUM(item_count), 0) FROM order_metrics'
            )).one()
            checks['order_metric_grain'] = tuple(counts) == (len(o), len(o), len(i))
            if not checks['source_to_target_counts'] or not checks['order_metric_grain']:
                raise ValueError('Published data does not reconcile to the source')
            pd.DataFrame([{'test': key, 'passed': passed} for key, passed in checks.items()]).to_sql(
                'quality_checks', connection, if_exists='replace', index=False)
            pd.DataFrame([{'loaded_at': pd.Timestamp.now(tz='UTC'), 'source': source,
                           'orders': len(o), 'items': len(i), 'seconds': time.monotonic() - start}]).to_sql(
                'pipeline_runs', connection, if_exists='append', index=False)
            _record_attempt(connection, source, started, True, 'Published snapshot')
    except Exception as error:
        # Preserve the prior snapshot and never log raw records or connection details.
        if stage != 'target verification':
            try:
                with database.begin() as connection:
                    _lock_snapshot(connection)
                    _record_attempt(connection, source, started, False, f'{stage}: {type(error).__name__}')
            except Exception:
                import logging
                logging.getLogger(__name__).error('Could not record failed ingestion attempt')
        raise
    return checks


def read_engine():
    database = engine()
    url = database.url
    if url.get_backend_name() == 'sqlite' and not url.query.get('uri') and url.database != ':memory:':
        uri = Path(url.database).resolve().as_uri()
        return _engine(f'sqlite:///{uri}?mode=ro&uri=true')
    return database


def query(sql, params=None):
    with read_engine().connect() as connection:
        if connection.dialect.name == 'postgresql':
            connection.execute(text('SET TRANSACTION READ ONLY'))
        return pd.read_sql(text(sql), connection, params=params)


def orders(regions=None, dates=()):
    from .metrics import _scope, metric_query
    clause, params = _scope(regions, dates)
    frame = metric_query(f'SELECT o.* FROM analytics_orders AS o WHERE {clause}', params).assign(
        purchase_date=lambda x: pd.to_datetime(x.purchase_date, format='mixed'))
    if profile() == 'public' and not frame.source.eq('synthetic demo').all():
        raise ValueError('The public profile requires a synthetic snapshot')
    return frame


def kpis(o):
    delivered = o[o.is_on_time.notna()]
    return {'orders': len(o), 'gmv': float(o.eligible_gmv.sum()),
            'freight': float(o.eligible_freight.sum()),
            'on_time_pct': float(100 * delivered.is_on_time.mean()) if len(delivered) else None,
            'delivery_days': float(delivered.delivery_days.mean()) if delivered.delivery_days.notna().any() else None}


def delay_model(o):
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, precision_score, recall_score, f1_score

    d=o[(o.status=='delivered') & o.late.notna()].sort_values('purchase_date').copy()
    features=['region','gmv','freight','item_count']; d=d.dropna(subset=features)
    cut=int(len(d)*.8); train,test=d.iloc[:cut],d.iloc[cut:]
    if min(len(train),len(test))<20 or train.late.nunique()<2 or test.late.nunique()<2: raise ValueError('Not enough observations/classes for chronological evaluation')
    prep=ColumnTransformer([('region',OneHotEncoder(handle_unknown='ignore'),['region']),('num',StandardScaler(),features[1:])])
    model=make_pipeline(prep,LogisticRegression(max_iter=500,class_weight='balanced'))
    model.fit(train[features],train.late.astype(int)); prob=model.predict_proba(test[features])[:,1]; pred=prob>=.5
    scores={'PR-AUC (average precision)':average_precision_score(test.late,prob),'Baseline prevalence':float(test.late.mean()),'Precision':precision_score(test.late,pred,zero_division=0),'Recall':recall_score(test.late,pred,zero_division=0),'F1':f1_score(test.late,pred,zero_division=0),'Test rows':len(test)}
    return scores,test[['order_id','purchase_date','late']].assign(delay_probability=prob)

def forecast(o):
    daily=o.set_index('purchase_date').resample('D').size().astype(float)
    if len(daily)<35: raise ValueError('Need at least 35 daily observations')
    # One-step walk-forward baseline: only past observations enter each prediction.
    pred=daily.shift(7); test=pd.DataFrame({'actual':daily,'forecast':pred}).iloc[-28:]; err=(test.actual-test.forecast).abs()
    future=pd.date_range(daily.index[-1] + timedelta(days=1), periods=30, freq='D')
    out=pd.DataFrame({'date':future,'forecast':np.resize(daily.iloc[-7:].to_numpy(),30)})
    return out,{'MAE':float(err.mean()),'Last-day naive MAE':float((daily-daily.shift(1)).abs().iloc[-28:].mean()),
                'WAPE':float(err.sum()/test.actual.sum()) if test.actual.sum() else None}

def inventory(demand,sd,lead,service,stock):
    if min(demand,sd,stock)<0 or lead<=0 or not .5<service<1: raise ValueError('Invalid inventory assumptions')
    safety=int(np.ceil(norm.ppf(service)*sd*np.sqrt(lead))); reorder=int(np.ceil(demand*lead+safety))
    return {'safety_stock':safety,'reorder_point':reorder,'reorder':stock<=reorder,'coverage_days':stock/demand if demand else None}

def stats(o):
    d=o[(o.status=='delivered') & o.late.notna()].dropna(subset=['review_score']); a=d[d.late==0].review_score; b=d[d.late==1].review_score
    if not len(a) or not len(b): return {}
    test=mannwhitneyu(a,b,alternative='two-sided'); return {'on_time_mean':float(a.mean()),'late_mean':float(b.mean()),'p_value':float(test.pvalue),'u_statistic':float(test.statistic),'rank_biserial':float(2*test.statistic/(len(a)*len(b))-1),'on_time_n':len(a),'late_n':len(b)}

def anomalies(o):
    d=o.set_index('purchase_date').resample('D').eligible_gmv.sum().rename('gmv').to_frame(); prior=d.gmv.shift(1).rolling(28,min_periods=14); d['z']=(d.gmv-prior.mean())/prior.std().replace(0,np.nan); return d[d.z.abs()>3].reset_index()
