import json

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.config import (
    CUSTOMER_FEATURES_PATH,
    MODELS_DIR,
    NBA_CATALOG_PATH,
    PRODUCT_CATALOG,
)
from ml.build_features import product_flag_col
from ml.train_churn import CHURN_FEATURE_COLS

BASE_NBA_FEATURES = [c for c in CHURN_FEATURE_COLS if c != "product_count"]


def product_slug(product_name: str) -> str:
    return product_name.lower().replace(" ", "_")


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    features_df = pd.read_parquet(CUSTOMER_FEATURES_PATH)

    all_flag_cols = [product_flag_col(p) for p in PRODUCT_CATALOG]
    catalog_summary = {}

    for prod_name, meta in PRODUCT_CATALOG.items():
        slug = product_slug(prod_name)
        target_col = product_flag_col(prod_name)
        other_flags = [c for c in all_flag_cols if c != target_col]
        model_cols = BASE_NBA_FEATURES + other_flags

        X = features_df[model_cols]
        y = features_df[target_col]

        pipeline = Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000, class_weight="balanced", random_state=42
                    ),
                ),
            ]
        )

        cv_auc = None
        if y.nunique() == 2 and y.value_counts().min() >= 3:
            cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
            scores = cross_val_score(pipeline, X, y, cv=cv, scoring="roc_auc")
            cv_auc = round(float(scores.mean()), 4)

        pipeline.fit(X, y)

        model_filename = f"nba_{slug}.joblib"
        model_path = MODELS_DIR / model_filename
        joblib.dump(
            {
                "product": prod_name,
                "flag_col": target_col,
                "feature_cols": model_cols,
                "model": pipeline,
                "cv_auc": cv_auc,
            },
            model_path,
        )

        catalog_summary[prod_name] = {
            "slug": slug,
            "flag_col": target_col,
            "action_label": meta["action_label"],
            "expected_annual_value": meta["expected_annual_value"],
            "model_file": model_filename,
            "adoption_rate": round(float(y.mean()), 4),
            "cv_auc": cv_auc,
        }

        print(
            f"  {prod_name:<18} | adoption={y.mean():.1%} | "
            f"cv_auc={cv_auc if cv_auc is not None else 'N/A'} -> {model_filename}"
        )

    with open(NBA_CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(catalog_summary, f, indent=2)

    print(f"Saved NBA catalog -> {NBA_CATALOG_PATH}")


if __name__ == "__main__":
    main()