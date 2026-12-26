"""JWT verification and backend-enforced RBAC dependencies for JanaSetu.

Supported Authentication Paths (strictly separated — NO insecure fallback):
1. Supabase ES256 (Current Active Key — ECC P-256):
   - Verified via public JWKS endpoint: `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`
   - Requires `kid` header, ES256 algorithm, valid issuer, audience, `sub`, `exp`, `iat`, `role`.
   - Caches JWKS keys with TTL and built-in cooldown protection against key-lookup flooding.
   - Fails closed (HTTP 503) if JWKS endpoint is unreachable.
2. Supabase Legacy HS256 (Previously Used Key — Shared Secret):
   - Allowed ONLY when `SUPABASE_ALLOW_LEGACY_HS256=true` AND `SUPABASE_JWT_SECRET` is set.
   - NEVER used as a fallback if ES256 verification fails.
   - NEVER uses `DEMO_JWT_SECRET`.
3. Local Development Simulated Demo JWT (`iss == "janasetu-local-demo"`):
   - Allowed ONLY when `APP_ENV != "production"`, `DEMO_AUTH_ENABLED=true`, and
     `len(DEMO_JWT_SECRET) >= 32`.
   - Strictly isolated from real Supabase tokens.

Security Principle:
A verified JWT only proves WHO the caller is. Roles, permissions, and department/region
scopes are ALWAYS loaded authoritatively from the database — never trusted from JWT claims.
"""

from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Optional

import jwt
from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError, PyJWKError
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models.entities import Role, RolePermission, User, UserProfile, UserRole

logger = logging.getLogger("janasetu.security")

bearer_scheme = HTTPBearer(auto_error=False)

DEMO_JWT_ISSUER = "janasetu-local-demo"
SUPPORTED_ALGORITHMS = frozenset({"ES256", "HS256"})

# Thread-safe cache of PyJWKClient instances keyed by (jwks_url, ttl, timeout)
_jwks_lock = threading.Lock()
_jwks_clients: dict[tuple[str, int, int], PyJWKClient] = {}


def clear_jwks_cache() -> None:
    """Clear cached JWKS clients (useful in automated tests or config reloads)."""
    with _jwks_lock:
        _jwks_clients.clear()


def _get_jwks_client(jwks_url: str, ttl_seconds: int, timeout_seconds: int) -> PyJWKClient:
    cache_key = (jwks_url, ttl_seconds, timeout_seconds)
    with _jwks_lock:
        client = _jwks_clients.get(cache_key)
        if client is None:
            client = PyJWKClient(
                uri=jwks_url,
                cache_keys=True,
                max_cached_keys=16,
                cache_jwk_set=True,
                lifespan=ttl_seconds,
                timeout=timeout_seconds,
                cooldown_duration=30,
            )
            _jwks_clients[cache_key] = client
        return client


def _resolve_es256_signing_key(token: str, kid: str) -> jwt.PyJWK:
    """Look up the matching public key by `kid` from Supabase JWKS with safe error handling."""
    settings = get_settings()
    if not settings.is_supabase_jwks_configured:
        raise AppError(
            code="AUTH_NOT_CONFIGURED",
            message="Supabase URL / JWKS endpoint is not configured on the backend.",
            status_code=503,
        )

    client = _get_jwks_client(
        jwks_url=settings.resolved_jwks_url,
        ttl_seconds=settings.supabase_jwks_cache_ttl_seconds,
        timeout_seconds=settings.supabase_jwks_timeout_seconds,
    )

    try:
        return client.get_signing_key_from_jwt(token)
    except PyJWKClientConnectionError as exc:
        logger.warning("Failed to reach Supabase JWKS endpoint: %s", type(exc).__name__)
        raise AppError(
            code="AUTH_PROVIDER_UNAVAILABLE",
            message="Authentication signing keys are temporarily unavailable. Please try again.",
            status_code=503,
        ) from exc
    except PyJWKClientError as first_err:
        # Possible key rotation: attempt one guarded refresh (PyJWKClient enforces cooldown).
        try:
            refreshed_keys = client.get_signing_keys(refresh=True)
            for key in refreshed_keys:
                if key.key_id == kid:
                    return key
        except PyJWKClientConnectionError as conn_err:
            logger.warning("JWKS refresh connection failed: %s", type(conn_err).__name__)
            raise AppError(
                code="AUTH_PROVIDER_UNAVAILABLE",
                message="Authentication signing keys are temporarily unavailable. Please try again.",
                status_code=503,
            ) from conn_err
        except PyJWKClientError:
            pass
        logger.info("Unknown JWT signing key id requested: %s", kid[:32])
        raise AppError(
            code="UNKNOWN_SIGNING_KEY",
            message="Authentication token signing key is not recognized.",
            status_code=401,
        ) from first_err
    except (PyJWKError, ValueError, KeyError) as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token key metadata is invalid.",
            status_code=401,
        ) from exc


