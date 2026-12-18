from fastapi import APIRouter, Query, Request

from app.schemas.churn import ChurnScoresResponse, ChurnSummary
from app.services.churn_service import get_churn_summary, get_top_churn_scores

router = APIRouter(prefix="/churn", tags=["Churn"])


@router.get("/summary", response_model=ChurnSummary)
def api_churn_summary(request: Request):
    return get_churn_summary(
        scores_df=request.app.state.scores,
        model_metrics=request.app.state.metrics,
    )


@router.get("/scores", response_model=ChurnScoresResponse)
def api_churn_scores(
    request: Request,
    risk_band: str | None = Query(default=None),
    top_k: int = Query(default=50, ge=1, le=1500),
):
    return get_top_churn_scores(
        scores_df=request.app.state.scores,
        risk_band=risk_band,
        top_k=top_k,
    )
