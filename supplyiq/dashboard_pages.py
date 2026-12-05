"""SupplyIQ reports and operational workspaces."""

from dataclasses import dataclass
from datetime import timedelta
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.stats import norm
from sqlalchemy import inspect
import streamlit as st

from . import dashboard_data as data
from .core import ROOT, inventory, query, read_engine, stats
from .dashboard_ui import (
    AMBER, BLUE, GREEN, MUTED, NAVY, PALETTE, RED, TEAL, cards, chart,
    download, empty_figure, money, number, readable_table, simple_cards,
)
from .warehouse_reporting import cohort_retention, payment_summaries


@dataclass(frozen=True)
class Dashboard:
    token: str
    regions: tuple
    dates: tuple
    bounds: tuple
    loaded_at: str
    public: bool
    warehouse: bool

    def select(self, sql, *, warehouse=False, sellers=False):
        return data.scoped_query(self.token, sql, self.regions, self.dates,
                                 warehouse=warehouse, sellers=sellers)

    def daily(self):
        return data.daily_metrics(self.token, self.regions, self.dates)


def _bar(frame, x, y, *, color=TEAL, labels=None, orientation='v'):
    if frame.empty:
        return empty_figure()
    return px.bar(frame, x=x, y=y, color_discrete_sequence=[color], labels=labels,
                  orientation=orientation)


def _line(frame, x, y, *, color=TEAL, labels=None):
    if frame.empty:
        return empty_figure()
    return px.line(frame, x=x, y=y, markers=True, color_discrete_sequence=[color], labels=labels)


def _dual(first, second):
    left, right = st.columns(2, gap='medium')
    for column, (fig, title) in zip((left, right), (first, second)):
        with column:
            chart(fig, title)


def _period_delta(key, value, previous):
    old = previous.get(key) if previous else None
    if value is None or not old:
        return None
    if key == 'on_time_pct':
        return f'{value-old:+.1f} pp'
    return f'{(value/old-1)*100:+.1f}%'


def executive(ws):
    daily = ws.daily()
    metrics = data.summarize(daily)
    previous = None
    comparable = data.comparison_period(ws.dates, ws.bounds)
    if comparable and data.sufficient_coverage(daily, ws.dates):
        prior = data.daily_metrics(ws.token, ws.regions, comparable)
        if data.sufficient_coverage(prior, comparable):
            previous = data.summarize(prior)
    display = [
        ('Total orders', 'orders', number(metrics['orders']), 'One row per order across all statuses.'),
        ('GMV', 'gmv', money(metrics['gmv'], 0), 'Eligible item value, excluding freight.'),
        ('Avg. order value', 'aov', money(metrics['aov']), 'GMV divided by eligible orders.'),
        ('Freight charged', 'freight', money(metrics['freight'], 0), 'Customer freight on eligible orders.'),
        ('On-time delivery', 'on_time_pct', number(metrics['on_time_pct'], 1, '%'),
         'Delivered orders with known delivery outcomes.'),
        ('Avg. delivery time', 'delivery_days', number(metrics['delivery_days'], 1, ' days'),
         'Elapsed purchase-to-delivery time for eligible deliveries.'),
    ]
    cards([(label, value, _period_delta(key, metrics[key], previous), help_text)
           for label, key, value, help_text in display])
    if previous:
        st.caption(f'Compared with {comparable[0]:%b %d, %Y} – {comparable[1]:%b %d, %Y}.')
    st.subheader('Commercial performance')
    period = st.segmented_control('Order trend', ['Monthly', 'Quarterly'], default='Monthly')
    frequency = 'MS' if period != 'Quarterly' else 'QS'
    trends = daily.set_index('day')[['orders', 'gmv']].resample(frequency).sum().reset_index()
    monthly = daily.set_index('day')[['gmv']].resample('MS').sum().reset_index()
    _dual((_line(trends, 'day', 'orders', labels={'day': 'Purchase period', 'orders': 'Orders'}), 'Order volume'),
          (_line(monthly, 'day', 'gmv', color=BLUE, labels={'day': 'Purchase month', 'gmv': 'GMV · BRL'}), 'Monthly GMV'))

    st.caption('Boundary periods can have incomplete coverage. Comparison deltas require complete, active months.')
    regions = ws.select(data.REGIONAL)
    categories = ws.select(data.CATEGORIES)
    timely = metrics['on_time']
    eligible = metrics['eligible_deliveries']
    delivery = go.Figure(go.Pie(labels=['On time', 'Late'], values=[timely, eligible-timely], hole=.61,
                               sort=False, marker_colors=[TEAL, AMBER], textinfo='percent')) if eligible else empty_figure()
    top_categories = categories.head(8).sort_values('gmv')
    _dual((delivery, 'Delivery performance breakdown'),
          (_bar(top_categories, 'gmv', 'category', orientation='h', labels={'gmv': 'GMV · BRL', 'category': ''}),
           'Top categories by GMV'))
    st.subheader('Regional performance')
    readable_table(regions)

    findings = []
    if not categories.empty and metrics['gmv'] > 0:
        lead = categories.iloc[0]
        findings.append(f"{lead.category} contributed {lead.gmv/metrics['gmv']:.1%} of eligible GMV.")
    if eligible:
        findings.append(f"{number(eligible-timely)} of {number(eligible)} measured deliveries missed the promised date.")
    if not regions.empty:
        lead = regions.iloc[0]
        findings.append(f"{lead.region} had the most orders in the selection ({number(lead.orders)}).")
    if findings:
        with st.container(border=True):
            st.subheader('What stands out')
            for finding in findings:
                st.write(finding)


