import json
from typing import Any

import numpy as np
import pandas as pd

from app.config import RISK_BANDS
from app.schemas.churn import (
    ChurnScoreItem,
    ChurnScoresResponse,
    ChurnSummary,
    RiskBandStats,
)
from app.schemas.customer import (
    CustomerDetail,
    CustomerListResponse,
    CustomerLiveScoreRequest,
    CustomerLiveScoreResponse,
    CustomerSummary,
    ShapReason,
)


def _filter_scores(
    scores_df: pd.DataFrame,
    risk_band: str | None = None,
    value_tier: str | None = None,
    search: str | None = None,
) -> pd.DataFrame:
    df = scores_df
    if risk_band and risk_band != "All":
        df = df[df["risk_band"] == risk_band]
    if value_tier and value_tier != "All":
        df = df[df["value_tier"] == value_tier]
    if search:
        q = search.strip().lower()
        if q:
            df = df[df["customer_id"].str.lower().str.contains(q, na=False)]
    return df


def list_customers(
    scores_df: pd.DataFrame,
    risk_band: str | None = None,
    value_tier: str | None = None,
    search: str | None = None,
    sort_by: str = "value_at_risk",
    page: int = 1,
    page_size: int = 25,
) -> CustomerListResponse:
    df = _filter_scores(
        scores_df, risk_band=risk_band, value_tier=value_tier, search=search
    )
    allowed_sorts = {
        "value_at_risk",
        "churn_probability",
        "value_score",
        "nba_expected_value",
        "customer_id",
    }
    col = sort_by if sort_by in allowed_sorts else "value_at_risk"
    ascending = col == "customer_id"
    df = df.sort_values(col, ascending=ascending)

    total = len(df)
    start = (page - 1) * page_size
    page_df = df.iloc[start : start + page_size]

    items = [
        CustomerSummary(
            customer_id=row["customer_id"],
            churn_probability=float(row["churn_probability"]),
            risk_band=row["risk_band"],
            value_tier=row["value_tier"],
            value_score=float(row["value_score"]),
            value_at_risk=float(row["value_at_risk"]),
            next_best_action=row["next_best_action"],
            nba_expected_value=float(row["nba_expected_value"]),
        )
        for _, row in page_df.iterrows()
    ]
    return CustomerListResponse(
        total=total, page=page, page_size=page_size, items=items
    )


def get_customer_detail(
    customer_id: str,
    scores_df: pd.DataFrame,
    features_df: pd.DataFrame,
) -> CustomerDetail | None:
    score_match = scores_df[scores_df["customer_id"] == customer_id]
    if score_match.empty:
        return None
    s = score_match.iloc[0]

    feat_match = features_df[features_df["customer_id"] == customer_id]
    raw_features: dict[str, float | int] = {}
    if not feat_match.empty:
        row_dict = feat_match.iloc[0].to_dict()
        row_dict.pop("customer_id", None)
        raw_features = {
            k: (
                int(v)
                if isinstance(v, (int,)) or str(v).isdigit()
                else round(float(v), 4)
            )
            for k, v in row_dict.items()
        }

    reasons = [ShapReason(**item) for item in json.loads(s["top_reasons_json"])]

    return CustomerDetail(
        customer_id=s["customer_id"],
        churn_probability=float(s["churn_probability"]),
        risk_band=s["risk_band"],
        value_tier=s["value_tier"],
        value_score=float(s["value_score"]),
        value_at_risk=float(s["value_at_risk"]),
        top_reasons=reasons,
        next_best_action=s["next_best_action"],
        nba_expected_value=float(s["nba_expected_value"]),
        nba_product=s["nba_product"],
        nba_propensity=float(s["nba_propensity"]),
        features=raw_features,
    )


def get_churn_summary(
    scores_df: pd.DataFrame, model_metrics: dict[str, Any]
) -> ChurnSummary:
    total = len(scores_df)
    counts = scores_df["risk_band"].value_counts().to_dict()
    high_count = int(counts.get("High", 0))
    med_count = int(counts.get("Medium", 0))
    low_count = int(counts.get("Low", 0))

    hv_df = scores_df[scores_df["value_tier"].isin(["Platinum", "Gold"])]
    hv_churn_rate = (
        float((hv_df["risk_band"] == "High").mean()) if not hv_df.empty else 0.0
    )

    breakdown = []
    for band in ["High", "Medium", "Low"]:
        sub = scores_df[scores_df["risk_band"] == band]
        n = len(sub)
        breakdown.append(
            RiskBandStats(
                risk_band=band,
                customer_count=n,
                share_pct=round((n / total) * 100, 1) if total else 0.0,
                avg_churn_probability=round(float(sub["churn_probability"].mean()), 4)
                if n
                else 0.0,
                total_value_at_risk=round(float(sub["value_at_risk"].sum()), 2)
                if n
                else 0.0,
            )
        )

    high_df = scores_df[scores_df["risk_band"] == "High"]

    return ChurnSummary(
        total_customers=total,
        high_risk_count=high_count,
        medium_risk_count=med_count,
        low_risk_count=low_count,
        avg_churn_probability=round(float(scores_df["churn_probability"].mean()), 4)
        if total
        else 0.0,
        high_value_churn_rate=round(hv_churn_rate, 4),
        total_value_at_risk=round(float(scores_df["value_at_risk"].sum()), 2),
        high_risk_value_at_risk=round(float(high_df["value_at_risk"].sum()), 2),
        risk_band_breakdown=breakdown,
        model_metrics=model_metrics,
    )


