from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
MODELS_DIR = DATA_DIR / "models"
FRONTEND_DIR = BASE_DIR / "frontend"

# Data & artifact file paths
RAW_TRANSACTIONS_PATH = RAW_DIR / "transactions.csv"
CUSTOMER_FEATURES_PATH = PROCESSED_DIR / "customer_features.parquet"
CUSTOMER_SCORES_PATH = PROCESSED_DIR / "customer_scores.parquet"
MODEL_METRICS_PATH = PROCESSED_DIR / "model_metrics.json"

CHURN_MODEL_PATH = MODELS_DIR / "churn_model.joblib"
CHURN_EXPLAINER_PATH = MODELS_DIR / "churn_explainer.joblib"
VALUE_TIERS_PATH = MODELS_DIR / "value_tiers.json"
NBA_CATALOG_PATH = MODELS_DIR / "nba_catalog.json"

# Dataset column mapping (update here if raw dataset schema changes)
COLUMNS = {
    "customer_id": "customer_id",
    "transaction_id": "transaction_id",
    "transaction_date": "transaction_date",
    "amount": "amount",
    "product": "product",
    "channel": "channel",
    "tenure_months": "tenure_months",
    "support_tickets": "support_tickets",
}

# Churn & Risk Band configuration
CHURN_INACTIVITY_DAYS = 90
RISK_BANDS = {
    "high_min": 0.65,
    "medium_min": 0.35,
}

# Value Tiers (ordered highest to lowest)
VALUE_TIER_NAMES = ["Platinum", "Gold", "Silver", "Bronze"]

# Product catalog for Next-Best-Action (NBA) propensity + expected value
PRODUCT_CATALOG = {
    "Savings Vault": {
        "action_label": "Offer High-Yield Savings Vault",
        "expected_annual_value": 450.0,
    },
    "Credit Card Plus": {
        "action_label": "Pitch Cashback Credit Card Plus",
        "expected_annual_value": 620.0,
    },
    "Wealth Advisory": {
        "action_label": "Schedule Wealth Advisory Review",
        "expected_annual_value": 1400.0,
    },
    "Personal Loan": {
        "action_label": "Pre-approve Low-Rate Personal Loan",
        "expected_annual_value": 850.0,
    },
    "Fee Waiver": {
        "action_label": "Apply 6-Month Loyalty Fee Waiver",
        "expected_annual_value": 300.0,
    },
}

DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100
