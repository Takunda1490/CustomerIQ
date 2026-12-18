from fastapi import APIRouter, Request

from app.schemas.roi import RoiRequest, RoiResponse
from app.services.roi_service import simulate_roi

router = APIRouter(prefix="/roi", tags=["ROI"])


@router.post("/simulate", response_model=RoiResponse)
def api_simulate_roi(payload: RoiRequest, request: Request):
    return simulate_roi(scores_df=request.app.state.scores, req=payload)
