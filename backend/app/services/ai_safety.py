"""Shared AI safety, secret-scrubbing, and rate-limiting utilities (Modules 15 & 16+).

Consolidated from Day 1 (`ai_assistant_service.py` and `assistant.py`) so every AI
module shares one consistent, independently testable security foundation with zero
circular imports and zero extra infrastructure dependencies.
"""

from __future__ import annotations

import math
import re
import threading
import time
from collections import deque
from typing import Optional

from app.core.config import Settings
from app.core.errors import AppError

_DELIMITER_RE = re.compile(
    r"(<\|[^|]*\|>|<\|[^>\s]*|\[/?INST\]|<<?/?SYS>>?)",
    re.IGNORECASE,
)

DEFAULT_MAX_TRACKED_USERS = 10_000


def sanitize_untrusted_input(text: str, *, max_chars: int = 1000) -> str:
    """Remove null bytes and common role/prompt delimiter tokens from untrusted text."""
    cleaned = _DELIMITER_RE.sub("", text.replace("\x00", "")).strip()
    return cleaned[: max(0, int(max_chars))]


def scrub_configured_secrets(text: str, cfg: Settings) -> str:
    """Defense-in-depth scrub of configured backend secret values from output or logs."""
    cleaned = text
    if not cleaned:
        return ""
    for secret in (
        cfg.gemini_api_key,
        cfg.supabase_service_role_key,
        cfg.supabase_jwt_secret,
        cfg.demo_jwt_secret,
        cfg.demo_admin_password,
    ):
        val = secret.strip() if secret else ""
        if len(val) >= 8 and val in cleaned:
            cleaned = cleaned.replace(val, "[REDACTED]")
    return cleaned


class SlidingWindowRateLimiter:
    """Thread-safe, per-user in-memory sliding-window rate limiter.

    Limitation Note:
    - Buckets live in process memory and are enforced per Python worker process.
      For multi-worker or horizontally scaled deployments, enforce limits at
      Redis or an edge/API gateway layer.
    """

    def __init__(
        self,
        scope: str,
        *,
        max_tracked_users: int = DEFAULT_MAX_TRACKED_USERS,
    ) -> None:
        self.scope = scope
        self._max_tracked_users = max(1, int(max_tracked_users))
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def reset(self) -> None:
        """Clear all tracked user buckets (intended for isolated automated tests)."""
        with self._lock:
            self._buckets.clear()

    def enforce(
        self,
        user_key: str,
        *,
        max_requests: int,
        window_seconds: float,
        label: Optional[str] = None,
    ) -> None:
        """Raise HTTP `429 RATE_LIMITED` (with `Retry-After`) if `user_key` exceeds the window."""
        safe_max = max(1, int(max_requests))
        safe_window = max(1.0, float(window_seconds))
        now = time.monotonic()
        cutoff = now - safe_window
        friendly_label = label or self.scope.capitalize()

        with self._lock:
            if len(self._buckets) >= self._max_tracked_users:
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff
                ]
                for stale_key in stale_keys:
                    self._buckets.pop(stale_key, None)

            bucket = self._buckets.get(user_key)
            if bucket is None:
                bucket = deque()
                self._buckets[user_key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= safe_max:
                retry_after = max(1, math.ceil(safe_window - (now - bucket[0])))
                raise AppError(
                    code="RATE_LIMITED",
                    message=(
                        f"{friendly_label} request limit reached ({safe_max} requests per "
                        f"{int(safe_window)}s). Please wait before sending another request."
                    ),
                    status_code=429,
                    details={"retry_after_seconds": retry_after},
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)
