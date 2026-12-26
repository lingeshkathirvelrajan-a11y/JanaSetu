"""Day 4 + ES256 JWKS upgrade tests: ES256, legacy HS256, dev demo, and RBAC."""

from __future__ import annotations

import base64
import json
import uuid

import pytest
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

from app.core.config import get_settings
from app.core.security import clear_jwks_cache
from tests.conftest import (
    TEST_DEMO_ADMIN_EMAIL,
    TEST_DEMO_ADMIN_PASSWORD,
    TEST_DEMO_SECRET,
    TEST_ES256_KID,
    TEST_SUPABASE_ISSUER,
    make_test_es256_jwt,
    make_test_jwk,
    make_test_jwt,
)


class FakeJWKSClient:
    """Offline stand-in for PyJWKClient (no live network requests in tests)."""

    def __init__(self, keys: list | None = None, error: Exception | None = None) -> None:
        self._keys = keys or []
        self._error = error

    def get_signing_key_from_jwt(self, token: str):
        if self._error is not None:
            raise self._error
        import jwt

        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        for key in self._keys:
            if key.key_id == kid:
                return key
        raise PyJWKClientError(f"Unable to find a signing key that matches: {kid}")

    def get_signing_keys(self, refresh: bool = False):
        if self._error is not None:
            raise self._error
        return self._keys


def _patch_fake_jwks(monkeypatch: pytest.MonkeyPatch, fake_client: FakeJWKSClient) -> None:
    monkeypatch.setattr("app.core.security._get_jwks_client", lambda **_kwargs: fake_client)


# ---------------------------------------------------------------------------
# 1–8. ES256 JWKS Verification Tests
# ---------------------------------------------------------------------------

