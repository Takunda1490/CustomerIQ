from fastapi import APIRouter, Query, Request

from app.schemas.nba import NbaRecommendationsResponse
from app.services.nba_service import get_nba_recommendations

router = APIRouter(prefix="/nba", tags=["NBA"])


@router.get("/recommendations", response_model=NbaRecommendationsResponse)
def api_nba_recommendations(
    request: Request,
    risk_band: str | None = Query(default=None),
    value_tier: str | None = Query(default=None),
    nba_product: str | None = Query(default=None),
    top_n: int = Query(default=50, ge=1, le=1500),
):
    return get_nba_recommendations(
        scores_df=request.app.state.scores,
        risk_band=risk_band,
        value_tier=value_tier,
        nba_product=nba_product,
        top_n=top_n,
    )