@st.cache_data(show_spinner=False)
def _brazil_outline():
    geometry = json.loads(Path(__file__).with_name('assets').joinpath('brazil.geojson').read_text())
    return geometry['coordinates'] if geometry['type'] == 'MultiPolygon' else [geometry['coordinates']]


def _lane_map(points, lanes):
    fig = go.Figure()
    for polygon in _brazil_outline():
        longitude, latitude = zip(*polygon[0])
        fig.add_scatter(x=longitude, y=latitude, mode='lines', fill='toself',
                        fillcolor='#E8F1F4', line=dict(color='#AABFCA', width=1),
                        hoverinfo='skip', showlegend=False)
    coordinates = points.set_index('region')[['latitude', 'longitude']].to_dict('index')
    for lane in lanes.head(15).itertuples():
        origin, destination = coordinates.get(lane.origin_state), coordinates.get(lane.destination_state)
        if not origin or not destination or lane.origin_state == lane.destination_state:
            continue
        fig.add_scatter(x=[origin['longitude'], destination['longitude']],
                        y=[origin['latitude'], destination['latitude']],
                        mode='lines', line=dict(width=1.5, color='#5584AC'),
                        text=f'{lane.origin_state} → {lane.destination_state}<br>{lane.seller_orders:,} seller–orders',
                        hoverinfo='text', showlegend=False)
    active = points[points.seller_orders.gt(0)].copy()
    primary = active.nlargest(8, 'seller_orders').region
    fig.add_scatter(x=active.longitude, y=active.latitude, mode='markers+text',
                    text=active.region.where(active.region.isin(primary), ''), textposition='top center',
                    marker=dict(size=active.marker_size, color=TEAL, opacity=.8,
                                line=dict(color='white', width=1)),
                    customdata=active[['region', 'seller_orders']],
                    hovertemplate='%{customdata[0]}<br>%{customdata[1]:,} seller–orders<extra></extra>',
                    showlegend=False)
    fig.update_xaxes(visible=False, range=[-76, -32], constrain='domain')
    fig.update_yaxes(visible=False, range=[-35, 7], scaleanchor='x', scaleratio=1)
    return fig