def get_top_churn_scores(
    scores_df: pd.DataFrame,
    risk_band: str | None = None,
    top_k: int = 50,
) -> ChurnScoresResponse:
    df = _filter_scores(scores_df, risk_band=risk_band)
    df = df.sort_values("churn_probability", ascending=False).head(top_k)

    items = [
        ChurnScoreItem(
            customer_id=row["customer_id"],
            churn_probability=float(row["churn_probability"]),
            risk_band=row["risk_band"],
            value_tier=row["value_tier"],
            value_score=float(row["value_score"]),
            value_at_risk=float(row["value_at_risk"]),
        )
        for _, row in df.iterrows()
    ]
    return ChurnScoresResponse(total=len(items), items=items)


def _assign_risk_band(prob: float) -> str:
    if prob >= RISK_BANDS["high_min"]:
        return "High"
    if prob >= RISK_BANDS["medium_min"]:
        return "Medium"
    return "Low"


def _assign_value_tier(score: float, thresholds: dict[str, float]) -> str:
    if score >= thresholds["Platinum"]:
        return "Platinum"
    if score >= thresholds["Gold"]:
        return "Gold"
    if score >= thresholds["Silver"]:
        return "Silver"
    return "Bronze"


def _extract_row_shap(shap_values) -> np.ndarray:
    if isinstance(shap_values, list):
        return np.asarray(shap_values[1])[0]
    arr = np.asarray(shap_values)
    if arr.ndim == 3:
        return arr[0, :, 1]
    return arr[0]


def score_customer_live(
    customer_id: str,
    payload: CustomerLiveScoreRequest,
    features_df: pd.DataFrame,
    models: dict[str, Any],
) -> CustomerLiveScoreResponse | None:
    feat_match = features_df[features_df["customer_id"] == customer_id]
    if feat_match.empty:
        return None

    row_df = feat_match.iloc[[0]].copy()
    applied: dict[str, float | int] = {}

    overrides = payload.model_dump(exclude_none=True)
    if "spend_90d" in overrides:
        old_spend = float(row_df.iloc[0]["spend_90d"])
        new_spend = float(overrides["spend_90d"])
        row_df["total_spend"] = max(
            0.0, float(row_df.iloc[0]["total_spend"]) + (new_spend - old_spend)
        )

    for col, val in overrides.items():
        row_df[col] = val
        applied[col] = val

    # Keep derived 90d ratios consistent when activity counts or spend change
    if "txn_count_90d" in overrides:
        prev_cnt = float(row_df.iloc[0]["txn_count_prev_90d"])
        row_df["freq_ratio_90d"] = round(
            (float(row_df.iloc[0]["txn_count_90d"]) + 1.0) / (prev_cnt + 1.0), 4
        )
    if "spend_90d" in overrides:
        prev_sp = float(row_df.iloc[0]["spend_prev_90d"])
        row_df["spend_ratio_90d"] = round(
            (float(row_df.iloc[0]["spend_90d"]) + 1.0) / (prev_sp + 1.0), 4
        )

    churn_art = models["churn_model"]
    explainer = models["churn_explainer"]
    feature_cols = churn_art["feature_cols"]
    X_row = row_df[feature_cols]

    churn_prob = round(float(churn_art["model"].predict_proba(X_row)[0, 1]), 4)
    risk_band = _assign_risk_band(churn_prob)

    shap_row = _extract_row_shap(explainer.shap_values(X_row))
    top_idx = np.argsort(np.abs(shap_row))[::-1][:5]
    top_reasons = [
        ShapReason(
            feature=feature_cols[i],
            impact=round(float(shap_row[i]), 4),
            direction="increases_risk" if shap_row[i] > 0 else "decreases_risk",
        )
        for i in top_idx
    ]

    r = row_df.iloc[0]
    annualized = float(r["total_spend"]) * (12.0 / 18.0)
    prod_mult = 1.0 + 0.08 * max(float(r["product_count"]) - 1.0, 0.0)
    ten_mult = 1.0 + 0.15 * min(float(r["tenure_months"]) / 60.0, 1.0)
    value_score = round(annualized * prod_mult * ten_mult, 2)
    value_tier = _assign_value_tier(value_score, models["value_tiers"]["thresholds"])
    value_at_risk = round(churn_prob * value_score, 2)

    nba_catalog = models["nba_catalog"]
    nba_models = models["nba_models"]
    best_prod, best_prop, best_ev = None, 0.0, -1.0
    for prod_name, meta in nba_catalog.items():
        if int(r[meta["flag_col"]]) == 1:
            continue
        art = nba_models[prod_name]
        prop = float(art["model"].predict_proba(row_df[art["feature_cols"]])[0, 1])
        ev = prop * float(meta["expected_annual_value"])
        if ev > best_ev:
            best_prod, best_prop, best_ev = prod_name, prop, ev

    if best_prod is None:
        best_prod = "Fee Waiver"
        best_prop = 0.50
        best_ev = best_prop * float(nba_catalog["Fee Waiver"]["expected_annual_value"])

    raw_dict = r.to_dict()
    raw_dict.pop("customer_id", None)
    clean_features = {
        k: (int(v) if isinstance(v, (int, np.integer)) else round(float(v), 4))
        for k, v in raw_dict.items()
    }

    return CustomerLiveScoreResponse(
        customer_id=customer_id,
        churn_probability=churn_prob,
        risk_band=risk_band,
        value_tier=value_tier,
        value_score=value_score,
        value_at_risk=value_at_risk,
        top_reasons=top_reasons,
        next_best_action=nba_catalog[best_prod]["action_label"],
        nba_expected_value=round(best_ev, 2),
        nba_product=best_prod,
        nba_propensity=round(best_prop, 4),
        features=clean_features,
        scored_live=True,
        applied_overrides=applied,
    )
