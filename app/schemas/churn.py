from typing import Any

from pydantic import BaseModel


class RiskBandStats(BaseModel):
    risk_band: str
    customer_count: int
    share_pct: float
    avg_churn_probability: float
    total_value_at_risk: float


class ChurnSummary(BaseModel):
    total_customers: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    avg_churn_probability: float
    high_value_churn_rate: float
    total_value_at_risk: float
    high_risk_value_at_risk: float
    risk_band_breakdown: list[RiskBandStats]
    model_metrics: dict[str, Any]


class ChurnScoreItem(BaseModel):
    customer_id: str
    churn_probability: float
    risk_band: str
    value_tier: str
    value_score: float
    value_at_risk: float


class ChurnScoresResponse(BaseModel):
    total: int
    items: list[ChurnScoreItem]