def logistics(ws):
    regions = ws.select(data.REGIONAL)
    regions['freight_to_gmv_pct'] = 100 * regions.freight / regions.gmv.replace(0, np.nan)
    st.subheader('Service and freight by destination')
    reliability = _bar(regions, 'region', 'on_time_pct', labels={'region': 'Customer state', 'on_time_pct': 'On-time delivery (%)'})
    reliability.update_yaxes(range=[0, 105])
    _dual((reliability, 'Regional on-time delivery'),
          (_bar(regions, 'region', 'freight_to_gmv_pct', color=BLUE, labels={'region': 'Customer state',
                 'freight_to_gmv_pct': 'Freight / GMV (%)'}), 'Freight intensity'))
    if not ws.warehouse:
        hist = ws.select(data.DELIVERY_HISTOGRAM)
        chart(_bar(hist, 'days', 'deliveries'), 'Delivery duration distribution')
        readable_table(regions)
        st.caption('Historical shipment maps and fulfillment stages are available with the local PostgreSQL warehouse.')
        return

    detail = ws.select(data.DELIVERY_DETAIL, warehouse=True)
    merged = regions.merge(detail, how='left', on='region')
    duration = px.bar(merged, x='region', y=['delivery_days', 'median_days', 'p90_days'], barmode='group',
                      color_discrete_sequence=PALETTE,
                      labels={'region': 'Customer state', 'value': 'Days', 'variable': 'Measure'})
    time_labels = {'delivery_days': 'Average', 'median_days': 'Median', 'p90_days': '90th percentile'}
    duration.for_each_trace(lambda trace: trace.update(name=time_labels.get(trace.name, trace.name)))
    severity = px.bar(merged, x='region', y=['1–3 days', '4–7 days', '8+ days'], barmode='stack',
                      color_discrete_sequence=[TEAL, AMBER, RED], labels={'region': 'Customer state', 'value': 'Late deliveries'})
    _dual((duration, 'Delivery duration'), (severity, 'Delay severity'))
    with st.expander('Regional delivery detail'):
        readable_table(merged)
        hist = ws.select(data.DELIVERY_HISTOGRAM)
        chart(_bar(hist, 'days', 'deliveries'), 'Delivery duration distribution')

    st.subheader('Shipment geography')
    lanes = ws.select(data.LANES, warehouse=True)
    coords = ws.select(data.REGION_COORDS, warehouse=True)
    volume = lanes.groupby('destination_state').seller_orders.sum().rename('seller_orders')
    points = coords.merge(volume, left_on='region', right_index=True, how='left').fillna({'seller_orders': 0})
    points['marker_size'] = 6 + 19 * np.sqrt(points.seller_orders / max(points.seller_orders.max(), 1))
    left, right = st.columns([1.2, 1], gap='medium')
    with left:
        chart(_lane_map(points, lanes), 'Destination volume and leading lanes', height=430)
    with right:
        top = lanes.head(12).assign(lane=lambda f: f.origin_state + ' → ' + f.destination_state)
        chart(_bar(top.sort_values('seller_orders'), 'seller_orders', 'lane', orientation='h',
                   labels={'seller_orders': 'Seller–orders', 'lane': ''}), 'Most active state-to-state lanes', height=430)
    st.caption('Lines connect state centroids for orientation. Distances use straight-line ZIP-prefix estimates. Outline by Natural Earth.')
    distance = ws.select(data.DISTANCE, warehouse=True)
    for y, label, color in [('average_delivery_days', 'Average delivery days', TEAL),
                             ('average_freight', 'Average freight · BRL', BLUE)]:
        valid = distance.dropna(subset=[y])
        fig = px.scatter(valid, x='km_band', y=y, size='seller_orders', hover_data=['eligible_deliveries'],
                         color_discrete_sequence=[color], labels={'km_band': 'Straight-line estimate · 100 km bins', y: label})
        chart(fig if not valid.empty else empty_figure(), f'Shipping distance and {label[0].lower() + label[1:]}', height=290)
    with st.expander('State lane data'):
        readable_table(lanes)
        download('Export state lanes', lanes, 'supplyiq_state_lanes.csv')
    stages = ws.select(data.FULFILLMENT, warehouse=True)
    stages['leg'] = pd.Categorical(stages.leg, ['Purchase to approval', 'Approval to carrier',
                                                'Carrier to delivery'], ordered=True)
    stages = stages.sort_values('leg')
    fig = px.bar(stages, x='leg', y=['median_hours', 'p90_hours'], barmode='group',
                 color_discrete_sequence=[TEAL, BLUE], labels={'leg': '', 'value': 'Hours'})
    fig.for_each_trace(lambda trace: trace.update(name={'median_hours': 'Median', 'p90_hours': '90th percentile'}.get(trace.name, trace.name)))
    chart(fig, 'Fulfillment bottlenecks by lifecycle stage')
    st.caption('Negative stage intervals are excluded from duration percentiles and counted in the detail.')
    readable_table(stages)