@dataclass
class AuthContext:
    """Resolved authenticated user identity, roles, scopes, and permissions."""

    user_id: uuid.UUID
    email: str
    full_name: str
    phone: Optional[str]
    preferred_language: str
    is_demo_account: bool
    auth_source: str  # "supabase_es256" | "supabase_hs256_legacy" | "demo_local"
    roles: list[dict] = field(default_factory=list)
    role_codes: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    department_ids: list[Optional[uuid.UUID]] = field(default_factory=list)
    region_ids: list[Optional[uuid.UUID]] = field(default_factory=list)


def create_dev_demo_jwt(user: User, role_codes: list[str], ttl_seconds: int = 3600) -> str:
    """Sign a real HS256 JWT strictly for local development simulated demo logins."""
    settings = get_settings()
    if not settings.effective_demo_auth_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Simulated demo authentication is disabled in this environment.",
            status_code=404,
        )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "aud": settings.supabase_jwt_audience,
        "iss": DEMO_JWT_ISSUER,
        "role": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
        "app_metadata": {"auth_source": "demo_local", "is_demo": True},
        "user_metadata": {"role_hint": role_codes[0] if role_codes else "citizen"},
    }
    return jwt.encode(payload, settings.demo_jwt_secret.strip(), algorithm="HS256")