def test_valid_es256_token_syncs_as_citizen_and_enforces_rbac(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    uid = str(uuid.uuid4())
    # Even if user_metadata tries to claim platform_admin, backend ignores it!
    token = make_test_es256_jwt(
        priv,
        sub=uid,
        email="es256.citizen@example.com",
        extra_claims={"user_metadata": {"full_name": "ES256 Resident", "role": "platform_admin"}},
    )
    headers = {"Authorization": f"Bearer {token}"}

    synced = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert synced.status_code == 200
    body = synced.json()
    assert body["auth_source"] == "supabase_es256"
    assert body["role_codes"] == ["citizen"]
    assert body["full_name"] == "ES256 Resident"

    # Citizen can access /citizen/overview but NOT /gov or /admin
    assert client.get("/api/v1/citizen/overview", headers=headers).status_code == 200
    assert client.get("/api/v1/gov/overview", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=headers).status_code == 403


def test_es256_sync_profile_retry_is_idempotent_and_me_matches(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    from app.core.database import get_session_factory
    from app.models.entities import User, UserProfile, UserRole

    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    uid = str(uuid.uuid4())
    email = "idempotent.user@example.com"
    token = make_test_es256_jwt(priv, sub=uid, email=email, full_name="Repeat User")
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    second = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    me_resp = client.get("/api/v1/me", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == uid
    assert me_resp.json()["auth_source"] == "supabase_es256"
    assert me_resp.json()["role_codes"] == ["citizen"]

    session = get_session_factory()()
    try:
        uid_obj = uuid.UUID(uid)
        assert session.query(User).filter(User.id == uid_obj).count() == 1
        assert session.query(UserProfile).filter(UserProfile.user_id == uid_obj).count() == 1
        assert session.query(UserRole).filter(UserRole.user_id == uid_obj).count() == 1
    finally:
        session.close()


def test_sync_profile_blocks_email_conflict_and_disabled_user(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    from app.core.database import get_session_factory
    from app.models.entities import User

    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    # Email conflict with existing seeded demo user must return 409 (no account takeover)
    conflict_tok = make_test_es256_jwt(
        priv, sub=str(uuid.uuid4()), email="citizen.demo@janasetu.local"
    )
    r_conflict = client.post(
        "/api/v1/auth/sync-profile",
        headers={"Authorization": f"Bearer {conflict_tok}"},
        json={},
    )
    assert r_conflict.status_code == 409
    assert r_conflict.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    # Disabled user cannot call sync-profile
    uid = str(uuid.uuid4())
    user_tok = make_test_es256_jwt(priv, sub=uid, email="disable.me@example.com")
    headers = {"Authorization": f"Bearer {user_tok}"}
    assert client.post("/api/v1/auth/sync-profile", headers=headers, json={}).status_code == 200

    session = get_session_factory()()
    try:
        u = session.get(User, uuid.UUID(uid))
        u.is_active = False
        session.commit()
    finally:
        session.close()

    r_disabled = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert r_disabled.status_code == 403
    assert r_disabled.json()["error"]["code"] == "ACCOUNT_DISABLED"


def test_invalid_es256_signature_returns_401(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair, es256_other_keypair
) -> None:
    _priv, pub = es256_keypair
    other_priv, _other_pub = es256_other_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    forged = make_test_es256_jwt(other_priv, sub=str(uuid.uuid4()), email="evil@example.com")
    resp = client.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_TOKEN"


def test_expired_es256_token_returns_401(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    expired = make_test_es256_jwt(priv, sub=str(uuid.uuid4()), email="exp@example.com", expired=True)
    resp = client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_es256_wrong_issuer_and_audience_rejected(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    bad_iss = make_test_es256_jwt(
        priv, sub=str(uuid.uuid4()), email="iss@example.com", iss="https://untrusted.example.com/auth/v1"
    )
    r_iss = client.get("/api/v1/me", headers={"Authorization": f"Bearer {bad_iss}"})
    assert r_iss.status_code == 401
    assert r_iss.json()["error"]["code"] == "INVALID_ISSUER"

    bad_aud = make_test_es256_jwt(priv, sub=str(uuid.uuid4()), email="aud@example.com", aud="wrong-aud")
    r_aud = client.get("/api/v1/me", headers={"Authorization": f"Bearer {bad_aud}"})
    assert r_aud.status_code == 401
    assert r_aud.json()["error"]["code"] == "INVALID_AUDIENCE"


def test_es256_missing_or_unknown_kid_rejected(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub, kid=TEST_ES256_KID)]))

    no_kid = make_test_es256_jwt(priv, sub=str(uuid.uuid4()), email="nk@example.com", kid=None)
    r_missing = client.get("/api/v1/me", headers={"Authorization": f"Bearer {no_kid}"})
    assert r_missing.status_code == 401
    assert r_missing.json()["error"]["code"] == "MISSING_KEY_ID"

    unknown_kid = make_test_es256_jwt(priv, sub=str(uuid.uuid4()), email="uk@example.com", kid="unknown-kid-999")
    r_unknown = client.get("/api/v1/me", headers={"Authorization": f"Bearer {unknown_kid}"})
    assert r_unknown.status_code == 401
    assert r_unknown.json()["error"]["code"] == "UNKNOWN_SIGNING_KEY"


def test_es256_jwks_unavailable_fails_closed_503(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    priv, _pub = es256_keypair
    _patch_fake_jwks(
        monkeypatch,
        FakeJWKSClient(error=PyJWKClientConnectionError("Simulated network outage")),
    )

    token = make_test_es256_jwt(priv, sub=str(uuid.uuid4()), email="net@example.com")
    resp = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "AUTH_PROVIDER_UNAVAILABLE"


def test_es256_service_role_claim_rejected(
    client, monkeypatch: pytest.MonkeyPatch, es256_keypair
) -> None:
    priv, pub = es256_keypair
    _patch_fake_jwks(monkeypatch, FakeJWKSClient(keys=[make_test_jwk(pub)]))

    svc_tok = make_test_es256_jwt(priv, sub=str(uuid.uuid4()), email="svc@example.com", role="service_role")
    resp = client.get("/api/v1/me", headers={"Authorization": f"Bearer {svc_tok}"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_TOKEN_ROLE"


def test_unsupported_algorithms_including_none_rejected(client) -> None:
    def _b64(obj: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()

    alg_none = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': str(uuid.uuid4()), 'exp': 9999999999})}."
    r_none = client.get("/api/v1/me", headers={"Authorization": f"Bearer {alg_none}"})
    assert r_none.status_code == 401
    assert r_none.json()["error"]["code"] == "UNSUPPORTED_ALGORITHM"

    hs512 = make_test_jwt(str(uuid.uuid4()), "h512@example.com", alg="HS512")
    r_512 = client.get("/api/v1/me", headers={"Authorization": f"Bearer {hs512}"})
    assert r_512.status_code == 401
    assert r_512.json()["error"]["code"] == "UNSUPPORTED_ALGORITHM"


# ---------------------------------------------------------------------------
# 9–11. Legacy HS256 Compatibility Tests
# ---------------------------------------------------------------------------

def test_valid_legacy_hs256_when_explicitly_configured(client) -> None:
    uid = str(uuid.uuid4())
    token = make_test_jwt(uid, "legacy.citizen@example.com", full_name="Legacy Resident")
    headers = {"Authorization": f"Bearer {token}"}

    synced = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert synced.status_code == 200
    body = synced.json()
    assert body["auth_source"] == "supabase_hs256_legacy"
    assert body["role_codes"] == ["citizen"]
    assert client.get("/api/v1/citizen/overview", headers=headers).status_code == 200
    assert client.get("/api/v1/gov/overview", headers=headers).status_code == 403


def test_invalid_legacy_hs256_and_demo_secret_cannot_cross_verify(client) -> None:
    # Wrong secret
    bad = make_test_jwt(str(uuid.uuid4()), "x@example.com", secret="wrong-secret-padding-length-32-chars")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {bad}"}).status_code == 401

    # Token signed with DEMO_JWT_SECRET claiming Supabase issuer MUST fail legacy verification
    confused = make_test_jwt(
        str(uuid.uuid4()),
        "x@example.com",
        secret=TEST_DEMO_SECRET,
        iss=TEST_SUPABASE_ISSUER,
    )
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {confused}"}).status_code == 401


def test_legacy_hs256_rejected_when_unconfigured_or_disabled(client, monkeypatch: pytest.MonkeyPatch) -> None:
    token = make_test_jwt(str(uuid.uuid4()), "legacy@example.com")

    monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
    get_settings.cache_clear()
    resp_empty = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert resp_empty.status_code == 401
    assert resp_empty.json()["error"]["code"] == "LEGACY_HS256_DISABLED"

    monkeypatch.setenv("SUPABASE_JWT_SECRET", "some-secret-but-flag-disabled-32-ch")
    monkeypatch.setenv("SUPABASE_ALLOW_LEGACY_HS256", "false")
    get_settings.cache_clear()
    resp_off = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert resp_off.status_code == 401
    assert resp_off.json()["error"]["code"] == "LEGACY_HS256_DISABLED"
    get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 12–16. Baseline Auth, Demo Lockout, Profile Sync & RBAC Regression Tests
# ---------------------------------------------------------------------------

def test_protected_routes_reject_unauthenticated_401(client) -> None:
    for path in ["/api/v1/me", "/api/v1/citizen/overview", "/api/v1/gov/overview", "/api/v1/admin/overview"]:
        resp = client.get(path)
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "UNAUTHENTICATED"


def test_new_user_sync_strictly_assigns_citizen_only(client) -> None:
    new_uid = str(uuid.uuid4())
    token = make_test_jwt(new_uid, "resident.new@example.com", full_name="Ravi Resident")
    headers = {"Authorization": f"Bearer {token}"}

    pre = client.get("/api/v1/me", headers=headers)
    assert pre.status_code == 403
    assert pre.json()["error"]["code"] == "PROFILE_NOT_SYNCED"

    synced = client.post(
        "/api/v1/auth/sync-profile",
        headers=headers,
        json={"full_name": "Ravi Resident", "preferred_language": "ta"},
    )
    assert synced.status_code == 200
    body = synced.json()
    assert body["role_codes"] == ["citizen"]
    assert body["preferred_language"] == "ta"
    assert "issue:create" in body["permissions"]
    assert "verification:approve" not in body["permissions"]

    updated = client.patch("/api/v1/me", headers=headers, json={"full_name": "Ravi K."})
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Ravi K."


def test_rbac_matrix_across_demo_roles(client) -> None:
    def login_demo(email: str) -> str:
        resp = client.post("/api/v1/auth/demo-token", json={"email": email})
        assert resp.status_code == 200
        assert "SIMULATED" in resp.json()["warning"]
        assert resp.json()["user"]["auth_source"] == "demo_local"
        return resp.json()["access_token"]

    citizen_tok = login_demo("citizen.demo@janasetu.local")
    operator_tok = login_demo("operator.demo@janasetu.local")
    supervisor_tok = login_demo("supervisor.demo@janasetu.local")
    district_tok = login_demo("district.demo@janasetu.local")
    platform_tok = login_demo("platform.demo@janasetu.local")

    assert client.get("/api/v1/citizen/overview", headers={"Authorization": f"Bearer {citizen_tok}"}).status_code == 200
    assert client.get("/api/v1/gov/overview", headers={"Authorization": f"Bearer {citizen_tok}"}).status_code == 403
    assert client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {citizen_tok}"}).status_code == 403

    assert client.get("/api/v1/gov/overview", headers={"Authorization": f"Bearer {operator_tok}"}).status_code == 200
    assert client.get("/api/v1/citizen/overview", headers={"Authorization": f"Bearer {operator_tok}"}).status_code == 403
    assert client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {operator_tok}"}).status_code == 403

    assert client.get("/api/v1/gov/overview", headers={"Authorization": f"Bearer {supervisor_tok}"}).status_code == 200
    assert client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {supervisor_tok}"}).status_code == 403

    assert client.get("/api/v1/gov/overview", headers={"Authorization": f"Bearer {district_tok}"}).status_code == 200
    admin_resp = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {district_tok}"})
    assert admin_resp.status_code == 200
    assert admin_resp.json()["role_count"] == 8

    assert client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {platform_tok}"}).status_code == 200
    assert client.get("/api/v1/gov/overview", headers={"Authorization": f"Bearer {platform_tok}"}).status_code == 200
    assert client.get("/api/v1/citizen/overview", headers={"Authorization": f"Bearer {platform_tok}"}).status_code == 200


def test_demo_auth_and_demo_tokens_blocked_in_production(client, monkeypatch: pytest.MonkeyPatch) -> None:
    # Issue a valid demo token while still in dev mode
    dev_tok = client.post("/api/v1/auth/demo-token", json={"email": "citizen.demo@janasetu.local"}).json()["access_token"]

    # Switch to production — BOTH issuing AND accepting demo tokens MUST fail!
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    clear_jwks_cache()
    assert client.get("/api/v1/auth/demo-accounts").status_code == 404
    assert client.post("/api/v1/auth/demo-token", json={"email": "citizen.demo@janasetu.local"}).status_code == 404
    demo_use = client.get("/api/v1/me", headers={"Authorization": f"Bearer {dev_tok}"})
    assert demo_use.status_code == 401
    assert demo_use.json()["error"]["code"] == "DEMO_AUTH_DISABLED"
    get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 17–21. Dev-Only Demo Admin Credential Login & Security Tests
# ---------------------------------------------------------------------------

def test_demo_admin_info_and_valid_login_grant_verified_admin_access(client) -> None:
    info_resp = client.get("/api/v1/auth/demo-admin-info")
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["enabled"] is True
    assert info["email"] == TEST_DEMO_ADMIN_EMAIL
    assert info["password"] == TEST_DEMO_ADMIN_PASSWORD
    assert info["role_code"] == "platform_admin"
    assert info["account_type"] == "Demo Administrator"

    login_resp = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert "SIMULATED" in body["warning"]
    assert body["user"]["auth_source"] == "demo_local"
    assert body["user"]["is_demo_account"] is True
    assert "platform_admin" in body["user"]["role_codes"]
    assert "audit:view_scoped" in body["user"]["permissions"]

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/api/v1/admin/overview", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/jurisdictions", headers=headers).status_code == 200
    assert client.get("/api/v1/gov/overview", headers=headers).status_code == 200
    assert client.get("/api/v1/gov/intelligence/summary", headers=headers).status_code == 200
    assert client.get("/api/v1/notifications", headers=headers).status_code == 200
    # Privacy boundary remains enforced for platform_admin-only
    assert client.get("/api/v1/gov/disputes", headers=headers).status_code == 403


def test_demo_admin_rejects_invalid_credentials_and_email_case_insensitive(client) -> None:
    wrong_pw = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": "WrongPassword123!"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"

    wrong_email = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": "citizen.demo@janasetu.local", "password": TEST_DEMO_ADMIN_PASSWORD},
    )
    assert wrong_email.status_code == 401
    assert wrong_email.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Case-insensitive email matching still succeeds with exact password
    upper_ok = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL.upper(), "password": TEST_DEMO_ADMIN_PASSWORD},
    )
    assert upper_ok.status_code == 200


def test_demo_admin_never_auto_promotes_non_admin_or_real_user(client, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.database import get_session_factory
    from app.models.entities import Role, User, UserProfile, UserRole

    # Target points to a demo citizen (must return 403, never auto-assign platform_admin)
    monkeypatch.setenv("DEMO_ADMIN_TARGET_EMAIL", "citizen.demo@janasetu.local")
    get_settings.cache_clear()
    denied = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "INSUFFICIENT_PERMISSIONS"

    # Confirm the citizen account was NOT promoted
    session = get_session_factory()()
    try:
        citizen = session.query(User).filter(User.email == "citizen.demo@janasetu.local").one()
        role_codes = [
            session.get(Role, ur.role_id).code
            for ur in session.query(UserRole).filter(UserRole.user_id == citizen.id, UserRole.is_active.is_(True)).all()
        ]
        assert role_codes == ["citizen"]

        # Create a real (is_demo_account=False) user holding platform_admin and confirm demo login refuses it
        real_id = uuid.uuid4()
        admin_role = session.query(Role).filter(Role.code == "platform_admin").one()
        session.add(User(id=real_id, email="real.admin@example.com", is_active=True, is_demo_account=False))
        session.flush()
        session.add(UserProfile(user_id=real_id, full_name="Real Admin"))
        session.add(UserRole(user_id=real_id, role_id=admin_role.id, is_active=True))
        session.commit()
    finally:
        session.close()

    monkeypatch.setenv("DEMO_ADMIN_TARGET_EMAIL", "real.admin@example.com")
    get_settings.cache_clear()
    real_refused = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    )
    assert real_refused.status_code == 404
    assert real_refused.json()["error"]["code"] == "DEMO_ACCOUNT_NOT_FOUND"
    get_settings.cache_clear()


def test_demo_admin_unavailable_in_production_and_when_disabled(client, monkeypatch: pytest.MonkeyPatch) -> None:
    dev_login = client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    )
    assert dev_login.status_code == 200
    dev_admin_token = dev_login.json()["access_token"]

    # Production MUST block info, login, AND token use
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    clear_jwks_cache()
    assert client.get("/api/v1/auth/demo-admin-info").status_code == 404
    assert client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    ).status_code == 404
    assert client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {dev_admin_token}"},
    ).status_code == 401

    # Development with blank password MUST also disable demo admin endpoints
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "")
    get_settings.cache_clear()
    assert client.get("/api/v1/auth/demo-admin-info").status_code == 404
    assert client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    ).status_code == 404

    # Development with DEMO_AUTH_ENABLED=false MUST also disable demo admin endpoints
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", TEST_DEMO_ADMIN_PASSWORD)
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "false")
    get_settings.cache_clear()
    assert client.get("/api/v1/auth/demo-admin-info").status_code == 404
    assert client.post(
        "/api/v1/auth/demo-admin-login",
        json={"email": TEST_DEMO_ADMIN_EMAIL, "password": TEST_DEMO_ADMIN_PASSWORD},
    ).status_code == 404
    get_settings.cache_clear()