def sellers_products(ws):
    sellers = ws.select(data.SELLERS, sellers=True)
    st.subheader('Seller scorecards')
    if sellers.empty:
        st.info('No sellers meet the eligible delivery sample threshold in this selection.')
    else:
        sellers.insert(0, 'rank', sellers.on_time_pct.rank(method='dense', ascending=False).astype(int))
        simple_cards(('Ranked sellers', number(len(sellers))),
                     ('Best on-time rate', number(sellers.on_time_pct.max(), 1, '%')),
                     ('Eligible seller–orders', number(sellers.eligible_orders.sum())))
        st.caption('Ranking requires at least 20 eligible seller–orders. A multi-seller order contributes to each seller’s sample.')
        selected = sellers.drop(columns='seller_id') if ws.public else sellers
        readable_table(selected)
        download('Export seller scorecards', selected, 'supplyiq_seller_performance.csv')

    categories = ws.select(data.CATEGORIES)
    if not categories.empty:
        categories['gmv_share'] = 100 * categories.gmv / categories.gmv.sum() if categories.gmv.sum() else 0
        categories['freight_to_gmv_pct'] = 100 * categories.freight / categories.gmv.replace(0, np.nan)
    st.subheader('Product and category performance')
    top = categories.head(10)
    _dual((_bar(top.sort_values('gmv'), 'gmv', 'category', orientation='h', labels={'gmv': 'GMV · BRL', 'category': ''}),
           'Category GMV'),
          (_bar(top.sort_values('freight'), 'freight', 'category', color=BLUE, orientation='h',
                labels={'freight': 'Freight charged · BRL', 'category': ''}), 'Category freight'))
    readable_table(categories)
    products = ws.select(data.PRODUCTS)
    if not products.empty and products.gmv.sum() > 0:
        products['product_rank'] = np.arange(1, len(products)+1)
        products['cumulative_pct'] = 100 * products.gmv.cumsum() / products.gmv.sum()
        crossing = products.loc[products.cumulative_pct.ge(80), 'product_rank'].iloc[0]
        visible = products
        if len(products) > 1000:
            positions = np.unique(np.r_[np.linspace(0, len(products)-1, 998, dtype=int), crossing-1])
            visible = products.iloc[positions]
        pareto = _line(visible[['product_rank', 'cumulative_pct']], 'product_rank', 'cumulative_pct',
                       labels={'product_rank': 'Products ranked by GMV', 'cumulative_pct': 'Cumulative GMV (%)'})
        pareto.update_traces(mode='lines')
        pareto.add_hline(y=80, line_dash='dot', line_color=AMBER)
        chart(pareto, 'Product Pareto')
        st.caption(f'The first {crossing:,} products account for at least 80% of eligible GMV in this selection.')
    trend = ws.select(data.CATEGORY_TRENDS)
    trend = trend[trend.category.isin(top.category.head(6))]
    fig = px.line(trend, x='month', y='units', color='category', color_discrete_sequence=PALETTE,
                  labels={'month': 'Purchase month', 'units': 'Units ordered'})
    chart(fig if not trend.empty else empty_figure(), 'Demand trends for leading categories')


@st.cache_data(ttl=180, max_entries=8, show_spinner=False)
def _retention(token):
    return cohort_retention()


@st.cache_data(ttl=180, max_entries=32, show_spinner=False)
def _payments(token, regions, dates):
    return payment_summaries(regions, dates)


