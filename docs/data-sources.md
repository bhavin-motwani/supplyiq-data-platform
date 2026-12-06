# Data sources and attribution

## Olist historical data

Olist, *Brazilian E-Commerce Public Dataset by Olist*, distributed through Kaggle. Kaggle lists the dataset under Creative Commons Attribution–NonCommercial–ShareAlike 4.0 International (CC BY-NC-SA 4.0). [Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · [Publisher metadata](https://www.kaggle.com/api/v1/datasets/view/olistbr/brazilian-ecommerce) · [License terms](https://creativecommons.org/licenses/by-nc-sa/4.0/)

Download the nine source CSVs from Kaggle for local historical use. SupplyIQ transforms them into typed staging tables, dimensions and facts, and calculates aggregate KPIs, order-grain metrics, and geographic summaries. The verified historical screenshots in [the dashboard guide](dashboard.md) show those transformed aggregate results and credit Olist through this notice. Olist-derived content shown in those screenshots is shared under CC BY-NC-SA 4.0. The project keeps source CSVs, row-level exports, database files, and backups out of Git.

## Map outline

The bundled [Brazil outline](../supplyiq/assets/brazil.geojson) is the Brazil geometry extracted from Natural Earth's 1:110m Admin 0 country boundaries. Natural Earth releases its vector data into the public domain. Shipment lanes and distance measures are SupplyIQ calculations derived from the Olist snapshot. [Natural Earth source](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_admin_0_countries.geojson) · [Terms of use](https://www.naturalearthdata.com/about/terms-of-use/)

## Distribution and software licenses

The public demo uses synthetic records. The repository screenshots show Olist-derived aggregates without row-level identifiers, individual reviews, or detailed ZIP coordinates. Aggregation alone does not remove license obligations or disclosure risks. Distribution of Olist-derived data requires review of the intended use and terms, appropriate attribution and change notices, and ShareAlike where applicable. Low-count groups and reconciliation with the warehouse also require review.

Python dependencies are installed from upstream with their license notices. Direct-package metadata includes Apache-2.0 (Streamlit), MIT (Plotly, SQLAlchemy and FastAPI), BSD-family terms (pandas, SciPy and scikit-learn), and LGPL-3.0-only (psycopg). SupplyIQ does not bundle those distributions in Git. No project-wide software license has been selected. The Olist and Natural Earth terms apply to their respective materials.
