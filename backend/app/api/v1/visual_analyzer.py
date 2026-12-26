"""Authenticated, read-only API router for Module 17 — AI Visual Civic Issue Detection.

Security & Abuse-Protection Guarantees:
- Requires an authenticated user holding existing `issue:create` permission
  (preserves Supabase ES256/JWKS, optional legacy HS256, and dev demo JWT checks).
- Accepts strictly one uploaded image (`multipart/form-data`), optional `language`
  (`en` or `ta`), and optional sanitized `context_note` (max 300 chars).
- Does NOT accept GPS coordinates, reporter identity, storage paths, or complaint IDs.
- Enforces an independent per-user in-memory sliding-window rate limit using
  `SlidingWindowRateLimiter(scope="visual_analyzer")` BEFORE reading upload bytes
  (returning HTTP `429 RATE_LIMITED` with standard `Retry-After` header).
- Reads at most `max_upload_mb * 1024 * 1024 + 1` bytes and guarantees `file.close()`
  in a `finally` block across success, validation-error, oversized, and failure paths.
- Delegates strictly to `visual_analyzer_service.analyze_civic_image()`, which performs
  zero database writes, zero Supabase Storage uploads, and zero temp disk writes.

Limitation Note:
- In-memory rate limiting applies per worker process and is not shared across
  multiple workers or replicas. Use Redis or edge/API-gateway rate limiting for
  horizontally scaled production deployments.
"""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import AuthContext, require_permission
from app.schemas.visual_analyzer import VisualAnalysisResponse
from app.services import visual_analyzer_service
from app.services.ai_safety import SlidingWindowRateLimiter

router = APIRouter(prefix="/ai/visual", tags=["AI Visual Civic Issue Detection"])

# Independent thread-safe in-memory per-user sliding-window limiter (Module 17).
_visual_limiter = SlidingWindowRateLimiter(scope="visual_analyzer")


def reset_rate_limiter() -> None:
    """Clear in-memory visual analyzer rate-limit buckets (for isolated tests)."""
    _visual_limiter.reset()


def _enforce_rate_limit(user_key: str) -> None:
    """Raise HTTP `429` with `Retry-After` when `user_key` exceeds the window."""
    settings = get_settings()
    _visual_limiter.enforce(
        user_key,
        max_requests=settings.ai_rate_limit_max_requests,
        window_seconds=float(settings.ai_rate_limit_window_seconds),
        label="Visual analyzer",
    )


@router.post(
    "/analyze",
    response_model=VisualAnalysisResponse,
    summary="Analyze one civic photograph (read-only advisory, requires issue:create)",
)
async def analyze_civic_photo(
    file: UploadFile = File(...),
    language: Literal["en", "ta"] = Form(default="en"),
    context_note: Optional[str] = Form(default=None, max_length=300),
    current_user: AuthContext = Depends(require_permission("issue:create")),
    db: Session = Depends(get_db),
) -> VisualAnalysisResponse:
    """Return structured, metadata-stripped advisory visual observations without storing files."""
    try:
        _enforce_rate_limit(str(current_user.user_id))

        settings = get_settings()
        max_bytes = settings.max_upload_mb * 1024 * 1024
        # Bounded read prevents oversized uploads from exhausting server memory
        content = await file.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise AppError(
                code="FILE_TOO_LARGE",
                message=f"Uploaded image exceeds the maximum allowed size of {settings.max_upload_mb} MB.",
                status_code=413,
            )

        return visual_analyzer_service.analyze_civic_image(
            db,
            content=content,
            filename=file.filename,
            declared_mime=file.content_type,
            language=language,
            context_note=context_note,
            settings=settings,
        )
    finally:
        await file.close()
