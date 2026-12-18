import json

import numpy as np
import pandas as pd

from app.config import CUSTOMER_FEATURES_PATH, MODELS_DIR, VALUE_TIERS_PATH


def compute_value_scores(features_df: pd.DataFrame) -> pd.Series:
    """Annualized CLV proxy combining observed spend rate, product breadth, and tenure."""
    annualized_spend = features_df["total_spend"] * (12.0 / 18.0)
    product_multiplier = 1.0 + 0.08 * np.maximum(features_df["product_count"] - 1, 0)
    tenure_multiplier = 1.0 + 0.15 * np.minimum(
        features_df["tenure_months"] / 60.0, 1.0
    )
    return (annualized_spend * product_multiplier * tenure_multiplier).round(2)


def assign_value_tier(score: float, thresholds: dict[str, float]) -> str:
    if score >= thresholds["Platinum"]:
        return "Platinum"
    if score >= thresholds["Gold"]:
        return "Gold"
    if score >= thresholds["Silver"]:
        return "Silver"
    return "Bronze"


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    features_df = pd.read_parquet(CUSTOMER_FEATURES_PATH)

    scores = compute_value_scores(features_df)
    thresholds = {
        "Platinum": round(float(scores.quantile(0.90)), 2),
        "Gold": round(float(scores.quantile(0.70)), 2),
        "Silver": round(float(scores.quantile(0.35)), 2),
        "Bronze": 0.0,
    }

    tiers = scores.apply(lambda s: assign_value_tier(s, thresholds))
    summary = {}
    for tier in ["Platinum", "Gold", "Silver", "Bronze"]:
        mask = tiers == tier
        summary[tier] = {
            "count": int(mask.sum()),
            "avg_value_score": round(float(scores[mask].mean()), 2)
            if mask.any()
            else 0.0,
            "total_value": round(float(scores[mask].sum()), 2) if mask.any() else 0.0,
        }

    artifact = {
        "formula": "annualized_spend * (1 + 0.08*(product_count-1)) * (1 + 0.15*min(tenure_months/60, 1))",
        "quantiles": {"Platinum": 0.90, "Gold": 0.70, "Silver": 0.35, "Bronze": 0.0},
        "thresholds": thresholds,
        "summary": summary,
    }

    with open(VALUE_TIERS_PATH, "w", encoding="utf-8") as f:
        json.dump(artifact, f, indent=2)

    print(f"Saved value tier thresholds -> {VALUE_TIERS_PATH}")
    for tier, stats in summary.items():
        print(
            f"  {tier:<8} | min=${thresholds[tier]:>9,.2f} | "
            f"n={stats['count']:>4} | avg=${stats['avg_value_score']:>9,.2f}"
        )


if __name__ == "__main__":
    main()