def _verify_supabase_es256(token: str, header: dict) -> tuple[dict, str]:
    """Verify current Supabase ES256 access token strictly against public JWKS."""
    settings = get_settings()
    kid = header.get("kid")
    if not isinstance(kid, str) or not kid.strip():
        raise AppError(
            code="MISSING_KEY_ID",
            message="Authentication token is missing a signing key identifier (kid).",
            status_code=401,
        )

    signing_key = _resolve_es256_signing_key(token, kid.strip())

    # Reject non-EC/non-ES256 key confusion defensively
    key_alg = getattr(signing_key, "algorithm_name", None)
    if key_alg and key_alg != "ES256":
        raise AppError(
            code="UNSUPPORTED_ALGORITHM",
            message="Resolved signing key algorithm does not match ES256.",
            status_code=401,
        )

    try:
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            audience=settings.supabase_jwt_audience,
            issuer=settings.expected_supabase_issuer or None,
            options={"require": ["sub", "exp", "iat", "aud", "iss", "role"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Your session token has expired. Please sign in again.",
            status_code=401,
        ) from exc
    except jwt.InvalidIssuerError as exc:
        raise AppError(
            code="INVALID_ISSUER",
            message="Authentication token issuer is not trusted.",
            status_code=401,
        ) from exc
    except jwt.InvalidAudienceError as exc:
        raise AppError(
            code="INVALID_AUDIENCE",
            message="Authentication token audience is invalid.",
            status_code=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token is invalid.",
            status_code=401,
            details=str(exc) if settings.debug else None,
        ) from exc

    if claims.get("iss") == DEMO_JWT_ISSUER:
        raise AppError(
            code="INVALID_ISSUER",
            message="Development demo issuer is not allowed on ES256 Supabase tokens.",
            status_code=401,
        )
    if claims.get("role") != "authenticated":
        raise AppError(
            code="INVALID_TOKEN_ROLE",
            message="Token role claim is not permitted for user API access.",
            status_code=401,
        )
    return claims, "supabase_es256"


def _verify_demo_hs256(token: str) -> tuple[dict, str]:
    """Verify local dev simulated demo HS256 JWT (strictly blocked in production)."""
    settings = get_settings()
    if not settings.effective_demo_auth_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Simulated demo authentication is disabled in this environment.",
            status_code=401,
        )
    try:
        claims = jwt.decode(
            token,
            settings.demo_jwt_secret.strip(),
            algorithms=["HS256"],
            audience=settings.supabase_jwt_audience,
            issuer=DEMO_JWT_ISSUER,
            options={"require": ["sub", "exp", "iat", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Your demo session token has expired. Please sign in again.",
            status_code=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token is invalid.",
            status_code=401,
        ) from exc

    return claims, "demo_local"


def _verify_supabase_legacy_hs256(token: str) -> tuple[dict, str]:
    """Verify previously issued Supabase HS256 JWT ONLY when legacy secret is configured."""
    settings = get_settings()
    if not settings.is_supabase_legacy_hs256_configured:
        raise AppError(
            code="LEGACY_HS256_DISABLED",
            message="Legacy HS256 token verification is not enabled on the backend.",
            status_code=401,
        )

    expected_iss = settings.expected_supabase_issuer
    required_claims = ["sub", "exp", "iat", "aud"]
    if expected_iss:
        required_claims.append("iss")

    try:
        claims = jwt.decode(
            token,
            settings.supabase_jwt_secret.strip(),
            algorithms=["HS256"],
            audience=settings.supabase_jwt_audience,
            issuer=expected_iss if expected_iss else None,
            options={"require": required_claims},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Your session token has expired. Please sign in again.",
            status_code=401,
        ) from exc
    except jwt.InvalidIssuerError as exc:
        raise AppError(
            code="INVALID_ISSUER",
            message="Authentication token issuer is not trusted.",
            status_code=401,
        ) from exc
    except jwt.InvalidAudienceError as exc:
        raise AppError(
            code="INVALID_AUDIENCE",
            message="Authentication token audience is invalid.",
            status_code=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token is invalid.",
            status_code=401,
            details=str(exc) if settings.debug else None,
        ) from exc

    if claims.get("iss") == DEMO_JWT_ISSUER:
        raise AppError(
            code="INVALID_ISSUER",
            message="Development demo token cannot be verified as a Supabase legacy token.",
            status_code=401,
        )
    role_claim = claims.get("role")
    if role_claim is not None and role_claim != "authenticated":
        raise AppError(
            code="INVALID_TOKEN_ROLE",
            message="Token role claim is not permitted for user API access.",
            status_code=401,
        )

    return claims, "supabase_hs256_legacy"


def decode_and_verify_jwt(token: str) -> tuple[dict, str]:
    """Route JWT strictly by header algorithm to its dedicated verifier (no fallbacks)."""
    if not token or token.count(".") != 2:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token format is invalid.",
            status_code=401,
        )

    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token header is invalid.",
            status_code=401,
        ) from exc

    alg = header.get("alg")
    if not isinstance(alg, str) or alg not in SUPPORTED_ALGORITHMS:
        raise AppError(
            code="UNSUPPORTED_ALGORITHM",
            message="Authentication token algorithm is not supported.",
            status_code=401,
        )

    # Path 1: Current Supabase ES256 (ECC P-256) via public JWKS — NEVER falls back to HS256
    if alg == "ES256":
        return _verify_supabase_es256(token, header)

    # Path 2: HS256 — peek ONLY `iss` to separate local dev demo vs. Supabase legacy HS256
    try:
        unverified_claims = jwt.decode(
            token,
            options={"verify_signature": False, "verify_exp": False, "verify_aud": False, "verify_iss": False},
        )
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token payload is invalid.",
            status_code=401,
        ) from exc

    if unverified_claims.get("iss") == DEMO_JWT_ISSUER:
        return _verify_demo_hs256(token)

    return _verify_supabase_legacy_hs256(token)