def customers(ws):
    dist = ws.select(data.CUSTOMER_DISTRIBUTION, warehouse=True)
    total, repeat = dist.customers.sum(), dist.repeat_customers.sum()
    simple_cards(('Unique customers', number(total)), ('Repeat customers', number(repeat)),
                 ('Repeat rate', number(100*repeat/total if total else None, 1, '%')))
    st.caption('Counts use persistent shopper keys across eligible orders in the selected purchase dates and states.')
    segments = dist.groupby('segment', as_index=False).customers.sum().sort_values('customers')
    spending = dist.groupby('spending_band', as_index=False).customers.sum()
    bins = {0: 'Under R$0', 1: 'R$0–49', 2: 'R$50–99', 3: 'R$100–199', 4: 'R$200–499',
            5: 'R$500–999', 6: 'R$1,000–1,999', 7: 'R$2,000+'}
    spending['spend'] = spending.spending_band.map(bins)
    _dual((_bar(segments, 'customers', 'segment', orientation='h'), 'RFM customer segments'),
          (_bar(spending, 'spend', 'customers', color=BLUE, labels={'spend': 'Eligible item spend'}), 'Customer spending'))
    st.caption('RFM thresholds are calculated within the selection. Recency is measured from its final eligible purchase.')
    retention = _retention(ws.token)
    if not retention.empty:
        matrix = retention.pivot(index='cohort_month', columns='month_age', values='retention_pct')
        labels = pd.to_datetime(matrix.index).strftime('%b %Y')
        figure = go.Figure(go.Heatmap(z=matrix.to_numpy(), x=matrix.columns, y=labels,
                                     zmin=0, zmax=100, colorscale=[[0, '#E5F4F1'], [1, TEAL]],
                                     hovertemplate='Cohort %{y}<br>Month %{x}<br>%{z:.1f}% retained<extra></extra>'))
        figure.update_layout(xaxis_title='Months since first purchase', yaxis_title='Cohort')
        figure.update_yaxes(autorange='reversed')
        chart(figure, 'Monthly cohort retention', height=430)
        st.caption('Historical warehouse scope across all regions. The heatmap uses comparable months and ignores sidebar filters.')
    geography = ws.select(data.CUSTOMER_REGIONS, warehouse=True)
    satisfaction = ws.select(data.SATISFACTION, warehouse=True)
    _dual((_bar(geography, 'region', 'customers', labels={'region': 'Customer state'}), 'Customer distribution by state'),
          (_line(satisfaction, 'month', 'review_score', color=BLUE, labels={'review_score': 'Mean review · 1–5'}),
            'Customer satisfaction'))
    st.caption('Per-state customer counts can overlap. Satisfaction averages order-level ratings from orders with reviews.')
    readable_table(satisfaction)


def payments(ws):
    methods, reconciliation = _payments(ws.token, ws.regions, ws.dates)
    summary = methods.groupby('payment_type', as_index=False).payment_amount.sum()
    simple_cards(('Recorded payments', money(methods.payment_amount.sum(), 0)),
                 ('Payment records', number(methods.payment_records.sum())),
                 ('Orders differing by > R$0.01', number(reconciliation.differences_over_cent.sum())))
    st.caption('Payment records and reconciliation use all selected order statuses. Orders can use multiple methods.')
    installment = methods.groupby('installments', as_index=False).payment_records.sum()
    _dual((_bar(summary.sort_values('payment_amount'), 'payment_amount', 'payment_type', orientation='h',
                labels={'payment_amount': 'Amount · BRL', 'payment_type': ''}), 'Recorded payments by method'),
          (_bar(installment, 'installments', 'payment_records', color=BLUE), 'Installment distribution'))
    trend = ws.select(data.PAYMENT_TRENDS, warehouse=True)
    fig = px.line(trend, x='month', y='payment_amount', color='payment_type', color_discrete_sequence=PALETTE,
                  labels={'month': 'Purchase month', 'payment_amount': 'Recorded amount · BRL'})
    chart(fig if not trend.empty else empty_figure(), 'Monthly recorded payments')
    with st.expander('Payment method and installment detail'):
        readable_table(methods)
        download('Export payment methods', methods, 'supplyiq_payment_methods.csv')
    st.subheader('Payment reconciliation')
    st.caption('Difference equals recorded payments minus item value and freight. The source does not establish fraud, refunds, or losses.')
    readable_table(reconciliation)
    download('Export reconciliation', reconciliation, 'supplyiq_payment_reconciliation.csv')


