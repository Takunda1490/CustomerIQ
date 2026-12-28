"""Administrative operations for regenerating/importing data and reloading the app.

Runs the offline ML pipeline (generate -> build features -> train -> evaluate) and
replaces the in-memory datasets/models so the running application reflects the new
data without a full process restart.
"""

import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import (
    CUSTOMER_FEATURES_PATH,
    CUSTOMER_SCORES_PATH,
    MODEL_METRICS_PATH,
    RAW_TRANSACTIONS_PATH,
)
from app.core.data_loader import (
    load_features,
    load_metrics,
    load_scores,
)
from app.core.model_loader import load_artifacts


def _run_pipeline() -> dict[str, Any]:
    """Run the full offline pipeline in-process and return a summary."""
    import ml.build_features
    import ml.evaluate
    import ml.generate_data
    import ml.train_churn
    import ml.train_nba
    import ml.train_value

    ml.generate_data.main()
    ml.build_features.main()
    ml.train_churn.main()
    ml.train_value.main()
    ml.train_nba.main()
    ml.evaluate.main()

    return {
        "transactions": int(len(pd.read_csv(RAW_TRANSACTIONS_PATH))),
        "customers": int(pd.read_parquet(CUSTOMER_FEATURES_PATH).shape[0]),
    }


def _reload_state(app) -> dict[str, Any]:
    """Reload datasets/models/metrics into the running app's state."""
    app.state.models = load_artifacts()
    app.state.features = load_features()
    app.state.scores = load_scores()
    app.state.metrics = load_metrics()
    return {
        "customers_loaded": int(len(app.state.scores)),
        "roc_auc": app.state.metrics.get("roc_auc"),
    }


def regenerate_synthetic(app) -> dict[str, Any]:
    """Overwrite raw/processed/model artifacts with fresh synthetic data and reload."""
    summary = _run_pipeline()
    reloaded = _reload_state(app)
    summary["status"] = "regenerated"
    summary.update(reloaded)
    return summary


def import_transactions(app, raw_df: pd.DataFrame) -> dict[str, Any]:
    """Persist an uploaded/provided raw transactions CSV and rebuild everything."""
    RAW_PATH = RAW_TRANSACTIONS_PATH
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw_df.to_csv(RAW_PATH, index=False)

    summary = _run_pipeline()
    reloaded = _reload_state(app)
    summary["status"] = "imported"
    summary["source"] = "upload"
    summary.update(reloaded)
    return summary


def read_raw_csv(file_path: Path | str) -> pd.DataFrame:
    return pd.read_csv(file_path)


def backup_current() -> dict[str, str]:
    """Optional: no-op placeholder to keep the API surface explicit."""
    return {}
