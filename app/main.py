from contextlib import asynccontextmanager

import mimetypes
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app.api import admin, churn, customers, insights, nba, roi, value
from app.config import FRONTEND_DIR
from app.core.data_loader import load_features, load_metrics, load_scores
from app.core.model_loader import load_artifacts


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.models = load_artifacts()
    app.state.features = load_features()
    app.state.scores = load_scores()
    app.state.metrics = load_metrics()
    yield


app = FastAPI(
    title="CustomerIQ API",
    description="Explainable Churn Intelligence, CLV Segmentation & Next-Best-Action Engine",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/health", tags=["Health"])
def health_check(request: Request):
    return {
        "status": "ok",
        "customers_loaded": int(len(request.app.state.scores)),
        "roc_auc": request.app.state.metrics.get("roc_auc"),
    }


app.include_router(admin.router, prefix="/api")
app.include_router(customers.router, prefix="/api")
app.include_router(churn.router, prefix="/api")
app.include_router(value.router, prefix="/api")
app.include_router(nba.router, prefix="/api")
app.include_router(insights.router, prefix="/api")
app.include_router(roi.router, prefix="/api")

FRONTEND_DIR.mkdir(parents=True, exist_ok=True)

# Ensure JavaScript assets are served with a correct MIME type. Some Windows
# environments have a polluted mimetypes database that omits ".js", which
# causes browsers to reject module scripts with "text/plain". Register the
# standard types explicitly so /js/*.js loads as a module/script.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/json", ".json")

app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")
