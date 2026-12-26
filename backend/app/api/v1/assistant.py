"""Authenticated API router for JanaSetu AI — Smart Civic Assistant (Module 15).

Security & Abuse-Protection Guarantees:
- Requires an authenticated active user via existing `get_current_user` (preserves
  Supabase ES256/JWKS, optional legacy HS256, and dev-only demo JWT verification).
- Grants NO additional roles or permissions.
- Passes NO database session into `chat_with_assistant()`, so the assistant cannot
  read private complaint records or mutate database rows.
- Enforces a configurable, per-user in-memory sliding-window rate limit returning
  HTTP `429 RATE_LIMITED` before invoking any external AI provider.

Limitation Note:
- Because the sliding-window counter lives in process memory, limits are enforced
  per Python worker process and are not shared across multiple workers or replicas.
  For multi-process production scaling, replace or front this guard with Redis or
  an API-gateway rate limiter.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.security import AuthContext, get_current_user
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services import ai_assistant_service
from app.services.ai_safety import SlidingWindowRateLimiter

router = APIRouter(prefix="/ai/assistant", tags=["AI Assistant"])

# Thread-safe in-memory per-user sliding-window limiter (Module 15).
_assistant_limiter = SlidingWindowRateLimiter(scope="assistant")


def reset_rate_limiter() -> None:
    """Clear in-memory assistant rate-limit buckets (for isolated automated tests)."""
    _assistant_limiter.reset()


def _enforce_rate_limit(user_key: str) -> None:
    """Raise HTTP `429` when `user_key` exceeds the configured request window."""
    settings = get_settings()
    _assistant_limiter.enforce(
        user_key,
        max_requests=settings.ai_rate_limit_max_requests,
        window_seconds=float(settings.ai_rate_limit_window_seconds),
        label="Assistant",
    )


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    summary="Chat with JanaSetu AI Smart Civic Assistant (advisory only, authenticated)",
)
def chat(
    payload: AssistantChatRequest,
    current_user: AuthContext = Depends(get_current_user),
) -> AssistantChatResponse:
    """Return a grounded advisory response in English or Tamil with honest KB fallback."""
    _enforce_rate_limit(str(current_user.user_id))
    return ai_assistant_service.chat_with_assistant(payload)
