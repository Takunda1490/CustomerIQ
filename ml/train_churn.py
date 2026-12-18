import joblib
import pandas as pd
import shap
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier

from app.config import (
    CHURN_EXPLAINER_PATH,
    CHURN_INACTIVITY_DAYS,
    CHURN_MODEL_PATH,
    COLUMNS,
    MODELS_DIR,
    RAW_TRANSACTIONS_PATH,
)
from ml.build_features import build_customer_features

CHURN_FEATURE_COLS = [
    "recency_days",
    "txn_count_total",
    "txn_count_30d",
    "txn_count_90d",
    "txn_count_prev_90d",
    "freq_ratio_90d",
    "total_spend",
    "avg_amount",
    "max_amount",
    "spend_std",
    "spend_90d",
    "spend_prev_90d",
    "spend_ratio_90d",
    "active_months",
    "product_count",
    "digital_share",
    "tenure_months",
    "support_tickets",
]


def build_labeled_snapshot(
    raw_df: pd.DataFrame, cutoff_date: pd.Timestamp, horizon_days: int
) -> pd.DataFrame:
    c_id = COLUMNS["customer_id"]
    c_date = COLUMNS["transaction_date"]

    hist = raw_df[raw_df[c_date] <= cutoff_date]
    future_end = cutoff_date + pd.Timedelta(days=horizon_days)
    future = raw_df[(raw_df[c_date] > cutoff_date) & (raw_df[c_date] <= future_end)]

    feats = build_customer_features(hist, reference_date=cutoff_date)
    active_in_future = set(future[c_id].unique())
    feats["churned"] = (~feats[c_id].isin(active_in_future)).astype(int)
    return feats


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    c_date = COLUMNS["transaction_date"]

    raw_df = pd.read_csv(RAW_TRANSACTIONS_PATH)
    raw_df[c_date] = pd.to_datetime(raw_df[c_date])
    max_date = raw_df[c_date].max()

    test_cutoff = max_date - pd.Timedelta(days=CHURN_INACTIVITY_DAYS)
    train_cutoff = test_cutoff - pd.Timedelta(days=CHURN_INACTIVITY_DAYS)

    train_df = build_labeled_snapshot(raw_df, train_cutoff, CHURN_INACTIVITY_DAYS)
    test_df = build_labeled_snapshot(raw_df, test_cutoff, CHURN_INACTIVITY_DAYS)

    X_train, y_train = train_df[CHURN_FEATURE_COLS], train_df["churned"]
    X_test, y_test = test_df[CHURN_FEATURE_COLS], test_df["churned"]

    xgb_params = {
        "n_estimators": 200,
        "max_depth": 4,
        "learning_rate": 0.05,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
        "random_state": 42,
        "eval_metric": "logloss",
    }

    calibrated_model = CalibratedClassifierCV(
        estimator=XGBClassifier(**xgb_params),
        method="sigmoid",
        cv=3,
    )
    calibrated_model.fit(X_train, y_train)

    # Fit a single XGBoost model on full training snapshot for SHAP explanations
    base_model = XGBClassifier(**xgb_params)
    base_model.fit(X_train, y_train)
    explainer = shap.TreeExplainer(base_model)

    # Sanity-check SHAP & out-of-time AUC
    _ = explainer.shap_values(X_test.iloc[:5])
    test_probs = calibrated_model.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, test_probs)

    artifact = {
        "model": calibrated_model,
        "base_model": base_model,
        "feature_cols": CHURN_FEATURE_COLS,
        "train_cutoff": str(train_cutoff.date()),
        "test_cutoff": str(test_cutoff.date()),
        "train_churn_rate": round(float(y_train.mean()), 4),
        "test_churn_rate": round(float(y_test.mean()), 4),
    }

    joblib.dump(artifact, CHURN_MODEL_PATH)
    joblib.dump(explainer, CHURN_EXPLAINER_PATH)

    print(
        f"Train snapshot ({train_cutoff.date()}): n={len(train_df):,}, churn={y_train.mean():.1%}\n"
        f"Test snapshot  ({test_cutoff.date()}): n={len(test_df):,}, churn={y_test.mean():.1%}\n"
        f"Out-of-time ROC-AUC: {auc:.4f}\n"
        f"Saved model -> {CHURN_MODEL_PATH}\n"
        f"Saved explainer -> {CHURN_EXPLAINER_PATH}"
    )


if __name__ == "__main__":
    main()
