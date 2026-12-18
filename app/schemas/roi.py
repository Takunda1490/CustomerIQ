from pydantic import BaseModel, Field


class RoiRequest(BaseModel):
    risk_band: str = "High"  # "High" | "Medium" | "Low" | "All"
    value_tier: str = "All"  # "Platinum" | "Gold" | "Silver" | "Bronze" | "All"
    top_n: int = Field(default=100, ge=1, le=5000)
    assumed_retention_lift: float = Field(default=0.15, ge=0.0, le=1.0)
    cost_per_customer: float = Field(default=25.0, ge=0.0)


class RoiResponse(BaseModel):
    targeted_customers: int
    value_at_risk_targeted: float
    estimated_retained_value: float
    estimated_cross_sell_value: float
    total_estimated_impact: float
    estimated_campaign_cost: float
    net_impact: float
    roi_multiple: float
