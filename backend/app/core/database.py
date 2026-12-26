"""Database engine, session factory, and PostGIS evaluation helper."""

from __future__ import annotations

import logging
from collections.abc import Generator
from typing import Optional

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger("janasetu.database")


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for all JanaSetu models."""


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker[Session]] = None


def _build_engine(database_url: str) -> Engine:
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        database_url,
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args,
    )

    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_conn, _connection_record) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def init_engine(database_url: Optional[str] = None) -> Engine:
    """Initialise (or replace) the global SQLAlchemy engine and session factory."""
    global _engine, _session_factory
    settings = get_settings()
    url = (database_url if database_url is not None else settings.database_url).strip()
    if not url:
        if settings.is_production:
            raise RuntimeError(
                "DATABASE_URL must be configured when APP_ENV=production. "
                "Refusing to fall back to local SQLite."
            )
        # Local offline fallback SQLite DB (ignored by Git) so dev works without live credentials.
        url = "sqlite:///./janasetu_local.db"
        logger.warning(
            "DATABASE_URL is empty; using local SQLite dev database (%s). "
            "Configure Supabase PostgreSQL DATABASE_URL in backend/.env for live Postgres.",
            url,
        )
    elif settings.is_production and url.startswith("sqlite"):
        raise RuntimeError(
            "SQLite DATABASE_URL is not permitted when APP_ENV=production. "
            "Configure a managed PostgreSQL connection string."
        )
    _engine = _build_engine(url)
    _session_factory = sessionmaker(bind=_engine, autocommit=False, autoflush=False, future=True)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        return init_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        init_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped DB session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def detect_database_backend(engine: Optional[Engine] = None) -> str:
    """Return active SQLAlchemy dialect name (e.g., 'postgresql', 'sqlite')."""
    return (engine or get_engine()).dialect.name


def check_postgis_status(session: Session) -> str:
    """Evaluate PostGIS availability honestly without crashing on SQLite or non-PostGIS Postgres."""
    dialect = session.get_bind().dialect.name
    if dialect != "postgresql":
        return "not_applicable (using indexed lat/lng + Haversine fallback on " + dialect + ")"
    try:
        result = session.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
        ).scalar_one_or_none()
        if result:
            return f"enabled (v{result})"
        return "unavailable_or_not_enabled (using indexed lat/lng + Haversine fallback)"
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("PostGIS check failed: %s", exc)
        return "check_failed (using indexed lat/lng + Haversine fallback)"
