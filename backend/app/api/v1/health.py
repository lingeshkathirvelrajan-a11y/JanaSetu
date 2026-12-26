"""Health and readiness check endpoints for JanaSetu API."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["Health"])


@router.get("/health", summary="API health and readiness summary")
def health_check() -> dict:
    """Return service status without exposing secrets or connection strings."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "integrations": {
            "database_configured": settings.is_database_configured,
            "supabase_auth_configured": settings.is_supabase_auth_configured,
            "supabase_es256_jwks_configured": settings.is_supabase_jwks_configured,
            "supabase_legacy_hs256_configured": settings.is_supabase_legacy_hs256_configured,
            "demo_auth_enabled": settings.effective_demo_auth_enabled,
        },
        "disclaimer": (
            "Simulated academic prototype — not officially affiliated with "
            "or integrated with any government authority."
        ),
    }
