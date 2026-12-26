"""Shared Pytest fixtures using isolated SQLite DB + generated EC P-256 & HS256 test keys."""

from __future__ import annotations

import json
import tempfile
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

TEST_SUPABASE_URL = "https://mockproject.supabase.co"
TEST_SUPABASE_ISSUER = f"{TEST_SUPABASE_URL}/auth/v1"
TEST_JWT_SECRET = "test-only-legacy-hs256-secret-not-prod-32chars"
TEST_DEMO_SECRET = "test-only-demo-secret-different-from-legacy-32c"
TEST_DEMO_ADMIN_EMAIL = "admin@janasetu.demo"
TEST_DEMO_ADMIN_PASSWORD = "JanaSetu@Admin2027"
TEST_ES256_KID = "test-es256-kid-001"


@pytest.fixture(scope="session")
def es256_keypair():
    """Generate a throwaway ECC P-256 keypair purely for automated unit tests."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    return private_key, public_key


@pytest.fixture(scope="session")
def es256_other_keypair():
    """Second ECC P-256 keypair for invalid-signature testing."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


def make_test_jwk(public_key, kid: str = TEST_ES256_KID) -> jwt.PyJWK:
    """Convert an ECC public key into a PyJWK object with ES256 metadata."""
    jwk_dict = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(public_key))
    jwk_dict["kid"] = kid
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"
    return jwt.PyJWK.from_dict(jwk_dict, algorithm="ES256")


@pytest.fixture()
def test_env(monkeypatch: pytest.MonkeyPatch) -> Generator[Path, None, None]:
    """Configure isolated temporary SQLite DB and explicit test auth settings."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "janasetu_test.sqlite"
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("DEBUG", "false")
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
        monkeypatch.setenv("SUPABASE_URL", TEST_SUPABASE_URL)
        monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")
        monkeypatch.setenv("SUPABASE_ALLOW_LEGACY_HS256", "true")
        monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_JWT_SECRET)
        monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
        monkeypatch.setenv("DEMO_JWT_SECRET", TEST_DEMO_SECRET)
        monkeypatch.setenv("DEMO_ADMIN_EMAIL", TEST_DEMO_ADMIN_EMAIL)
        monkeypatch.setenv("DEMO_ADMIN_PASSWORD", TEST_DEMO_ADMIN_PASSWORD)
        monkeypatch.setenv("DEMO_ADMIN_TARGET_EMAIL", "platform.demo@janasetu.local")

        from app.core.config import get_settings
        from app.core.database import Base, get_session_factory, init_engine
        from app.core.security import clear_jwks_cache
        from app.models import entities as _entities  # noqa: F401
        from app.services.seed_service import seed_database

        get_settings.cache_clear()
        clear_jwks_cache()
        engine = init_engine(f"sqlite:///{db_path.as_posix()}")
        Base.metadata.create_all(bind=engine)
        session = get_session_factory()()
        try:
            seed_database(session)
        finally:
            session.close()

        yield db_path

        engine.dispose()
        get_settings.cache_clear()
        clear_jwks_cache()


@pytest.fixture()
def client(test_env: Path) -> Generator[TestClient, None, None]:
    from app.main import create_app

    app = create_app()
    with TestClient(app) as tc:
        yield tc


def make_test_jwt(
    sub: str,
    email: str,
    secret: str = TEST_JWT_SECRET,
    expired: bool = False,
    full_name: str = "Test Citizen",
    iss: str = TEST_SUPABASE_ISSUER,
    aud: str = "authenticated",
    role: str = "authenticated",
    alg: str = "HS256",
    extra_claims: dict | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": sub,
        "email": email,
        "aud": aud,
        "iss": iss,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "user_metadata": {"full_name": full_name},
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, secret, algorithm=alg)


def make_test_es256_jwt(
    private_key,
    sub: str,
    email: str,
    kid: str | None = TEST_ES256_KID,
    expired: bool = False,
    iss: str = TEST_SUPABASE_ISSUER,
    aud: str = "authenticated",
    role: str = "authenticated",
    full_name: str = "ES256 Citizen",
    extra_claims: dict | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": sub,
        "email": email,
        "aud": aud,
        "iss": iss,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "user_metadata": {"full_name": full_name},
    }
    if extra_claims:
        payload.update(extra_claims)
    headers = {"kid": kid} if kid is not None else {}
    return jwt.encode(payload, private_key, algorithm="ES256", headers=headers)
