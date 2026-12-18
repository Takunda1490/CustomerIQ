from fastapi import APIRouter, Request

from app.services.insight_service import build_insights

router = APIRouter(prefix="/insights", tags=["Insights"])


@router.get("")
def api_insights(request: Request):
    insights = build_insights(
        scores_df=request.app.state.scores,
        features_df=request.app.state.features,
        model_metrics=request.app.state.metrics,
    )
    return {"insights": insights}
