import pandas as pd

from app.schemas.nba import NbaRecommendation, NbaRecommendationsResponse


def get_nba_recommendations(
    scores_df: pd.DataFrame,
    risk_band: str | None = None,
    value_tier: str | None = None,
    nba_product: str | None = None,
    top_n: int = 50,
) -> NbaRecommendationsResponse:
    df = scores_df.copy()

    if risk_band and risk_band != "All":
        df = df[df["risk_band"] == risk_band]
    if value_tier and value_tier != "All":
        df = df[df["value_tier"] == value_tier]
    if nba_product and nba_product != "All":
        df = df[df["nba_product"] == nba_product]

    df["priority_score"] = (df["value_at_risk"] + df["nba_expected_value"]).round(2)
    df = df.sort_values("priority_score", ascending=False)

    total_matching = len(df)
    top_df = df.head(top_n)

    items = [
        NbaRecommendation(
            customer_id=row["customer_id"],
            risk_band=row["risk_band"],
            churn_probability=float(row["churn_probability"]),
            value_tier=row["value_tier"],
            value_score=float(row["value_score"]),
            value_at_risk=float(row["value_at_risk"]),
            nba_product=row["nba_product"],
            next_best_action=row["next_best_action"],
            nba_propensity=float(row["nba_propensity"]),
            nba_expected_value=float(row["nba_expected_value"]),
            priority_score=float(row["priority_score"]),
        )
        for _, row in top_df.iterrows()
    ]

    total_ev = (
        round(float(top_df["nba_expected_value"].sum()), 2) if not top_df.empty else 0.0
    )
    return NbaRecommendationsResponse(
        total=total_matching,
        total_expected_value=total_ev,
        items=items,
    )
