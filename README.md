# DarkStore Sentinel AI

**Explainable demand forecasting and human-in-the-loop replenishment for Indian quick-commerce operations.**

Portfolio project by [Hanish P.](https://github.com/hanish8848-eng) · Independent prototype, not affiliated with Blinkit or Zepto.

## Problem

Dark stores must balance availability, short shelf life and constrained inventory. This decision-support prototype forecasts observed product demand, estimates stockout and expiry risk, proposes a bounded transfer/reorder split, and records a human decision. It does not connect to any retailer's internal systems or perform purchases.

## Features

- React/Vite operations workspace, FastAPI REST API, SQLite decision history.
- 28-day daily forecasts using seasonal naive, moving average and Ridge regression; chronological validation chooses the model and a separate holdout reports MAE, RMSE and WAPE.
- Adjustable on-hand stock, inbound quantity, lead time, safety days and review horizon.
- First-expiring-first-out expiry risk estimate; hypothetical donor stock minus protected reserve determines the transfer quantity, then a purchase remainder.
- Plan fingerprint and stale/duplicate approval rejection; no external execution.
- Optional LLM reviewing derived scenario values only. Deterministic recommendations work without keys.
- CSV ingestion for third-party Blinkit-labeled order data and separate AGMARKNET wholesale price observations.
- Docker, automated API/model/import tests, and GitHub Actions.

## Start on MacBook

Install Python 3.11 or 3.12 and Node.js 22 (or use Docker Desktop). Unzip, open Terminal and enter the project directory.

```bash
cd DarkStore-Sentinel-AI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and API docs at http://127.0.0.1:8000/docs.
Select a product/store, adjust inventory and expiry, run the forecast, enter a reason and approve or reject the draft. The wholesale price page is empty until a CSV is imported. In demo mode the 18 product/store histories, retail prices and all stock inputs are fictional.

### Docker

```bash
mkdir -p data/processed
docker compose up --build
```

Open http://127.0.0.1:8000. The audit database is kept in a named volume. On MacBook with Apple Silicon native images are supported where dependencies supply ARM wheels; Docker was not run in the development environment.

## Data and provenance

| Source | Use | Status |
|---|---|---|
| Built-in synthetic series | Runnable demo, not performance evidence | Included |
| [Third-party Blinkit-labeled CSV dataset on Hugging Face](https://huggingface.co/datasets?search=blinkit) | Optional aggregation of observed item orders | Not bundled; provenance and license must be verified before use |
| [AGMARKNET / data.gov.in wholesale prices](https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi) | Separate wholesale price observations | User-supplied official CSV; no live feed configured |

No internal Blinkit/Zepto sales, private inventory, live pricing or actual company KPIs are included. A public dataset bearing the company's name does not establish company authenticity. Use data only with authorization and appropriate license. Do not redistribute raw customer data.

### Import order CSVs

Download authorized files separately and place them under a private local folder, e.g. data/raw/blinkit:

- blinkit_orders.csv: order_id, order_date (or order_timestamp/order_datetime/created_at/order_time); optional store_id/dark_store_id/warehouse_id and order_status/status.
- blinkit_order_items.csv: order_id, product_id, quantity; optional unit_price.
- blinkit_products.csv (optional): product_id, product_name, category.

```bash
python scripts/import_blinkit.py --folder data/raw/blinkit --limit 60
```

Restart FastAPI. Orders are joined by ID and aggregated by product, explicit store ID, and calendar day. Customer identifiers and addresses are not saved. If store is unavailable, sales are pooled and labeled not-specified. If status exists, only delivered/completed/fulfilled orders are counted. The top series are selected by total observed units; no-order days are assumed zero. Price is median observed unit price, not procurement cost. At least 112 days of history are required. Missing source days and stockout-censored demand cannot be repaired automatically; validate completeness first. Dataset availability and schema can vary.

### Import wholesale data

Download the official CSV and verify its declared price unit. Required headers: State, District, Market, Commodity, Arrival_Date, Modal_Price (case-insensitive, spaces accepted). For example, only if the source confirms INR/quintal:

```bash
python scripts/import_mandi.py --file data/raw/mandi.csv --unit "INR/quintal"
```

The most recent observation date is shown with median modal prices per market and commodity, up to 500 groups. No wholesale/retail comparison or currency conversion is inferred. The CSV is not fetched live, and the declared origin is not independently authenticated by the app.

## Architecture

```mermaid
flowchart LR
  A[Authorized order CSV or synthetic demo] --> B[Daily item-store aggregation]
  B --> C[Chronological forecasting and holdout]
  C --> D[Stockout and expiry simulation]
  E[Operator scenario inputs] --> D
  D --> F[Transfer and purchase draft]
  F --> G[Human review]
  G --> H[(SQLite audit)]
  I[AGMARKNET CSV] --> J[Separate price dashboard]
```

The initial training set excludes the last 56 days; model selection uses the next 28 days and performance is measured on the final 28 days. This is a per-series historical evaluation, not a generalized causal performance guarantee. A final model fitted on all observations predicts the following 28 days.

The target is forecast demand through lead and review periods plus average demand times safety days. Expected expiry loss increases estimated need. Donor transfer is capped at both need and hypothetical stock over reserve. An order cannot prevent shortages before its arrival. Forecasts are point estimates; actual store capacity, transit costs, batch-level expiry, delivery ETAs, service-level constraints and stockout censoring are not modeled. The donor is a hypothetical scenario, not an actual cross-store allocation. Retail-value proxy is not profit or purchase cost.

## Optional AI coach

Set OPENAI_API_KEY in your local shell if you want external AI suggestions; otherwise the UI reports no key configured. Optional OPENAI_MODEL overrides the default model. This sends derived aggregate scenario values, not raw CSVs, item identifiers, customer data or audit notes. Provider access may incur charges. Treat generated advice as unverified; it cannot approve or execute actions. Never commit secrets.

## Test and develop

```bash
python -m unittest discover -s tests -v
cd frontend && npm run build
```

Run CI automatically on push or pull request. API routes: GET /api/catalog, /api/market, /api/audit, /api/health; POST /api/plan, /api/decision, /api/coach. Local single-user prototype: no authentication, tenant isolation or production deployment controls. Keep the server bound to localhost; add authentication, rate limits, role-based approval and persistent managed storage before deployment.

## Resume description

Built an explainable quick-commerce inventory decision-support prototype using React, FastAPI, scikit-learn and SQLite, with chronological forecast evaluation, expiry-risk simulation, bounded stock-transfer recommendations and auditable human approvals. Implemented optional privacy-minimized LLM review and configurable third-party order/wholesale CSV ingestion.
