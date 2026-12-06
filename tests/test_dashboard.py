"""Regressions for scoped metrics, public exports, and UI navigation."""

from datetime import date

from streamlit.testing.v1 import AppTest
import pytest

from supplyiq import core, dashboard_data


@pytest.fixture
def public_snapshot(tmp_path, monkeypatch):
    path = tmp_path / 'demo.db'
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'local')
    core.load(demo=True, target=f'sqlite:///{path}')
    monkeypatch.setattr(core, 'DEMO_DB', path)
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'public')
    monkeypatch.setenv('DATABASE_URL', 'postgresql+psycopg:///ignored_historical')


def test_overview_matches_snapshot_kpis_and_aggregate_export(public_snapshot):
    token, _, regions, bounds, _, warehouse = dashboard_data.snapshot()
    assert not warehouse
    region = regions[:1]
    report = dashboard_data.summarize(dashboard_data.daily_metrics(token, region, bounds))
    current = core.orders(region, bounds)
    for name, value in core.kpis(current).items():
        assert report[name] == pytest.approx(value)

    export = dashboard_data.scoped_query(token, dashboard_data.EXPORT, region, bounds)
    assert set(export) == {'purchase_date', 'region', 'status', 'orders', 'gmv', 'freight',
                           'eligible_deliveries', 'on_time_deliveries'}
    assert export.orders.sum() == report['orders']
    assert export.gmv.sum() == pytest.approx(report['gmv'])
    assert export.eligible_deliveries.sum() == report['eligible_deliveries']
    assert set(export.region) == set(region)


def test_dashboard_filters_exports_and_profile_navigation(public_snapshot):
    app = AppTest.from_file(core.ROOT / 'app.py', default_timeout=30).run()
    assert not app.exception
    public_pages = []
    for section in app.sidebar.radio[0].options:
        app.sidebar.radio[0].set_value(section).run()
        public_pages.extend(app.sidebar.radio[1].options)
    assert len(public_pages) == 8
    assert 'Customer Analytics' not in public_pages
    assert 'Payment Analytics' not in public_pages

    app.sidebar.radio[0].set_value('Business Intelligence').run()
    assert len(app.get('plotly_chart')) == 4
    assert app.metric[0].value == '5,000'
    app.sidebar.toggle[0].set_value(False).run()
    app.sidebar.multiselect[0].set_value(['SP']).run()
    assert int(app.metric[0].value.replace(',', '')) < 5000
    prepare = next(button for button in app.button if button.label == 'Prepare aggregate CSV')
    prepare.click().run()
    assert any(button.proto.label == 'Download filtered aggregates' for button in app.get('download_button'))
    assert all(button.label != 'Prepare order CSV' for button in app.button)
    app.sidebar.multiselect[0].set_value([]).run()
    assert any('No orders match' in element.value for element in app.info)
    assert not app.exception


def test_comparison_requires_complete_and_bounded_periods():
    bounds = (date(2017, 1, 1), date(2018, 9, 30))
    assert dashboard_data.comparison_period((date(2018, 4, 1), date(2018, 5, 31)), bounds) == (
        date(2018, 2, 1), date(2018, 3, 31))
    assert dashboard_data.comparison_period((date(2018, 4, 2), date(2018, 5, 31)), bounds) is None
    assert dashboard_data.comparison_period((date(2017, 1, 1), date(2017, 1, 31)), bounds) is None


@pytest.mark.parametrize(
    'mode, external_result, expected_calls, expected_label',
    [
        ('public', 'unconfigured', 0, 'Automated analytical insights'),
        ('public', 'configured', 0, 'Automated analytical insights'),
        ('local', 'success', 1, 'AI-generated insights'),
        ('local', 'blank', 1, 'Automated analytical insights'),
        ('local', 'error', 1, 'Automated analytical insights'),
    ],
)
def test_insights_label_reflects_output_source(
    public_snapshot, monkeypatch, mode, external_result, expected_calls, expected_label
):
    from types import SimpleNamespace

    import openai

    monkeypatch.setenv('SUPPLYIQ_PROFILE', mode)
    if mode == 'local':
        monkeypatch.setenv('DATABASE_URL', f'sqlite:///{core.DEMO_DB}')
    if external_result == 'unconfigured':
        monkeypatch.delenv('OPENAI_API_KEY', raising=False)
        monkeypatch.delenv('OPENAI_MODEL', raising=False)
    else:
        monkeypatch.setenv('OPENAI_API_KEY', 'test-only')
        monkeypatch.setenv('OPENAI_MODEL', 'test-model')

    calls = []

    def external_client(**kwargs):
        calls.append(kwargs)
        if external_result == 'error':
            raise RuntimeError('Simulated provider failure')
        output = 'External test brief' if external_result == 'success' else '  '
        return SimpleNamespace(responses=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(output_text=output)
        ))

    monkeypatch.setattr(openai, 'OpenAI', external_client)
    app = AppTest.from_file(core.ROOT / 'app.py', default_timeout=30).run()
    app.sidebar.radio[0].set_value('Platform').run()
    app.sidebar.radio[1].set_value('AI & Automated Insights').run()
    next(button for button in app.button if button.label == 'Generate summary').click().run()

    assert not app.exception
    assert len(calls) == expected_calls
    assert [heading.value for heading in app.subheader] == [expected_label]
    expected_body = 'External test brief' if external_result == 'success' else '5,000 orders were recorded'
    assert any(expected_body in item.value for item in app.markdown)


def test_fresh_dashboard_defaults_to_read_only_synthetic_snapshot(tmp_path, monkeypatch):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    missing_snapshot = tmp_path / 'data' / 'demo.db'
    monkeypatch.setattr(core, 'DEMO_DB', missing_snapshot)
    monkeypatch.setenv('SUPPLYIQ_PROFILE', 'local')
    monkeypatch.delenv('SUPPLYIQ_PROFILE')
    monkeypatch.setenv('DATABASE_URL', 'postgresql+psycopg:///must_not_connect')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.delenv('OPENAI_MODEL', raising=False)

    app = AppTest.from_file(core.ROOT / 'app.py', default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].value == '5,000'
    assert core.profile() == 'public'
    assert not missing_snapshot.parent.exists()
    assert not any(button.label == 'Prepare order CSV' for button in app.button)

    database = core.engine()
    assert database.url.get_backend_name() == 'sqlite'
    assert database.url.query['mode'] == 'ro'
    with database.connect() as connection:
        assert connection.scalar(text('SELECT count(*) FROM orders')) == 5000
        with pytest.raises(OperationalError, match='readonly database'):
            connection.execute(text('DELETE FROM orders'))
    with pytest.raises(ValueError, match='read-only'):
        core.load('must_not_read')
    app.run()
    assert core.engine() is database
    assert app.metric[0].value == '5,000'