def build_auth_context(db: Session, user: User, auth_source: str) -> AuthContext:
    """Load profile, active scoped role assignments, and deduplicated permissions from DB."""
    stmt = (
        select(UserRole)
        .where(UserRole.user_id == user.id, UserRole.is_active.is_(True))
        .options(
            joinedload(UserRole.role).joinedload(Role.permissions).joinedload(RolePermission.permission),
            joinedload(UserRole.region),
            joinedload(UserRole.department),
        )
    )
    assignments = db.execute(stmt).unique().scalars().all()

    roles_out: list[dict] = []
    role_codes: list[str] = []
    perm_set: set[str] = set()
    dept_ids: list[Optional[uuid.UUID]] = []
    region_ids: list[Optional[uuid.UUID]] = []

    for ur in assignments:
        role = ur.role
        if role.code not in role_codes:
            role_codes.append(role.code)
        roles_out.append(
            {
                "role_code": role.code,
                "role_name": role.name_en,
                "region_id": ur.region_id,
                "region_name": ur.region.name_en if ur.region else None,
                "department_id": ur.department_id,
                "department_name": ur.department.name_en if ur.department else None,
            }
        )
        dept_ids.append(ur.department_id)
        region_ids.append(ur.region_id)
        for rp in role.permissions:
            perm_set.add(rp.permission.code)

    profile: Optional[UserProfile] = user.profile
    return AuthContext(
        user_id=user.id,
        email=user.email,
        full_name=profile.full_name if profile else user.email.split("@")[0],
        phone=profile.phone if profile else None,
        preferred_language=profile.preferred_language if profile else "en",
        is_demo_account=user.is_demo_account,
        auth_source=auth_source,
        roles=roles_out,
        role_codes=role_codes,
        permissions=sorted(perm_set),
        department_ids=dept_ids,
        region_ids=region_ids,
    )


def get_current_claims(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
) -> tuple[dict, str]:
    """Validate Bearer token and return decoded claims (used by profile sync endpoint)."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            code="UNAUTHENTICATED",
            message="Authentication credentials are required.",
            status_code=401,
        )
    return decode_and_verify_jwt(credentials.credentials)


def get_current_user(
    claims_and_source: tuple[dict, str] = Depends(get_current_claims),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Resolve authenticated active user and RBAC context from database."""
    claims, auth_source = claims_and_source
    try:
        user_uuid = uuid.UUID(str(claims["sub"]))
    except (ValueError, KeyError) as exc:
        raise AppError(
            code="INVALID_TOKEN_SUBJECT",
            message="Authentication token subject is invalid.",
            status_code=401,
        ) from exc

    user = db.execute(
        select(User).where(User.id == user_uuid).options(joinedload(User.profile))
    ).scalar_one_or_none()

    if user is None:
        raise AppError(
            code="PROFILE_NOT_SYNCED",
            message="User profile not initialised yet. Call POST /api/v1/auth/sync-profile first.",
            status_code=403,
        )
    if not user.is_active:
        raise AppError(
            code="ACCOUNT_DISABLED",
            message="This account has been deactivated.",
            status_code=403,
        )

    return build_auth_context(db, user, auth_source)


def require_roles(allowed_roles: Iterable[str]) -> Callable[[AuthContext], AuthContext]:
    """Dependency enforcing that the user holds at least one of `allowed_roles`."""
    allowed_set = set(allowed_roles)

    def _checker(current_user: AuthContext = Depends(get_current_user)) -> AuthContext:
        if not allowed_set.intersection(current_user.role_codes):
            raise AppError(
                code="FORBIDDEN",
                message="You do not have the required role to access this resource.",
                status_code=403,
            )
        return current_user

    return _checker


def require_permission(permission_code: str) -> Callable[[AuthContext], AuthContext]:
    """Dependency enforcing that the user's active roles grant `permission_code`."""

    def _checker(current_user: AuthContext = Depends(get_current_user)) -> AuthContext:
        if permission_code not in current_user.permissions:
            raise AppError(
                code="FORBIDDEN",
                message=f"Missing required permission: {permission_code}.",
                status_code=403,
            )
        return current_user

    return _checker
