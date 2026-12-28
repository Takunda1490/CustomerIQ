from pydantic import BaseModel, Field


class ShapReason(BaseModel):
    feature: str
    impact: float
    direction: str  # "increases_risk" | "decreases_risk"


class CustomerSummary(BaseModel):
    customer_id: str
    churn_probability: float
    risk_band: str
    value_tier: str
    value_score: float
    value_at_risk: float
    next_best_action: str
    nba_expected_value: float


class CustomerListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[CustomerSummary]


class CustomerDetail(BaseModel):
    customer_id: str
    churn_probability: float
    risk_band: str
    value_tier: str
    value_score: float
    value_at_risk: float
    top_reasons: list[ShapReason]
    next_best_action: str
    nba_expected_value: float
    nba_product: str
    nba_propensity: float
    features: dict[str, float | int]


class CustomerLiveScoreRequest(BaseModel):
    recency_days: int | None = Field(default=None, ge=0)
    txn_count_90d: float | None = Field(default=None, ge=0)
    spend_90d: float | None = Field(default=None, ge=0)
    support_tickets: int | None = Field(default=None, ge=0)
    tenure_months: int | None = Field(default=None, ge=1)


class CustomerLiveScoreResponse(CustomerDetail):
    scored_live: bool = True
    applied_overrides: dict[str, float | int]
