import json
from pathlib import Path
from typing import Any

import joblib

from app.config import (
    CHURN_EXPLAINER_PATH,
    CHURN_MODEL_PATH,
    MODELS_DIR,
    NBA_CATALOG_PATH,
    VALUE_TIERS_PATH,
)


def load_artifacts(models_dir: Path | str = MODELS_DIR) -> dict[str, Any]:
    base = Path(models_dir)
    if not CHURN_MODEL_PATH.exists() or not NBA_CATALOG_PATH.exists():
        raise FileNotFoundError(
            "Trained model artifacts not found. Run the offline ML pipeline first."
        )

    with open(VALUE_TIERS_PATH, "r", encoding="utf-8") as f:
        value_tiers = json.load(f)

    with open(NBA_CATALOG_PATH, "r", encoding="utf-8") as f:
        nba_catalog = json.load(f)

    nba_models = {}
    for prod_name, meta in nba_catalog.items():
        nba_models[prod_name] = joblib.load(base / meta["model_file"])

    return {
        "churn_model": joblib.load(CHURN_MODEL_PATH),
        "churn_explainer": joblib.load(CHURN_EXPLAINER_PATH),
        "value_tiers": value_tiers,
        "nba_catalog": nba_catalog,
        "nba_models": nba_models,
    }
