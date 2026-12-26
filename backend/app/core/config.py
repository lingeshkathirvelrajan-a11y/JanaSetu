"""Environment-driven settings for the JanaSetu FastAPI backend.

Beginner Note:
We never hardcode passwords or API keys inside Python files. Instead,
`pydantic-settings` reads values from environment variables (or a local `.env`
file that is ignored by Git) and validates their types automatically.
"""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application metadata
    app_name: str = "JanaSetu API"
    app_env: str = "development"  # development | staging | production
    app_version: str = "0.3.0"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database (Supabase PostgreSQL URL in production; optional local SQLite in dev)
    database_url: str = Field(default="", description="SQLAlchemy database connection string")

    # Supabase configuration
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwks_url: str = ""
    supabase_jwks_cache_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    supabase_jwks_timeout_seconds: int = Field(default=5, ge=1, le=30)
    supabase_allow_legacy_hs256: bool = True

    # Storage
    storage_bucket_private: str = "janasetu-evidence-private"
    storage_bucket_public: str = "janasetu-public-safe"
    max_upload_mb: int = 5

    # Local dev simulated demo auth (NEVER enable in production!)
    demo_auth_enabled: bool = False
    demo_jwt_secret: str = ""
    # Local dev Demo Admin credential login (NEVER enable or hardcode in production!)
    demo_admin_email: str = "admin@janasetu.demo"
    demo_admin_password: str = ""
    demo_admin_target_email: str = "platform.demo@janasetu.local"
    # Local dev Demo Citizen credential login (NEVER enabled in production!)
    demo_citizen_email: str = "citizen@janasetu.demo"
    demo_citizen_password: str = "JanaSetu@Citizen2027"
    demo_citizen_target_email: str = "citizen.demo@janasetu.local"

    # Shared AI provider configuration (BACKEND ONLY — never expose keys to frontend!)
    ai_enabled: bool = True
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    ai_model: str = "gemini-3.5-flash-lite"
    ai_request_timeout_seconds: int = Field(default=15, ge=2, le=60)
    ai_max_output_tokens: int = Field(default=512, ge=64, le=2048)
    ai_rate_limit_max_requests: int = Field(default=15, ge=1, le=200)
    ai_rate_limit_window_seconds: int = Field(default=60, ge=10, le=3600)

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def is_database_configured(self) -> bool:
        return bool(self.database_url.strip())

    @property
    def normalized_supabase_url(self) -> str:
        return self.supabase_url.strip().rstrip("/")

    @property
    def expected_supabase_issuer(self) -> str:
        base = self.normalized_supabase_url
        return f"{base}/auth/v1" if base else ""

    @property
    def resolved_jwks_url(self) -> str:
        if self.supabase_jwks_url.strip():
            return self.supabase_jwks_url.strip()
        base = self.normalized_supabase_url
        return f"{base}/auth/v1/.well-known/jwks.json" if base else ""

    @property
    def is_supabase_url_valid(self) -> bool:
        url = self.normalized_supabase_url
        if self.is_production:
            return url.startswith("https://")
        return url.startswith("https://") or url.startswith("http://")

    @property
    def is_supabase_jwks_configured(self) -> bool:
        return bool(self.resolved_jwks_url and (self.supabase_jwks_url.strip() or self.is_supabase_url_valid))

    @property
    def is_supabase_legacy_hs256_configured(self) -> bool:
        return bool(self.supabase_allow_legacy_hs256 and self.supabase_jwt_secret.strip())

    @property
    def is_supabase_auth_configured(self) -> bool:
        return self.is_supabase_jwks_configured or self.is_supabase_legacy_hs256_configured

    @property
    def effective_demo_auth_enabled(self) -> bool:
        """Demo auth is strictly forbidden in production even if accidentally toggled."""
        return (
            not self.is_production
            and self.demo_auth_enabled
            and len(self.demo_jwt_secret.strip()) >= 32
        )

    @property
    def effective_demo_admin_enabled(self) -> bool:
        """Demo Admin credential login requires non-production dev demo mode AND configured password."""
        return (
            self.effective_demo_auth_enabled
            and bool(self.demo_admin_email.strip())
            and bool(self.demo_admin_password.strip())
        )

    @property
    def effective_demo_citizen_enabled(self) -> bool:
        """Demo Citizen credential login requires non-production dev demo mode AND configured password."""
        return (
            self.effective_demo_auth_enabled
            and bool(self.demo_citizen_email.strip())
            and bool(self.demo_citizen_password.strip())
        )

    @property
    def active_jwt_secret(self) -> str:
        """Deprecated helper retained for backwards compatibility (never mixes demo/legacy)."""
        return self.supabase_jwt_secret.strip()

    @property
    def normalized_gemini_api_base_url(self) -> str:
        return self.gemini_api_base_url.strip().rstrip("/")

    @property
    def is_ai_provider_configured(self) -> bool:
        """True when a supported LLM provider has the required backend credentials."""
        provider = self.ai_provider.strip().lower()
        if provider == "gemini":
            return bool(
                self.gemini_api_key.strip()
                and self.ai_model.strip()
                and self.normalized_gemini_api_base_url.startswith("https://")
            )
        return False

    @property
    def effective_ai_enabled(self) -> bool:
        """True only when AI is enabled AND the configured provider has valid settings."""
        return self.ai_enabled and self.is_ai_provider_configured


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
