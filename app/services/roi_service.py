import pandas as pd

from app.schemas.roi import RoiRequest, RoiResponse


def simulate_roi(scores_df: pd.DataFrame, req: RoiRequest) -> RoiResponse:
    df = scores_df.copy()

    if req.risk_band and req.risk_band != "All":
        df = df[df["risk_band"] == req.risk_band]
    if req.value_tier and req.value_tier != "All":
        df = df[df["value_tier"] == req.value_tier]

    df["priority_score"] = df["value_at_risk"] + df["nba_expected_value"]
    targeted = df.sort_values("priority_score", ascending=False).head(req.top_n)

    n = int(len(targeted))
    var_targeted = round(float(targeted["value_at_risk"].sum()), 2) if n else 0.0
    retained_val = round(var_targeted * req.assumed_retention_lift, 2)

    # Cross-sell realization scales conservatively with campaign engagement
    nba_pool = float(targeted["nba_expected_value"].sum()) if n else 0.0
    cross_sell_rate = min(1.0, 0.25 + 0.5 * req.assumed_retention_lift)
    cross_sell_val = round(nba_pool * cross_sell_rate, 2)

    total_impact = round(retained_val + cross_sell_val, 2)
    campaign_cost = round(n * req.cost_per_customer, 2)
    net_impact = round(total_impact - campaign_cost, 2)
    roi_multiple = round(total_impact / campaign_cost, 2) if campaign_cost > 0 else 0.0

    return RoiResponse(
        targeted_customers=n,
        value_at_risk_targeted=var_targeted,
        estimated_retained_value=retained_val,
        estimated_cross_sell_value=cross_sell_val,
        total_estimated_impact=total_impact,
        estimated_campaign_cost=campaign_cost,
        net_impact=net_impact,
        roi_multiple=roi_multiple,
    )