def statistics(ws):
    frame = ws.select(data.RATINGS)
    result = stats(frame)
    st.subheader('Delivery timing and customer reviews')
    if result:
        simple_cards(('On-time mean review', number(result['on_time_mean'], 2, ' / 5')),
                     ('Late mean review', number(result['late_mean'], 2, ' / 5')),
                     ('Reviewed deliveries', number(result['on_time_n'] + result['late_n'])),
                     ('Rank-biserial effect', number(result['rank_biserial'], 3)))
        levels = [('On time', 1, TEAL), ('Late', 0, AMBER)]
        bars = go.Figure()
        boxes = go.Figure()
        for label, code, color in levels:
            scores = frame.loc[frame.is_on_time.eq(code), 'review_score']
            bins = scores.groupby(scores.round(1)).size()
            bars.add_bar(x=bins.index, y=100*bins/bins.sum(), name=label, marker_color=color)
            q1, median, q3 = scores.quantile([.25, .5, .75])
            iqr = q3-q1
            boxes.add_trace(go.Box(name=label, q1=[q1], median=[median], q3=[q3],
                                   lowerfence=[scores[scores.ge(q1-1.5*iqr)].min()],
                                   upperfence=[scores[scores.le(q3+1.5*iqr)].max()],
                                   marker_color=color, boxpoints=False))
        bars.update_layout(barmode='group', xaxis_title='Order review score', yaxis_title='Share within group (%)')
        boxes.update_layout(yaxis_title='Order review score', showlegend=False)
        _dual((bars, 'Review score distribution'), (boxes, 'Review score quartiles'))
        readable_table(pd.DataFrame([
            {'Measure': 'Mann–Whitney U statistic', 'Result': number(result['u_statistic'], 1)},
            {'Measure': 'Mann–Whitney U p-value', 'Result': f"{result['p_value']:.3g}"},
            {'Measure': 'Rank-biserial effect (on time vs. late)', 'Result': f"{result['rank_biserial']:+.3f}"},
            {'Measure': 'On-time sample size', 'Result': number(result['on_time_n'])},
            {'Measure': 'Late sample size', 'Result': number(result['late_n'])},
        ]))
        difference = result['on_time_mean']-result['late_mean']
        st.write(f'In this selection, on-time deliveries averaged {difference:+.2f} review points relative to late deliveries.')
        st.caption('The two-sided Mann–Whitney U test compares ranks among deliveries with reviews. '
                   'Review coverage and customer and order mix can affect this observed association.')
        if ws.public:
            st.caption('The synthetic generator embeds a relationship between lateness and review scores.')
    else:
        st.info('Both delivery groups need reviewed orders for a comparison.')
    st.subheader('Daily GMV anomalies')
    daily = ws.daily().set_index('day').gmv.resample('D').sum()
    prior = daily.shift(1).rolling(28, min_periods=14)
    z = (daily-prior.mean())/prior.std().replace(0,np.nan)
    flagged = pd.DataFrame({'date': daily.index, 'gmv': daily.to_numpy(), 'z_score': z.to_numpy()})
    flagged = flagged[flagged.z_score.abs().gt(3)]
    fig = go.Figure(go.Scatter(x=daily.index, y=daily, name='Daily GMV', line_color=TEAL))
    fig.add_scatter(x=flagged.date, y=flagged.gmv, mode='markers', name='Flagged day',
                    marker=dict(color=RED, size=8))
    fig.update_layout(yaxis_title='GMV · BRL')
    chart(fig, 'Anomaly screening')
    st.caption('Flagged days exceed three standard deviations from the prior 28-day rolling baseline, with at least 14 prior days.')
    readable_table(flagged)


def predictions(ws):
    st.caption('Evaluation uses the full snapshot. The seasonal-naive forecast begins after the last recorded purchase date.')
    if st.button('Train and evaluate baselines', type='primary'):
        with st.spinner('Evaluating the classifier and forecast…'):
            evaluated = data.evaluate_baselines(ws.token)
        st.session_state['baseline_result'] = (ws.token, evaluated)
    saved = st.session_state.get('baseline_result')
    if not saved or saved[0] != ws.token:
        return
    evaluated = saved[1]

    st.subheader('Experimental delivery delay classifier')
    delay = evaluated['delay']
    if isinstance(delay, str):
        st.info(delay)
    else:
        scores, individual = delay
        ap, prevalence = scores['PR-AUC (average precision)'], scores['Baseline prevalence']
        simple_cards(('Average precision', number(ap, 3)), ('Prevalence baseline', number(prevalence, 3)),
                     ('Holdout orders', number(scores['Test rows'])))
        if ap <= prevalence:
            st.warning('Average precision did not exceed the prevalence baseline. This classifier is unsuitable for operational decisions.')
        else:
            st.info('Average precision exceeded the prevalence baseline in this holdout. Operational use requires independent validation and calibrated thresholds.')
        rows = pd.DataFrame({'Metric': ['Precision', 'Recall', 'F1'],
                             'Value at threshold 0.50': [scores['Precision'], scores['Recall'], scores['F1']]})
        readable_table(rows)
        st.caption('Chronological holdout over delivered orders with known outcomes. The prevalence baseline represents a constant score.')
        if individual is not None and not ws.public:
            with st.expander('Historical holdout scores'):
                readable_table(individual.sort_values('delay_probability', ascending=False).head(100))

    st.subheader('Seasonal-naive order forecast')
    baseline = evaluated['forecast']
    if isinstance(baseline, str):
        st.info(baseline)
    else:
        future, scores = baseline
        simple_cards(('Seasonal-naive MAE', number(scores['MAE'], 2)),
                     ('Last-day naive MAE', number(scores['Last-day naive MAE'], 2)),
                     ('Seasonal-naive WAPE', number(100*scores['WAPE'] if scores['WAPE'] is not None else None, 1, '%')))
        chart(_line(future, 'date', 'forecast', labels={'date': 'Forecast date', 'forecast': 'Orders'}),
              '30-day historical baseline projection')
        st.caption('Error metrics use the same 28-day one-step backtest. The 30-day chart repeats the final seven days; '
                   'sparse end-of-snapshot activity can make the projection unrepresentative.')


