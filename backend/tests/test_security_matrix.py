"""Day 14 Task 2: Consolidated RBAC matrix, profile language security & config hardening tests."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.core.database import get_session_factory
from app.models.entities import Role, User, UserProfile, UserRole

REGION_INDIA = uuid.UUID("30000000-0000-0000-0000-000000000001")
CENTRAL_EMAIL = "central.admin.d14@janasetu.local"
CENTRAL_ID = uuid.UUID("f0000000-0000-0000-0000-000000000007")

ROLE_EMAILS: dict[str, str] = {
    "citizen": "citizen.demo@janasetu.local",
    "dept_operator": "operator.demo@janasetu.local",
    "dept_supervisor": "supervisor.demo@janasetu.local",
    "district_admin": "district.demo@janasetu.local",
    "state_admin": "state.demo@janasetu.local",
    "central_admin": CENTRAL_EMAIL,
    "platform_admin": "platform.demo@janasetu.local",
}


def _ensure_central_admin() -> None:
    session = get_session_factory()()
    try:
        if session.get(User, CENTRAL_ID) is None:
            role = session.execute(select(Role).where(Role.code == "central_admin")).scalar_one()
            session.add(
                User(
                    id=CENTRAL_ID,
                    email=CENTRAL_EMAIL,
                    is_active=True,
                    is_demo_account=True,
                )
            )
            session.flush()
            session.add(UserProfile(user_id=CENTRAL_ID, full_name="Central Admin D14"))
            session.add(
                UserRole(
                    user_id=CENTRAL_ID,
                    role_id=role.id,
                    region_id=REGION_INDIA,
                    department_id=None,
                    is_active=True,
                )
            )
            session.commit()
    finally:
        session.close()


def _headers(client, role_code: str) -> dict[str, str]:
    _ensure_central_admin()
    resp = client.post("/api/v1/auth/demo-token", json={"email": ROLE_EMAILS[role_code]})
    assert resp.status_code == 200, f"{role_code}: {resp.text}"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_profile_language_preference_security_and_preservation(client) -> None:
    # Unauthenticated access rejected
    assert client.patch("/api/v1/me", json={"preferred_language": "ta"}).status_code == 401

    cit_h = _headers(client, "citizen")
    initial = client.get("/api/v1/me", headers=cit_h).json()
    original_id = initial["id"]
    original_email = initial["email"]
    original_roles = initial["role_codes"]
    original_perms = initial["permissions"]

    # Seed phone & name first
    setup = client.patch(
        "/api/v1/me",
        headers=cit_h,
        json={"full_name": "Ananya Verified", "phone": "9876500001"},
    )
    assert setup.status_code == 200, setup.text

    # Valid 'ta' language-only update preserves unrelated profile fields
    to_ta = client.patch("/api/v1/me", headers=cit_h, json={"preferred_language": "ta"})
    assert to_ta.status_code == 200, to_ta.text
    ta_body = to_ta.json()
    assert ta_body["preferred_language"] == "ta"
    assert ta_body["full_name"] == "Ananya Verified"
    assert ta_body["phone"] == "9876500001"

    # Valid 'en' update restores English cleanly
    to_en = client.patch("/api/v1/me", headers=cit_h, json={"preferred_language": "en"})
    assert to_en.status_code == 200
    assert to_en.json()["preferred_language"] == "en"
    assert to_en.json()["full_name"] == "Ananya Verified"

    # Invalid, empty, and malformed language values rejected with 422
    for bad_val in ("fr", "EN", "TA", "", "en-US", 123, ["ta"], {"lang": "ta"}):
        bad = client.patch("/api/v1/me", headers=cit_h, json={"preferred_language": bad_val})
        assert bad.status_code == 422, f"Expected 422 for {bad_val!r}, got {bad.status_code}"

    # Injected protected fields cannot modify identity, role, email, or another user
    other_id = "a0000000-0000-0000-0000-000000000002"
    injected = client.patch(
        "/api/v1/me",
        headers=cit_h,
        json={
            "preferred_language": "ta",
            "id": other_id,
            "user_id": other_id,
            "email": "hijack@example.com",
            "role_codes": ["platform_admin"],
            "permissions": ["audit:view_scoped"],
            "is_active": False,
        },
    )
    assert injected.status_code == 200
    body = injected.json()
    assert body["id"] == original_id
    assert body["email"] == original_email
    assert body["role_codes"] == original_roles
    assert body["permissions"] == original_perms

    # Confirm the other user's language was NOT altered
    op_h = _headers(client, "dept_operator")
    assert client.get("/api/v1/me", headers=op_h).json()["preferred_language"] == "en"


@pytest.mark.parametrize(
    ("role_code", "endpoint", "expected_status"),
    [
        # /api/v1/me & /api/v1/notifications accessible to all 7 authenticated roles
        ("citizen", "/api/v1/me", 200),
        ("dept_operator", "/api/v1/me", 200),
        ("dept_supervisor", "/api/v1/me", 200),
        ("district_admin", "/api/v1/me", 200),
        ("state_admin", "/api/v1/me", 200),
        ("central_admin", "/api/v1/me", 200),
        ("platform_admin", "/api/v1/me", 200),
        ("citizen", "/api/v1/notifications", 200),
        ("dept_operator", "/api/v1/notifications", 200),
        ("dept_supervisor", "/api/v1/notifications", 200),
        ("district_admin", "/api/v1/notifications", 200),
        ("state_admin", "/api/v1/notifications", 200),
        ("central_admin", "/api/v1/notifications", 200),
        ("platform_admin", "/api/v1/notifications", 200),
        # /api/v1/gov/issues requires issue:view_queue (blocked for citizen)
        ("citizen", "/api/v1/gov/issues", 403),
        ("dept_operator", "/api/v1/gov/issues", 200),
        ("dept_supervisor", "/api/v1/gov/issues", 200),
        ("district_admin", "/api/v1/gov/issues", 200),
        ("state_admin", "/api/v1/gov/issues", 200),
        ("central_admin", "/api/v1/gov/issues", 200),
        ("platform_admin", "/api/v1/gov/issues", 200),
        # /api/v1/gov/disputes blocked for citizen and platform_admin-only
        ("citizen", "/api/v1/gov/disputes", 403),
        ("dept_operator", "/api/v1/gov/disputes", 200),
        ("dept_supervisor", "/api/v1/gov/disputes", 200),
        ("district_admin", "/api/v1/gov/disputes", 200),
        ("state_admin", "/api/v1/gov/disputes", 200),
        ("central_admin", "/api/v1/gov/disputes", 200),
        ("platform_admin", "/api/v1/gov/disputes", 403),
        # /api/v1/admin/audit-logs requires audit:view_scoped
        ("citizen", "/api/v1/admin/audit-logs", 403),
        ("dept_operator", "/api/v1/admin/audit-logs", 403),
        ("dept_supervisor", "/api/v1/admin/audit-logs", 200),
        ("district_admin", "/api/v1/admin/audit-logs", 200),
        ("state_admin", "/api/v1/admin/audit-logs", 200),
        ("central_admin", "/api/v1/admin/audit-logs", 200),
        ("platform_admin", "/api/v1/admin/audit-logs", 200),
        # /api/v1/admin/jurisdictions requires admin roles only
        ("citizen", "/api/v1/admin/jurisdictions", 403),
        ("dept_operator", "/api/v1/admin/jurisdictions", 403),
        ("dept_supervisor", "/api/v1/admin/jurisdictions", 403),
        ("district_admin", "/api/v1/admin/jurisdictions", 200),
        ("state_admin", "/api/v1/admin/jurisdictions", 200),
        ("central_admin", "/api/v1/admin/jurisdictions", 200),
        ("platform_admin", "/api/v1/admin/jurisdictions", 200),
        # /api/v1/gov/intelligence/summary requires analytics:view_scoped
        ("citizen", "/api/v1/gov/intelligence/summary", 403),
        ("dept_operator", "/api/v1/gov/intelligence/summary", 403),
        ("dept_supervisor", "/api/v1/gov/intelligence/summary", 200),
        ("district_admin", "/api/v1/gov/intelligence/summary", 200),
        ("state_admin", "/api/v1/gov/intelligence/summary", 200),
        ("central_admin", "/api/v1/gov/intelligence/summary", 200),
        ("platform_admin", "/api/v1/gov/intelligence/summary", 200),
    ],
)
def test_consolidated_rbac_get_matrix(
    client, role_code: str, endpoint: str, expected_status: int
) -> None:
    resp = client.get(endpoint, headers=_headers(client, role_code))
    assert resp.status_code == expected_status, (
        f"Role '{role_code}' on GET {endpoint}: expected {expected_status}, got {resp.status_code}"
    )


def test_public_endpoints_remain_accessible_without_auth(client) -> None:
    for path in (
        "/api/v1/health",
        "/api/v1/public/stats",
        "/api/v1/public/map",
        "/api/v1/public/issues",
        "/api/v1/public/departments/summary",
        "/api/v1/public/projects",
    ):
        assert client.get(path).status_code == 200, f"Public route failed: {path}"


def test_production_enforces_https_supabase_url() -> None:
    prod_http = Settings(app_env="production", supabase_url="http://example.supabase.co")
    prod_https = Settings(app_env="production", supabase_url="https://example.supabase.co")
    dev_http = Settings(app_env="development", supabase_url="http://127.0.0.1:54321")
    dev_https = Settings(app_env="development", supabase_url="https://example.supabase.co")
    empty = Settings(app_env="production", supabase_url="")

    assert prod_http.is_supabase_url_valid is False
    assert prod_https.is_supabase_url_valid is True
    assert dev_http.is_supabase_url_valid is True
    assert dev_https.is_supabase_url_valid is True
    assert empty.is_supabase_url_valid is False


def test_production_database_url_fail_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.core.database as db_mod
    from app.core.config import get_settings

    saved_engine = db_mod._engine
    saved_factory = db_mod._session_factory
    try:
        # 1. Production + missing DATABASE_URL -> raises RuntimeError (never SQLite)
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("DATABASE_URL", "")
        get_settings.cache_clear()
        with pytest.raises(RuntimeError, match="DATABASE_URL must be configured"):
            db_mod.init_engine()

        # 2. Production + explicit empty/whitespace DATABASE_URL -> raises RuntimeError
        with pytest.raises(RuntimeError, match="DATABASE_URL must be configured"):
            db_mod.init_engine("   ")

        # 3. Production + SQLite DATABASE_URL -> raises RuntimeError
        with pytest.raises(RuntimeError, match="SQLite DATABASE_URL is not permitted"):
            db_mod.init_engine("sqlite:///./should_not_be_allowed.db")

        # 4. Production + valid PostgreSQL URL -> engine created lazily (no live connect)
        pg_engine = db_mod.init_engine(
            "postgresql+psycopg2://placeholder:placeholder@127.0.0.1:5432/postgres?sslmode=require"
        )
        assert pg_engine.dialect.name == "postgresql"
        pg_engine.dispose()

        # 5. Development + missing DATABASE_URL -> preserves SQLite local fallback
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("DATABASE_URL", "")
        get_settings.cache_clear()
        dev_engine = db_mod.init_engine()
        assert dev_engine.dialect.name == "sqlite"
        dev_engine.dispose()
    finally:
        db_mod._engine = saved_engine
        db_mod._session_factory = saved_factory
        get_settings.cache_clear()
