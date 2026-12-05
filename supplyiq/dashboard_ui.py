"""Visual primitives for the SupplyIQ Streamlit application."""

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

NAVY = '#14283E'
TEAL = '#087E78'
BLUE = '#3469A2'
GREEN = '#187950'
AMBER = '#A76611'
RED = '#AB3C47'
MUTED = '#536B81'
PALETTE = [TEAL, BLUE, AMBER, '#6957A7', GREEN, RED, '#607B95']

BRAND_CSS = """
<style>
.siq-header {background:#10243B;color:#FFF;border:1px solid #203A56;border-radius:16px;
 padding:clamp(17px, 2.8vw, 29px) clamp(19px, 3vw, 35px);margin:0 0 18px;
 box-shadow:0 5px 16px rgba(16,36,59,.11);}
.siq-brand {display:flex;align-items:center;flex-wrap:wrap;gap:12px;
 color:#81E0D6;font-size:.80rem;font-weight:700;letter-spacing:.085em;text-transform:uppercase;}
.siq-mark {display:inline-grid;place-items:center;width:29px;height:29px;border:1px solid #56C9BD;
 border-radius:8px;color:#FFF;font-size:11px;letter-spacing:0;background:#173D52;}
.siq-header h1 {font-size:clamp(1.55rem,4vw,2.55rem);line-height:1.13;letter-spacing:-.035em;
 color:#FFF;padding:0;margin:12px 0 6px;}
.siq-header p {font-size:.97rem;color:#D8E5EF;padding:0;margin:0;max-width:68ch;}
.siq-sidebar {color:#F4F8FC;font-size:1.18rem;font-weight:750;letter-spacing:-.025em;}
.siq-source {font-size:.80rem;color:#425B71;margin-bottom:13px;}
</style>
"""


def header(page, description, source, start, end):
    st.html(BRAND_CSS + f"""
    <header class="siq-header">
      <div class="siq-brand"><span class="siq-mark" aria-hidden="true">SI</span>
        SupplyIQ · Supply Chain Intelligence</div>
      <h1>{html.escape(page)}</h1>
      <p>{html.escape(description)}</p>
    </header>
    <div class="siq-source">{html.escape(source)} &nbsp;·&nbsp;
      Snapshot {start:%b %d, %Y} – {end:%b %d, %Y} &nbsp;·&nbsp; BRL</div>
    """)


def number(value, digits=0, suffix=''):
    return '—' if value is None or pd.isna(value) else f'{value:,.{digits}f}{suffix}'


def money(value, digits=2):
    return '—' if value is None or pd.isna(value) else 'R$ ' + number(value, digits)


def cards(items):
    for index in range(0, len(items), 3):
        row = items[index:index+3]
        for column, (label, value, delta, help_text) in zip(st.columns(len(row)), row):
            column.metric(label, value, delta=delta, help=help_text, border=True, delta_color='off')


def simple_cards(*items):
    cards([(label, value, None, None) for label, value in items])


def chart(figure, title, *, height=335, key=None):
    figure.update_layout(
        height=height, margin=dict(l=20, r=20, t=18, b=16),
        paper_bgcolor='#FFFFFF', plot_bgcolor='#FFFFFF', font=dict(color=NAVY, size=13),
        colorway=PALETTE, hoverlabel=dict(bgcolor='white', font_color=NAVY),
        legend=dict(orientation='h', y=-.20, x=0, title_text=''),
        separators='.,',
    )
    figure.update_xaxes(gridcolor='#E7EEF4', zeroline=False, automargin=True)
    figure.update_yaxes(gridcolor='#E7EEF4', zeroline=False, automargin=True)
    with st.container(border=True):
        st.markdown(f'**{title}**')
        st.plotly_chart(figure, theme=None, width='stretch', key=key or f'plot_{title}',
                        config={'displaylogo': False, 'responsive': True, 'scrollZoom': False})


def empty_figure():
    fig = go.Figure()
    fig.add_annotation(text='No observations for this selection', x=.5, y=.5,
                       xref='paper', yref='paper', showarrow=False, font_color=MUTED)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def download(label, frame, filename):
    st.download_button(label, frame.to_csv(index=False), filename, 'text/csv', on_click='ignore')


def readable_table(frame):
    styled = {}
    for key in frame.columns:
        name = key.replace('_', ' ').capitalize()
        if key.endswith(('_pct', '_share')):
            styled[key] = st.column_config.NumberColumn(name, format='%.1f%%')
        elif key in {'gmv', 'freight', 'payments', 'payment_amount', 'item_and_freight',
                     'net_difference', 'average_freight', 'average_order_value'}:
            styled[key] = st.column_config.NumberColumn(name, format='R$ %.2f')
        elif key.endswith(('_days', '_hours', '_km')):
            styled[key] = st.column_config.NumberColumn(name, format='%.1f')
        else:
            styled[key] = name
    st.dataframe(frame, hide_index=True, width='stretch', column_config=styled)