def test_demo_citizen_info_login_rbac_and_prod_block(client, monkeypatch: pytest.MonkeyPatch) -> None:
    info_resp = client.get("/api/v1/auth/demo-citizen-info")
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["enabled"] is True
    assert info["email"] == "citizen@janasetu.demo"
    assert info["role_code"] == "citizen"
    assert info["account_type"] == "Citizen Demo"

    # Bad password rejected
    bad = client.post(
        "/api/v1/auth/demo-citizen-login",
        json={"email": info["email"], "password": "WrongPassword!999"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Valid login returns citizen-scoped JWT only
    ok = client.post(
        "/api/v1/auth/demo-citizen-login",
        json={"email": info["email"], "password": info["password"]},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["user"]["role_codes"] == ["citizen"]
    hdrs = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/api/v1/citizen/overview", headers=hdrs).status_code == 200
    assert client.get("/api/v1/gov/overview", headers=hdrs).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=hdrs).status_code == 403

    # Production MUST block info, login, AND token usage
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    clear_jwks_cache()
    assert client.get("/api/v1/auth/demo-citizen-info").status_code == 404
    assert client.post(
        "/api/v1/auth/demo-citizen-login",
        json={"email": info["email"], "password": info["password"]},
    ).status_code == 404
    assert client.get("/api/v1/citizen/overview", headers=hdrs).status_code == 401
    get_settings.cache_clear()
