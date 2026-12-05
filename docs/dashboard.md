# SupplyIQ dashboard design and behavior

SupplyIQ uses the Streamlit theme in [config.toml](../.streamlit/config.toml), native cards, inputs and tables, and Plotly charts. Deep navy anchors the shell, teal marks interactive controls and primary measures, and white and neutral gray keep report surfaces legible. Green, amber and red highlight success, warnings and exceptions alongside text labels. Native columns wrap in narrower layouts. The CSS is scoped to SupplyIQ's own header markup.

## Workspace guide

| Workspace | Pages and decisions |
|---|---|
| Business Intelligence | **Executive Overview** tracks order activity, GMV, average order value, freight and delivery. **Logistics Analytics** covers service, delay severity, freight, distance and fulfillment stages. **Seller & Product Analytics** ranks eligible sellers and shows category value, demand and Pareto concentration. **Customer Analytics** reports repeat activity, RFM, the retention matrix and satisfaction. **Payment Analytics** shows methods, installments, trends and reconciliation. |
| Advanced Analytics | **Statistical Analysis** compares observed reviews for on-time and late deliveries and displays anomaly flags. **Predictive Analytics** evaluates the existing experimental classifier and seasonal-naive forecast against simple baselines. **Inventory Simulator** uses entered assumptions for safety stock, coverage, reorder point and optional EOQ. |
| Platform | **Data Health** presents snapshot and warehouse validations, pipeline history, coverage and stored benchmarks. **AI & Automated Insights** summarizes the selected aggregate KPIs. Rule-based results carry the **Automated analytical insights** label. Successful nonempty external responses carry the **AI-generated insights** label. |

The state and date filters apply to reports using purchase dates. The cohort heatmap uses the full eligible historical scope and explicitly labels it. Predictive Analytics evaluates the full active snapshot. Inventory Simulator uses its own scenario controls, and Data Health represents the full snapshot. Customer Analytics, Payment Analytics and historical shipment details require the reconciled PostgreSQL warehouse. The public synthetic profile exposes eight pages and aggregate-only downloads.

## Metric and rendering notes

- Executive comparisons require complete calendar months, the same number of prior months, and activity on at least 80% of days in each month for both periods. This is a coverage heuristic. Snapshot boundary months and sparsely observed months can still appear in trends.
- Logistics uses a bundled, public-domain Brazil outline, rendered as an SVG Plotly chart with centroid markers and illustrative lines. The display requires no external map tiles or WebGL. Distance metrics remain straight-line ZIP-centroid estimates. [Natural Earth data](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_admin_0_countries.geojson), [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/).
- Payment differences measure recorded payment minus item price and freight. The available source cannot establish whether a difference represents a refund, fraud, or a financial loss.
- The classifier remains experimental. Its measured historical average precision of 0.03455 fell below the holdout prevalence of 0.03493 across 19,294 orders. Forecast errors compare the seven-day seasonal-naive baseline with last-day naive over the same one-step evaluation window.
- Aggregate queries are cached for three minutes with bounded entries and keys that incorporate profile, connection identity, snapshot version, warehouse version when available, and filters. Report panels query aggregates or narrow datasets. Baselines evaluate on demand and are cached for up to an hour. Order CSVs can be prepared explicitly in local mode.

Public mode always uses rule-based insights without credentials or external AI calls. Local mode offers optional external AI with `OPENAI_API_KEY` and `OPENAI_MODEL`. Missing configuration, empty output, or a request failure uses the built-in brief. External integration has yet to be live-tested.

## Actual application screenshots

These captures were taken in Chrome from the locally running historical app. They show aggregate results derived from Olist data. See the [data attribution and license notice](data-sources.md). A 412-pixel overview viewport was also checked for horizontal page overflow.

![Executive Overview with the historical KPI cards and monthly trends](screenshots/historical-executive-overview.png)

![Logistics Analytics with state lanes and estimates of shipping distance](screenshots/historical-logistics.png)
