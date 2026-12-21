# CustomerIQ

CustomerIQ is a single-machine, offline-safe customer retention and revenue intelligence platform built with **FastAPI**, **XGBoost**, **SHAP**, and a modern banking dashboard in **plain HTML/CSS/JavaScript**.

It goes beyond a raw churn probability by combining:
- **Explainable Churn Risk (XGBoost + Calibrated Probabilities + SHAP):** Out-of-time trained churn risk scoring with per-customer top risk drivers.
- **CLV Proxy & Value Tiers:** Annualized value scoring segmented into `Platinum`, `Gold`, `Silver`, and `Bronze` tiers with **Value-at-Risk (VaR)** prioritization.
- **Next-Best-Action (NBA) Engine:** Per-product propensity models (`LogisticRegression` pipelines) ranking the highest-expected-value cross-sell or retention action per account.
- **Guardrailed Insight Copilot:** Deterministic, template-driven business insights grounded directly in portfolio metrics (no external LLM API key required).
- **Campaign ROI Simulator:** Interactive simulation of targeted retention lift, cross-sell upside, outreach cost, and net ROI multiple.

---

## Project Structure

```text
CustomerIQ/
├── app/
│   ├── main.py                # FastAPI entrypoint, startup artifact loader, static mount
│   ├── config.py              # Paths, column mappings, risk/value constants, product catalog
│   ├── api/                   # REST endpoints (customers, churn, value, nba, insights, roi)
│   ├── core/                  # Startup model & Parquet data loaders
│   ├── schemas/               # Pydantic request/response schemas
│   └── services/              # Business logic & aggregations
├── frontend/
│   ├── index.html             # Executive Portfolio Overview
│   ├── analyst.html           # Risk & Model Analyst (metrics, calibration, SHAP drill-down)
│   ├── actions.html           # RM Action Queue, CSV export & ROI Simulator
│   ├── css/                   # Design tokens & banking dashboard styles
│   └── js/                    # API fetch wrappers & page controllers
│       ├── api.js             # API fetch wrappers & fmt helpers
│       ├── dataManager.js     # Data generate/import modal (admin endpoints)
│       ├── executive.js       # Executive Overview controller
│       ├── analyst.js         # Analyst dashboard controller
│       └── actions.js         # RM Actions controller
├── ml/
│   ├── generate_data.py       # Synthetic banking transaction generator
│   ├── build_features.py      # RFM, behavioral trend & product-holding feature pipeline
│   ├── train_churn.py         # Time-based split, calibrated XGBoost & SHAP TreeExplainer
│   ├── train_value.py         # Annualized CLV proxy & quantile tier thresholds
│   ├── train_nba.py           # Per-product propensity pipelines & catalog
│   └── evaluate.py            # Out-of-time metrics & precomputed customer_scores.parquet
├── data/
│   ├── raw/                   # Raw transactions CSV
│   ├── processed/             # customer_features.parquet, customer_scores.parquet, model_metrics.json
│   └── models/                # Trained .joblib models & tier/NBA JSON metadata
└── requirements.txt
```

---

## Setup & Run Instructions

### 1. Create Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run the Offline ML Pipeline

Run once from the project root before starting the server:

```powershell
python -m ml.generate_data
python -m ml.build_features
python -m ml.train_churn
python -m ml.train_value
python -m ml.train_nba
python -m ml.evaluate
```

> **Note:** To use your own transaction dataset instead of synthetic data, place your CSV at `data/raw/transactions.csv` and update `COLUMNS` in `app/config.py`.

### 3. Start the Web Application

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open in your browser:
- **Executive Overview:** `http://localhost:8000/`
- **Risk & Model Analyst:** `http://localhost:8000/analyst.html`
- **RM Actions & ROI Simulator:** `http://localhost:8000/actions.html`
- **Swagger / OpenAPI Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/health`

---

## Key API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Startup status, customer count, and out-of-time ROC-AUC |
| `GET` | `/api/customers` | Paginated, filterable customer list (`risk_band`, `value_tier`, `search`, `sort_by`) |
| `GET` | `/api/customers/{id}` | Customer drill-down with SHAP reasons, behavioral features & NBA |
| `GET` | `/api/churn/summary` | Aggregate churn stats, Value-at-Risk breakdown & model validation metrics |
| `GET` | `/api/churn/scores` | Top-K highest churn risk accounts |
| `GET` | `/api/value/segments` | Portfolio CLV & risk distribution across value tiers |
| `GET` | `/api/nba/recommendations` | Prioritized Next-Best-Action outreach queue |
| `GET` | `/api/insights` | Guardrailed portfolio insights from `insight_service.py` |
| `POST` | `/api/roi/simulate` | Campaign ROI simulation for a selected cohort |
| `POST` | `/api/admin/reset-data` | Regenerate synthetic data and retrain all models (replaces existing data) |
| `POST` | `/api/admin/import-data` | Upload a transactions CSV, replace data, and retrain all models |

---

## Data Management (Import / Generate)

The Executive Overview page exposes a **Data** button in the topbar (next to "API Docs") that opens a modal with two options:

### Generate New Data
One-click regeneration of synthetic transactions. Calls `POST /api/admin/reset-data`, which:
- Overwrites `data/raw/transactions.csv` with fresh synthetic data
- Runs the full ML pipeline (generate → build features → train churn/value/nba → evaluate)
- Reloads in-memory models/features/scores without a server restart

### Import CSV File
Drag-and-drop or click-to-browse a transactions CSV. Calls `POST /api/admin/import-data`, which:
- Accepts a multipart file upload
- Validates required columns: `customer_id`, `transaction_date`, `amount`
- Persists the upload to `data/raw/transactions.csv`
- Runs the full ML pipeline and reloads in-memory state

### Behavior
- A progress spinner + status message displays while the pipeline runs (model retraining takes some time).
- On success, a confirmation shows the customer/transaction count and the page **auto-reloads** so charts and KPIs reflect the new data.
- On error, an error callout is displayed in the modal.
- The "Last refreshed" timestamp is persisted in `localStorage` and shown in the modal.

### CSV Requirements
Uploaded CSVs must include at minimum these columns:
- `customer_id`
- `transaction_date`
- `amount`

Additional columns are supported and fed into the feature pipeline as available.
