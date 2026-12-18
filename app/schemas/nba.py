from pydantic import BaseModel


class NbaRecommendation(BaseModel):
    customer_id: str
    risk_band: str
    churn_probability: float
    value_tier: str
    value_score: float
    value_at_risk: float
    nba_product: str
    next_best_action: str
    nba_propensity: float
    nba_expected_value: float
    priority_score: float


class NbaRecommendationsResponse(BaseModel):
    total: int
    total_expected_value: float
    items: list[NbaRecommendation]
