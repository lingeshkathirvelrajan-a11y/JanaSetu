"""JanaSetu FastAPI application entry point (Modular Monolith)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import Base, get_engine, get_session_factory
from app.core.errors import register_exception_handlers
from app.core.logging_config import configure_logging
from app.models import entities as _entities  # noqa: F401 - register all ORM models
from app.services.seed_service import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure local dev SQLite DB is initialised & seeded automatically (never auto-drops Postgres)."""
    settings = get_settings()
    engine = get_engine()
    if engine.dialect.name == "sqlite" and not settings.is_production:
        Base.metadata.create_all(bind=engine)
        session = get_session_factory()()
        try:
            seed_database(session)
        finally:
            session.close()
    yield


def create_app() -> FastAPI:
    """Create and configure the JanaSetu FastAPI application."""
    settings = get_settings()
    configure_logging("DEBUG" if settings.debug else "INFO")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "JanaSetu (जनसेतु) – Unified Citizen–Government Intelligence and Collaboration "
            "Platform API. Prototype scope: Coimbatore, Tamil Nadu (simulated data)."
        ),
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "service": settings.app_name,
            "tagline": "People's Voice. Verified Action. Better Governance.",
            "docs": "/docs",
            "health": f"{settings.api_v1_prefix}/health",
        }

    return app


app = create_app()