def simulator(ws):
    st.info('Simulation assumptions are entered here. The historical dataset contains no actual inventory or procurement cost records.')
    inputs, service = st.columns(2)
    with inputs:
        st.subheader('Demand and inventory')
        demand = st.number_input('Daily demand · units', 0., 10000., 100., step=5.)
        sd = st.number_input('Daily demand standard deviation', 0., 10000., 20., step=1.)
        stock = st.number_input('Inventory position · units', 0., 1000000., 600., step=10.)
    with service:
        st.subheader('Supply and service assumptions')
        lead = st.slider('Lead time · days', 1, 60, 7)
        target = st.slider('Service level', 80, 99, 95)/100
        costing = st.checkbox('Include order and holding costs for EOQ')
        order_cost = holding_cost = None
        if costing:
            order_cost = st.number_input('Cost per order · BRL', min_value=0.01, value=50.)
            holding_cost = st.number_input('Annual holding cost per unit · BRL', min_value=0.01, value=8.)
    outcome = inventory(demand, sd, lead, target, stock)
    values = [('Safety stock', number(outcome['safety_stock'])), ('Reorder point', number(outcome['reorder_point'])),
              ('Inventory coverage', number(outcome['coverage_days'], 1, ' days'))]
    if costing:
        eoq = math.sqrt(2*demand*365*order_cost/holding_cost)
        values.append(('Economic order quantity', number(eoq)))
    simple_cards(*values)
    if outcome['reorder']:
        st.warning('Reorder threshold reached under this scenario.')
    else:
        st.success('Inventory position is above the scenario reorder threshold.')
    days = np.arange(0, max(lead+5, 21))
    scenario = pd.DataFrame({'day': days, 'expected_demand': demand*days,
                             'service_threshold': demand*days+norm.ppf(target)*sd*np.sqrt(days)})
    fig = px.line(scenario, x='day', y=['expected_demand', 'service_threshold'],
                  labels={'day': 'Days of lead time', 'value': 'Cumulative units'}, color_discrete_sequence=PALETTE)
    fig.for_each_trace(lambda trace: trace.update(name=trace.name.replace('_', ' ').title()))
    fig.add_vline(x=lead, line_dash='dash', line_color=AMBER)
    fig.add_hline(y=stock, line_dash='dot', line_color=NAVY)
    chart(fig, 'Demand over lead time')
    st.caption('Dashed line marks selected lead time. Dotted line marks inventory position. The scenario assumes constant '
               'lead time and independent, approximately normal daily demand. EOQ assumes 365 demand days and steady costs.')


