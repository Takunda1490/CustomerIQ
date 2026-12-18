import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import (
    CUSTOMER_FEATURES_PATH,
    CUSTOMER_SCORES_PATH,
    MODEL_METRICS_PATH,
)


def load_features(path: Path | str = CUSTOMER_FEATURES_PATH) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Features file not found: {p}")
    return pd.read_parquet(p)


def load_scores(path: Path | str = CUSTOMER_SCORES_PATH) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Scores file not found: {p}")
    return pd.read_parquet(p)


def load_metrics(path: Path | str = MODEL_METRICS_PATH) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Metrics file not found: {p}")
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)
