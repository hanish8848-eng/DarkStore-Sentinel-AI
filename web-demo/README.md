# DarkStore Sentinel AI — hosted demo
Browser-only deployment of the React dashboard from https://github.com/hanish8848-eng/DarkStore-Sentinel-AI. Python-generated synthetic forecasts are embedded; the browser recalculates inventory/expiry/transfer scenarios and keeps simulated approvals in localStorage. No FastAPI server, external LLM, live retail data, CSV ingestion or shared SQLite DB in this hosted demo. The full Python project is available on GitHub.

## Wholesale observations

The public site includes 40 selected historical public AGMARKNET-derived observations (22–28 Dec 2026) attributed per row to DataKhoj and KhetiSetu. Source reporting units are retained; DataKhoj did not disclose row units. This is a dated snapshot, not a live API or retailer data. Browser-local CSV import supports OGD's encoded price headers and lets the operator specify units, filter and export observations. No API key or customer data is required.
