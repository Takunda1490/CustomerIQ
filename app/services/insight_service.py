from typing import Any

import pandas as pd


def build_insights(
    scores_df: pd.DataFrame,
    features_df: pd.DataFrame,
    model_metrics: dict[str, Any],
) -> list[dict[str, str]]:
    insights: list[dict[str, str]] = []

    total_var = float(scores_df["value_at_risk"].sum())
    hv_df = scores_df[scores_df["value_tier"].isin(["Platinum", "Gold"])]
    hv_high = hv_df[hv_df["risk_band"] == "High"]
    hv_churn_rate = len(hv_high) / len(hv_df) if len(hv_df) else 0.0
    hv_var = float(hv_high["value_at_risk"].sum())

    # 1. High-value churn risk
    severity_hv = "high" if hv_churn_rate >= 0.12 else "medium"
    insights.append(
        {
            "severity": severity_hv,
            "title": "High-value churn exposure",
            "detail": (
                f"{hv_churn_rate:.1%} of Platinum & Gold customers ({len(hv_high)} accounts) "
                f"are in the High risk band, representing ${hv_var:,.0f} in Value-at-Risk."
            ),
            "recommended_action": (
                "Assign Relationship Managers to Platinum/Gold High-risk accounts first."
            ),
        }
    )

    # 2. Value-at-Risk concentration (top 10% accounts)
    top_n = max(1, int(len(scores_df) * 0.10))
    top_var = float(scores_df.nlargest(top_n, "value_at_risk")["value_at_risk"].sum())
    top_share = top_var / total_var if total_var > 0 else 0.0
    insights.append(
        {
            "severity": "high" if top_share >= 0.45 else "medium",
            "title": "Pareto Value-at-Risk concentration",
            "detail": (
                f"The top {top_n} highest-risk accounts (10% of portfolio) concentrate "
                f"{top_share:.1%} (${top_var:,.0f}) of total portfolio Value-at-Risk."
            ),
            "recommended_action": (
                "Run a focused retention sprint on the top 10% VaR cohort using the ROI simulator."
            ),
        }
    )

    # 3. Support friction signal
    merged = scores_df[["customer_id", "risk_band"]].merge(
        features_df[["customer_id", "support_tickets", "recency_days"]],
        on="customer_id",
        how="left",
    )
    high_tkt = float(
        merged.loc[merged["risk_band"] == "High", "support_tickets"].mean() or 0.0
    )
    low_tkt = float(
        merged.loc[merged["risk_band"] == "Low", "support_tickets"].mean() or 0.0
    )
    if high_tkt > low_tkt * 1.5:
        insights.append(
            {
                "severity": "medium",
                "title": "Elevated support friction among at-risk accounts",
                "detail": (
                    f"High-risk customers average {high_tkt:.1f} support tickets versus "
                    f"{low_tkt:.1f} for Low-risk customers."
                ),
                "recommended_action": (
                    "Trigger proactive service recovery and loyalty fee waivers after 2+ tickets."
                ),
            }
        )

    # 4. Top global SHAP driver
    feat_imp = model_metrics.get("global_feature_importance", [])
    if feat_imp:
        top_feat = feat_imp[0]
        second_feat = feat_imp[1]["feature"] if len(feat_imp) > 1 else "tenure_months"
        insights.append(
            {
                "severity": "info",
                "title": f"Primary churn driver: {top_feat['feature']}",
                "detail": (
                    f"SHAP attribution ranks '{top_feat['feature']}' (#1, mean |SHAP|="
                    f"{top_feat['mean_abs_shap']:.3f}) and '{second_feat}' (#2) as the strongest "
                    f"predictors across the out-of-time test set (AUC={model_metrics.get('roc_auc', 0):.3f})."
                ),
                "recommended_action": (
                    f"Monitor early shifts in {top_feat['feature']} via weekly scoring alerts."
                ),
            }
        )

    # 5. Cross-sell NBA opportunity
    nba_by_prod = (
        scores_df.groupby("nba_product")["nba_expected_value"]
        .agg(["count", "sum"])
        .sort_values("sum", ascending=False)
    )
    if not nba_by_prod.empty:
        best_prod = str(nba_by_prod.index[0])
        best_cnt = int(nba_by_prod.iloc[0]["count"])
        best_sum = float(nba_by_prod.iloc[0]["sum"])
        insights.append(
            {
                "severity": "info",
                "title": f"Top cross-sell opportunity: {best_prod}",
                "detail": (
                    f"{best_prod} is the highest-impact Next-Best-Action for {best_cnt} customers, "
                    f"with ${best_sum:,.0f} in expected annual cross-sell value."
                ),
                "recommended_action": (
                    f"Launch targeted {best_prod} outreach for Low/Medium-risk cohorts."
                ),
            }
        )

    return insights
