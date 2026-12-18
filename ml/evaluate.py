import json

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from app.config import (
    CHURN_EXPLAINER_PATH,
    CHURN_INACTIVITY_DAYS,
    CHURN_MODEL_PATH,
    COLUMNS,
    CUSTOMER_FEATURES_PATH,
    CUSTOMER_SCORES_PATH,
    MODEL_METRICS_PATH,
    MODELS_DIR,
    NBA_CATALOG_PATH,
    PROCESSED_DIR,
    RAW_TRANSACTIONS_PATH,
    RISK_BANDS,
    VALUE_TIERS_PATH,
)
from ml.train_churn import build_labeled_snapshot
from ml.train_value import assign_value_tier, compute_value_scores


def assign_risk_band(prob: float) -> str:
    if prob >= RISK_BANDS["high_min"]:
        return "High"
    if prob >= RISK_BANDS["medium_min"]:
        return "Medium"
    return "Low"


def extract_positive_shap(shap_values) -> np.ndarray:
    if isinstance(shap_values, list):
        return np.asarray(shap_values[1])
    arr = np.asarray(shap_values)
    if arr.ndim == 3:
        return arr[:, :, 1]
    return arr


def precision_at_k(y_true: np.ndarray, y_prob: np.ndarray, frac: float) -> float:
    k = max(1, int(len(y_true) * frac))
    top_idx = np.argsort(y_prob)[::-1][:k]
    return round(float(y_true[top_idx].mean()), 4)


def evaluate_churn_model(churn_artifact: dict, explainer) -> dict:
    c_date = COLUMNS["transaction_date"]
    raw_df = pd.read_csv(RAW_TRANSACTIONS_PATH)
    raw_df[c_date] = pd.to_datetime(raw_df[c_date])

    test_cutoff = pd.Timestamp(churn_artifact["test_cutoff"])
    test_df = build_labeled_snapshot(raw_df, test_cutoff, CHURN_INACTIVITY_DAYS)

    feature_cols = churn_artifact["feature_cols"]
    X_test = test_df[feature_cols]
    y_test = test_df["churned"].to_numpy()
    y_prob = churn_artifact["model"].predict_proba(X_test)[:, 1]

    prob_true, prob_pred = calibration_curve(
        y_test, y_prob, n_bins=8, strategy="quantile"
    )
    shap_matrix = extract_positive_shap(explainer.shap_values(X_test))
    mean_abs_shap = np.abs(shap_matrix).mean(axis=0)

    feat_importance = sorted(
        [
            {"feature": col, "mean_abs_shap": round(float(val), 4)}
            for col, val in zip(feature_cols, mean_abs_shap)
        ],
        key=lambda x: x["mean_abs_shap"],
        reverse=True,
    )

    return {
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_test, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_test, y_prob)), 4),
        "precision_at_k": {
            "top_5_pct": precision_at_k(y_test, y_prob, 0.05),
            "top_10_pct": precision_at_k(y_test, y_prob, 0.10),
            "top_20_pct": precision_at_k(y_test, y_prob, 0.20),
        },
        "calibration_curve": [
            {
                "mean_predicted": round(float(p), 4),
                "fraction_positive": round(float(t), 4),
            }
            for t, p in zip(prob_true, prob_pred)
        ],
        "global_feature_importance": feat_importance,
        "split_info": {
            "proxy_label": f"No transactions in {CHURN_INACTIVITY_DAYS}-day post-cutoff window",
            "train_cutoff": churn_artifact["train_cutoff"],
            "test_cutoff": churn_artifact["test_cutoff"],
            "train_churn_rate": churn_artifact["train_churn_rate"],
            "test_churn_rate": churn_artifact["test_churn_rate"],
            "test_samples": int(len(test_df)),
        },
    }


