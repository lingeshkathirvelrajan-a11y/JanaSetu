"""Authenticated, read-only API router for Module 18 — AI Civic Prediction & Hotspot Intelligence.

Security & Honesty Guarantees:
- Both endpoints enforce `Depends(require_permission("analytics:view_scoped"))`.
- `GET /overview` is pure deterministic read-only aggregation — never rate-limited
  by the AI explanation bucket.
- `POST /explain` enforces an independent per-user in-memory sliding-window rate
  limiter (`SlidingWindowRateLimiter(scope="civic_prediction")`, returning HTTP
  `429 RATE_LIMITED` with standard `Retry-After` header).
- Computes the scoped deterministic overview first and passes only anonymized
  aggregate numbers to `prediction_service.generate_prediction_narrative()`.
- Performs zero database writes and never exposes citizen PII, exact coordinates,
  stack traces, or backend secrets.

Limitation Note:
- In-memory rate limiting applies per worker process. Use Redis or edge/API-gateway
  rate limiting for multi-worker production deployments.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.prediction import (
    PredictionLanguage,
    PredictionNarrativeOut,
    PredictionOverviewOut,
)
from app.services import prediction_service
from app.services.ai_safety import SlidingWindowRateLimiter

router = APIRouter(
    prefix="/gov/intelligence/predictions",
    tags=["Civic Prediction & Hotspot Intelligence"],
)

# Independent thread-safe per-user sliding-window limiter (Module 18 explain only).
_prediction_limiter = SlidingWindowRateLimiter(scope="civic_prediction")


def reset_rate_limiter() -> None:
    """Clear in-memory prediction narrative rate-limit buckets (for isolated tests)."""
    _prediction_limiter.reset()


def _enforce_rate_limit(user_key: str) -> None:
    """Raise HTTP `429` with `Retry-After` when `user_key` exceeds the window."""
    settings = get_settings()
    _prediction_limiter.enforce(
        user_key,
        max_requests=settings.ai_rate_limit_max_requests,
        window_seconds=float(settings.ai_rate_limit_window_seconds),
        label="Civic prediction narrative",
    )


class PredictionExplainRequest(BaseModel):
    """Strict request body for optional bilingual AI explanation of scoped forecasts."""

    model_config = ConfigDict(extra="forbid")

    language: PredictionLanguage = "en"
    window_days: int = Field(default=56, ge=28, le=112)
    forecast_days: int = Field(default=30, ge=7, le=90)


@router.get(
    "/overview",
    response_model=PredictionOverviewOut,
    summary="Scoped deterministic trends, volume projection, heuristic risks, and asset watchlist",
)
def get_prediction_overview(
    window_days: int = Query(default=56, ge=28, le=112),
    forecast_days: int = Query(default=30, ge=7, le=90),
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> PredictionOverviewOut:
    """Return read-only advisory predictions strictly within caller's SQL scope."""
    return prediction_service.get_prediction_overview(
        db,
        current_user,
        window_days=window_days,
        forecast_days=forecast_days,
    )


@router.post(
    "/explain",
    response_model=PredictionNarrativeOut,
    summary="Optional bilingual AI/fallback narrative explaining scoped aggregate predictions",
)
def explain_predictions(
    payload: PredictionExplainRequest,
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> PredictionNarrativeOut:
    """Narrate already-computed anonymized aggregate predictions (zero PII sent to AI)."""
    _enforce_rate_limit(str(current_user.user_id))
    overview = prediction_service.get_prediction_overview(
        db,
        current_user,
        window_days=payload.window_days,
        forecast_days=payload.forecast_days,
    )
    return prediction_service.generate_prediction_narrative(
        overview,
        language=payload.language,
    )
