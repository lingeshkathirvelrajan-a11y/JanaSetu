"""Authenticated, read-only API router for Module 16 — AI Complaint Analyzer.

Security & Abuse-Protection Guarantees:
- Requires an authenticated user holding existing `issue:create` permission
  (preserves Supabase ES256/JWKS, optional legacy HS256, and dev demo JWT checks).
- Strictly read-only: delegates to `complaint_analyzer_service.analyze_complaint()`
  which never creates, updates, or deletes any database record.
- Enforces an independent per-user in-memory sliding-window rate limit using
  `SlidingWindowRateLimiter(scope="complaint_analyzer")` from `ai_safety.py`
  (returning HTTP `429 RATE_LIMITED` with standard `Retry-After` header).
- Completely separate rate-limit buckets from Module 15 (`/ai/assistant/chat`).
- Reuses the project's centralized exception handlers so internal errors, stack
  traces, secrets, and raw provider details are never exposed to clients.

Limitation Note:
- In-memory rate limiting applies per worker process and is not shared across
  multiple workers or replicas. Use Redis or edge/API-gateway rate limiting for
  horizontally scaled production deployments.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.complaint_analyzer import (
    ComplaintAnalysisRequest,
    ComplaintAnalysisResponse,
)
from app.services import complaint_analyzer_service
from app.services.ai_safety import SlidingWindowRateLimiter

router = APIRouter(prefix="/ai/complaints", tags=["AI Complaint Analyzer"])

# Independent thread-safe in-memory per-user sliding-window limiter (Module 16).
_analyzer_limiter = SlidingWindowRateLimiter(scope="complaint_analyzer")


def reset_rate_limiter() -> None:
    """Clear in-memory complaint analyzer rate-limit buckets (for isolated tests)."""
    _analyzer_limiter.reset()


def _enforce_rate_limit(user_key: str) -> None:
    """Raise HTTP `429` with `Retry-After` when `user_key` exceeds the window."""
    settings = get_settings()
    _analyzer_limiter.enforce(
        user_key,
        max_requests=settings.ai_rate_limit_max_requests,
        window_seconds=float(settings.ai_rate_limit_window_seconds),
        label="Complaint analyzer",
    )


@router.post(
    "/analyze",
    response_model=ComplaintAnalysisResponse,
    summary="Analyze a draft civic complaint (read-only advisory, requires issue:create)",
)
def analyze_draft_complaint(
    payload: ComplaintAnalysisRequest,
    current_user: AuthContext = Depends(require_permission("issue:create")),
    db: Session = Depends(get_db),
) -> ComplaintAnalysisResponse:
    """Return structured bilingual recommendations without creating or modifying an issue."""
    _enforce_rate_limit(str(current_user.user_id))
    return complaint_analyzer_service.analyze_complaint(db, payload)