def health(ws):
    st.success('Database connected · read-only dashboard queries')
    runs = query('SELECT * FROM pipeline_runs ORDER BY loaded_at DESC LIMIT 25')
    quality = query('SELECT * FROM quality_checks')
    info = query('SELECT COUNT(*) AS orders FROM orders').orders.iloc[0]
    items = query('SELECT COUNT(*) AS order_items FROM order_items').order_items.iloc[0]
    latest = pd.to_datetime(ws.loaded_at, errors='coerce', utc=True)
    delay = runs.seconds.iloc[0] if not runs.empty else None
    simple_cards(('Orders in snapshot', number(info)), ('Order items in snapshot', number(items)),
                 ('Snapshot checks passed', f"{quality.passed.sum():,} / {len(quality):,}"),
                 ('Last load duration', number(delay, 2, ' s')))
    if not pd.isna(latest):
        st.caption(f'Last successful snapshot refresh · {latest:%Y-%m-%d %H:%M UTC}.')
    st.subheader('Snapshot validations')
    quality['status'] = quality.passed.map({True: 'Passed', False: 'Failed'})
    readable_table(quality.drop(columns='passed'))
    if len(quality):
        st.caption(f'Snapshot validation success rate: {quality.passed.mean():.1%}.')
    st.subheader('Pipeline execution history')
    readable_table(runs)
    if not ws.public and inspect(read_engine()).has_table('ingestion_attempts'):
        with st.expander('Ingestion attempts'):
            readable_table(query('SELECT * FROM ingestion_attempts ORDER BY started_at DESC LIMIT 25'))
    if ws.warehouse:
        st.subheader('Warehouse validation')
        warehouse = query("SELECT * FROM analytics.warehouse_quality WHERE check_name NOT LIKE 'sha256_%' ORDER BY check_name")
        validation = warehouse[warehouse.expected.ne('informational')]
        information = warehouse[warehouse.expected.eq('informational')]
        st.caption(f'{validation.passed.sum()} of {len(validation)} warehouse validations passed. Source fingerprints and informational entries are excluded from the rate.')
        readable_table(validation)
        with st.expander('Warehouse coverage and record counts'):
            readable_table(information.drop(columns='passed'))
            counts = validation[validation.check_name.str.startswith(('grain_count_', 'source_to_staging_'))]
            readable_table(counts[['check_name', 'observed']])
        with st.expander('Warehouse refresh history'):
            readable_table(query('SELECT recorded_at,succeeded,stage,detail FROM analytics.warehouse_runs ORDER BY run_id DESC LIMIT 20'))
        with st.expander('Measured database optimization'):
            report = Path(ROOT, 'docs', 'warehouse-benchmarks.md').read_text()
            start = report.find('| Representative query')
            if start >= 0:
                table = report[start:].split('\n\n', 1)[0]
                st.markdown(table)
                st.caption('Stored PostgreSQL 16 benchmark from the isolated warehouse. Warm execution medians, excluding dashboard rendering.')


def insights(ws):
    metrics = data.summarize(ws.daily())
    simple_cards(('Orders', number(metrics['orders'])), ('GMV', money(metrics['gmv'], 0)),
                 ('On-time delivery', number(metrics['on_time_pct'], 1, '%')))
    available = bool(not ws.public and os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_MODEL'))
    st.caption('Optional external AI uses selected aggregate metrics.' if available else
               'SupplyIQ summarizes the selected metrics using built-in rules.')
    if st.button('Generate summary', type='primary'):
        fallback = (
            f"{number(metrics['orders'])} orders were recorded in the selected period, with "
            f"{money(metrics['gmv'])} in eligible merchandise value and {money(metrics['freight'])} "
            f"in freight charged. The on-time delivery rate was {number(metrics['on_time_pct'], 1, '%')} "
            f"across {number(metrics['eligible_deliveries'])} measured deliveries."
            if metrics['eligible_deliveries'] else
            f"{number(metrics['orders'])} orders were recorded with {money(metrics['gmv'])} in eligible merchandise value. "
            "No deliveries with known outcomes were available for this selection."
        )
        output = fallback
        heading = 'Automated analytical insights'
        if available:
            try:
                from openai import OpenAI
                result = OpenAI(timeout=15, max_retries=0).responses.create(
                    model=os.environ['OPENAI_MODEL'],
                    input='Summarize these filtered aggregate metrics. Avoid causal claims and omit unprovided facts: '+json.dumps(metrics))
                generated = (result.output_text or '').strip()
                if generated:
                    output = generated
                    heading = 'AI-generated insights'
            except Exception:
                st.warning('AI summary unavailable. The built-in summary is shown.')
        with st.container(border=True):
            st.subheader(heading)
            st.write(output)
