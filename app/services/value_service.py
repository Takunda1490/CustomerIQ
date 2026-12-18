from typing import Any

import pandas as pd

from app.config import VALUE_TIER_NAMES


def get_value_segments(
    scores_df: pd.DataFrame, value_tiers_meta: dict[str, Any]
) -> dict[str, Any]:
    total_customers = len(scores_df)
    thresholds = value_tiers_meta.get("thresholds", {})

    segments = []
    for tier in VALUE_TIER_NAMES:
        sub = scores_df[scores_df["value_tier"] == tier]
        n = len(sub)
        segments.append(
            {
                "tier": tier,
                "min_threshold": float(thresholds.get(tier, 0.0)),
                "customer_count": n,
                "share_pct": round((n / total_customers) * 100, 1)
                if total_customers
                else 0.0,
                "total_value": round(float(sub["value_score"].sum()), 2) if n else 0.0,
                "avg_value_score": round(float(sub["value_score"].mean()), 2)
                if n
                else 0.0,
                "total_value_at_risk": round(float(sub["value_at_risk"].sum()), 2)
                if n
                else 0.0,
                "high_risk_count": int((sub["risk_band"] == "High").sum()) if n else 0,
                "avg_churn_probability": round(
                    float(sub["churn_probability"].mean()), 4
                )
                if n
                else 0.0,
            }
        )

    return {
        "total_customers": total_customers,
        "total_portfolio_value": round(float(scores_df["value_score"].sum()), 2),
        "total_value_at_risk": round(float(scores_df["value_at_risk"].sum()), 2),
        "formula": value_tiers_meta.get("formula", ""),
        "segments": segments,
    }