def precompute_customer_scores(
    features_df: pd.DataFrame,
    churn_artifact: dict,
    explainer,
    value_meta: dict,
    nba_catalog: dict,
) -> pd.DataFrame:
    feature_cols = churn_artifact["feature_cols"]
    X_all = features_df[feature_cols]

    churn_probs = churn_artifact["model"].predict_proba(X_all)[:, 1]
    shap_matrix = extract_positive_shap(explainer.shap_values(X_all))

    # Top 5 SHAP reasons per customer
    top_reasons_list = []
    for row_vals in shap_matrix:
        top_idx = np.argsort(np.abs(row_vals))[::-1][:5]
        reasons = [
            {
                "feature": feature_cols[i],
                "impact": round(float(row_vals[i]), 4),
                "direction": "increases_risk" if row_vals[i] > 0 else "decreases_risk",
            }
            for i in top_idx
        ]
        top_reasons_list.append(json.dumps(reasons))

    value_scores = compute_value_scores(features_df)
    thresholds = value_meta["thresholds"]
    value_tiers = value_scores.apply(lambda s: assign_value_tier(s, thresholds))

    # Score NBA propensities for every product
    nba_probs = {}
    for prod_name, meta in nba_catalog.items():
        art = joblib.load(MODELS_DIR / meta["model_file"])
        nba_probs[prod_name] = art["model"].predict_proba(
            features_df[art["feature_cols"]]
        )[:, 1]

    nba_products = []
    nba_actions = []
    nba_propensities = []
    nba_values = []

    for i in range(len(features_df)):
        best_prod = None
        best_ev = -1.0
        best_prop = 0.0

        for prod_name, meta in nba_catalog.items():
            already_owns = int(features_df.iloc[i][meta["flag_col"]]) == 1
            if already_owns:
                continue
            prop = float(nba_probs[prod_name][i])
            ev = prop * float(meta["expected_annual_value"])
            if ev > best_ev:
                best_ev = ev
                best_prod = prod_name
                best_prop = prop

        if best_prod is None:
            best_prod = "Fee Waiver"
            best_prop = 0.50
            best_ev = best_prop * float(
                nba_catalog["Fee Waiver"]["expected_annual_value"]
            )

        nba_products.append(best_prod)
        nba_actions.append(nba_catalog[best_prod]["action_label"])
        nba_propensities.append(round(best_prop, 4))
        nba_values.append(round(best_ev, 2))

    scores_df = pd.DataFrame(
        {
            "customer_id": features_df[COLUMNS["customer_id"]],
            "churn_probability": np.round(churn_probs, 4),
            "risk_band": [assign_risk_band(p) for p in churn_probs],
            "value_score": value_scores,
            "value_tier": value_tiers,
            "value_at_risk": np.round(churn_probs * value_scores, 2),
            "top_reasons_json": top_reasons_list,
            "nba_product": nba_products,
            "next_best_action": nba_actions,
            "nba_propensity": nba_propensities,
            "nba_expected_value": nba_values,
        }
    )
    return scores_df


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    features_df = pd.read_parquet(CUSTOMER_FEATURES_PATH)
    churn_artifact = joblib.load(CHURN_MODEL_PATH)
    explainer = joblib.load(CHURN_EXPLAINER_PATH)

    with open(VALUE_TIERS_PATH, "r", encoding="utf-8") as f:
        value_meta = json.load(f)
    with open(NBA_CATALOG_PATH, "r", encoding="utf-8") as f:
        nba_catalog = json.load(f)

    metrics = evaluate_churn_model(churn_artifact, explainer)
    metrics["nba_catalog"] = nba_catalog

    with open(MODEL_METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    scores_df = precompute_customer_scores(
        features_df, churn_artifact, explainer, value_meta, nba_catalog
    )
    scores_df.to_parquet(CUSTOMER_SCORES_PATH, index=False)

    print(
        f"Evaluation complete -> {MODEL_METRICS_PATH}\n"
        f"  ROC-AUC={metrics['roc_auc']} | PR-AUC={metrics['pr_auc']} | "
        f"Brier={metrics['brier_score']} | P@10%={metrics['precision_at_k']['top_10_pct']}\n"
        f"Precomputed {len(scores_df):,} customer scores -> {CUSTOMER_SCORES_PATH}\n"
        f"  Risk bands: {scores_df['risk_band'].value_counts().to_dict()}\n"
        f"  Total Value-at-Risk: ${scores_df['value_at_risk'].sum():,.2f}"
    )


if __name__ == "__main__":
    main()
