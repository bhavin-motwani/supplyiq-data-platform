"""SupplyIQ Streamlit entry point and shared navigation."""

import logging
import os

from sqlalchemy.exc import SQLAlchemyError
import streamlit as st

from supplyiq import dashboard_data as data, dashboard_pages as pages
from supplyiq.core import profile
from supplyiq.dashboard_ui import download, header

SECTIONS = {
    'Business Intelligence': ('Executive Overview', 'Logistics Analytics', 'Seller & Product Analytics',
                              'Customer Analytics', 'Payment Analytics'),
    'Advanced Analytics': ('Statistical Analysis', 'Predictive Analytics', 'Inventory Simulator'),
    'Platform': ('Data Health', 'AI & Automated Insights'),
}
REPORTS = {
    'Executive Overview': (pages.executive, 'Monitor order activity, merchandise value and delivery performance.'),
    'Logistics Analytics': (pages.logistics, 'Track delivery reliability, freight intensity and shipment patterns.'),
    'Seller & Product Analytics': (pages.sellers_products, 'Compare eligible sellers and see which products drive demand and value.'),
    'Customer Analytics': (pages.customers, 'Explore repeat purchases, cohort retention and customer satisfaction.'),
    'Payment Analytics': (pages.payments, 'Analyze payment methods, installments and recorded reconciliation differences.'),
    'Statistical Analysis': (pages.statistics, 'Compare customer review outcomes and investigate unusual GMV days.'),
    'Predictive Analytics': (pages.predictions, 'Evaluate historical delay classification and order-volume forecast baselines.'),
    'Inventory Simulator': (pages.simulator, 'Test reorder decisions under your own demand, lead-time and cost assumptions.'),
    'Data Health': (pages.health, 'Inspect source coverage, data quality checks and pipeline execution history.'),
    'AI & Automated Insights': (pages.insights, 'Generate a concise brief from the selected business KPIs.'),
}
UNFILTERED = {'Predictive Analytics', 'Inventory Simulator', 'Data Health'}
WAREHOUSE_PAGES = {'Customer Analytics', 'Payment Analytics'}

st.set_page_config(page_title='SupplyIQ | Supply Chain Intelligence', layout='wide')
# Community Cloud can start app.py directly with an empty secrets configuration.
os.environ.setdefault('SUPPLYIQ_PROFILE', 'public')

try:
    token, sources, regions, bounds, loaded_at, warehouse = data.snapshot()
except (SQLAlchemyError, OSError, ValueError):
    logging.getLogger(__name__).error('Could not read the configured dashboard snapshot')
    st.title('SupplyIQ')
    st.error('Analytics data is unavailable. Check the database connection and snapshot.')
    st.stop()
if not bounds:
    st.warning('The configured snapshot contains no orders.')
    st.stop()

public = profile() == 'public'
with st.sidebar:
    st.html('<div class="siq-sidebar" style="font-size:1.26rem;font-weight:750">SupplyIQ</div>')
    st.caption('Supply Chain & Logistics')
    section = st.radio('Workspace', tuple(SECTIONS))
    choices = tuple(name for name in SECTIONS[section] if warehouse or name not in WAREHOUSE_PAGES)
    page = st.radio('Page', choices, key=f'page_{section}')
    st.divider()
    with st.container():
        st.markdown('**Global filters**')
        all_states = st.toggle('All customer states', value=True, key='all_states')
        selected = regions if all_states else tuple(st.multiselect('Customer states', regions, key='customer_states'))
        dates = tuple(st.date_input('Purchase dates', bounds, min_value=bounds[0], max_value=bounds[1],
                                    format='YYYY-MM-DD', key='purchase_dates'))
        if page in UNFILTERED:
            st.caption('This page uses the full snapshot or its own scenario inputs.')

render, description = REPORTS[page]
source = ('Synthetic demonstration · illustrative values' if public or sources == ('synthetic demo',)
          else 'Historical Olist · PostgreSQL warehouse' if warehouse else ' / '.join(sources))
header(page, description, source, *bounds)
workspace = pages.Dashboard(token, selected, dates, bounds, loaded_at, public, warehouse)

try:
    if page not in UNFILTERED:
        if len(dates) != 2:
            st.info('Select both endpoints of the purchase-date range.')
            st.stop()
        daily = workspace.daily()
        if daily.empty:
            st.info('No orders match the selected dates and customer states.')
            st.stop()
        st.caption(f'Selection · {dates[0]:%b %d, %Y} – {dates[1]:%b %d, %Y} · {len(selected)} customer states')
    render(workspace)
    if page not in UNFILTERED:
        with st.expander('Export filtered data', expanded=False):
            if st.button('Prepare aggregate CSV', key='prepare_aggregates'):
                export = workspace.select(data.EXPORT)
                download('Download filtered aggregates', export, 'supplyiq_aggregates.csv')
            if not public and st.button('Prepare order CSV', key='prepare_orders'):
                export = workspace.select(data.ORDER_EXPORT)
                download('Download filtered orders', export, 'supplyiq_orders.csv')
except (SQLAlchemyError, OSError):
    logging.getLogger(__name__).error('Could not read a SupplyIQ dashboard report')
    st.warning('This report is temporarily unavailable. The selected filters were preserved.')
