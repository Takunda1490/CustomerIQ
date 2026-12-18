from fastapi import APIRouter, Request

from app.services.value_service import get_value_segments

router = APIRouter(prefix="/value", tags=["Value"])


@router.get("/segments")
def api_value_segments(request: Request):
    return get_value_segments(
        scores_df=request.app.state.scores,
        value_tiers_meta=request.app.state.models["value_tiers"],
    )
