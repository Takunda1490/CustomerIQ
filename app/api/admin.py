from fastapi import APIRouter, HTTPException, Request, UploadFile, File

from app.services import admin_service

router = APIRouter(tags=["Admin"])


@router.get("/admin/status")
def api_admin_status(request: Request):
    return {
        "customers_loaded": int(len(request.app.state.scores)),
        "roc_auc": request.app.state.metrics.get("roc_auc"),
    }


@router.post("/admin/reset-data")
def api_admin_reset_data(request: Request):
    """Regenerate synthetic transactions and retrain/rebuild all artifacts."""
    try:
        result = admin_service.regenerate_synthetic(request.app)
    except Exception as exc:  # pragma: no cover - surfaced to the caller
        raise HTTPException(
            status_code=500, detail=f"Failed to regenerate data: {exc}"
        ) from exc
    return result


@router.post("/admin/import-data")
async def api_admin_import_data(request: Request, file: UploadFile = File(...)):
    """Import a raw transactions CSV, then retrain/rebuild all artifacts."""
    try:
        raw_df = await file.read()
    except Exception as exc:  # pragma: no cover
        raise HTTPException(
            status_code=400, detail=f"Failed to read upload: {exc}"
        ) from exc

    import io

    import pandas as pd

    try:
        raw_df = pd.read_csv(io.BytesIO(raw_df))
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Uploaded file is not a valid CSV: {exc}"
        ) from exc

    if raw_df.empty:
        raise HTTPException(status_code=400, detail="Uploaded CSV is empty.")

    required = {"customer_id", "transaction_date", "amount"}
    missing = required - set(raw_df.columns)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"CSV is missing required columns: {sorted(missing)}",
        )

    try:
        result = admin_service.import_transactions(request.app, raw_df)
    except Exception as exc:  # pragma: no cover
        raise HTTPException(
            status_code=500, detail=f"Failed to import/process data: {exc}"
        ) from exc
    return result
