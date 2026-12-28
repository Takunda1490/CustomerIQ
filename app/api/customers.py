from fastapi import APIRouter, Body, HTTPException, Query, Request

from app.config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.schemas.customer import (
    CustomerDetail,
    CustomerListResponse,
    CustomerLiveScoreRequest,
    CustomerLiveScoreResponse,
)
from app.services.churn_service import (
    get_customer_detail,
    list_customers,
    score_customer_live,
)

router = APIRouter(tags=["Customers"])


@router.get("/customers", response_model=CustomerListResponse)
def api_list_customers(
    request: Request,
    risk_band: str | None = Query(default=None),
    value_tier: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="value_at_risk"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
):
    return list_customers(
        scores_df=request.app.state.scores,
        risk_band=risk_band,
        value_tier=value_tier,
        search=search,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )


@router.get("/customers/{customer_id}", response_model=CustomerDetail)
def api_get_customer(customer_id: str, request: Request):
    detail = get_customer_detail(
        customer_id=customer_id,
        scores_df=request.app.state.scores,
        features_df=request.app.state.features,
    )
    if detail is None:
        raise HTTPException(
            status_code=404, detail=f"Customer '{customer_id}' not found"
        )
    return detail


@router.post("/customers/{customer_id}/score", response_model=CustomerLiveScoreResponse)
def api_score_customer_live(
    customer_id: str,
    request: Request,
    payload: CustomerLiveScoreRequest = Body(default_factory=CustomerLiveScoreRequest),
):
    result = score_customer_live(
        customer_id=customer_id,
        payload=payload,
        features_df=request.app.state.features,
        models=request.app.state.models,
    )
    if result is None:
        raise HTTPException(
            status_code=404, detail=f"Customer '{customer_id}' not found"
        )
    return result
