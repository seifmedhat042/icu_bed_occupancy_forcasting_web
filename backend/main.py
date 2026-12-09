from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Any

import joblib
import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parent
ARTIFACT_DIR = BASE_DIR / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "best_icu_forecasting_pipeline.joblib"
MODEL = joblib.load(MODEL_PATH)


def ridge_feature_weights() -> list[dict[str, Any]]:
    preprocessor = MODEL.named_steps["preprocess"]
    estimator = MODEL.named_steps["model"]
    feature_names = preprocessor.get_feature_names_out()
    coefficients = np.asarray(estimator.coef_, dtype=float).reshape(-1)
    rows = []
    for name, coefficient in zip(feature_names, coefficients):
        clean_name = str(name).replace("numeric__", "").replace("_", " ").title()
        rows.append({
            "feature": clean_name,
            "coefficient_pp_per_sd": float(coefficient * 100),
            "absolute_weight": abs(float(coefficient * 100)),
        })
    return sorted(rows, key=lambda item: item["absolute_weight"], reverse=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .database import init_db
    # Cloud schema changes are applied explicitly with Alembic before deployment.
    # Local mode keeps the convenient automatic create_all behavior.
    if not os.getenv("VERCEL") or os.getenv("RUN_DB_INIT", "false").lower() == "true":
        init_db()
    should_seed = os.getenv("SEED_DATABASE", "false" if os.getenv("VERCEL") else "true").lower() == "true"
    if should_seed:
        from .seed_database import seed_database
        seed_database()
    else:
        if os.getenv("ENABLE_PATIENT_DEMO_ACCOUNT", "false").lower() == "true":
            from .seed_database import ensure_demo_patient_account
            ensure_demo_patient_account()
        if os.getenv("ENABLE_RECEPTION_DEMO_ACCOUNT", "false").lower() == "true":
            from .seed_database import ensure_demo_reception_account
            ensure_demo_reception_account()
    yield


app = FastAPI(
    title="ICU Capacity Intelligence API",
    description="Authenticated, database-backed Texas adult ICU utilization analytics and seven-day forecast API.",
    version="1.1.0",
    lifespan=lifespan,
)

allowed_origins = [
    item.strip() for item in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if item.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
)

# Simple single-process limiter for the academic build. Use a Redis-backed gateway
# limiter for multi-instance production deployments.
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
_rate_lock = Lock()


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    path = request.url.path
    if (
        os.getenv("TESTING", "false").lower() != "true"
        and path.startswith("/api/v1/")
        and request.method not in {"OPTIONS", "GET", "HEAD"}
    ):
        group = "auth-login" if path.endswith("/auth/login") else path.split("/")[3]
        bucket_key = f"{client_ip}:{group}"
        now = time.time()
        limit = 6 if group == "auth-login" else 60
        with _rate_lock:
            bucket = _rate_buckets[bucket_key]
            while bucket and now - bucket[0] > 60:
                bucket.popleft()
            if len(bucket) >= limit:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please retry in a minute."},
                )
            bucket.append(now)

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


from .database import get_db  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402


@app.get("/api/health", include_in_schema=False)
def compatibility_health_check(db: Session = Depends(get_db)):
    """Unversioned health-check alias required by the coursework specification."""
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected", "api_version": "v1"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database health check failed.") from exc


from .platform_api import API as v1_api  # noqa: E402
app.include_router(v1_api)

# When frontend/dist exists, serve the built React app and API from one origin.
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
