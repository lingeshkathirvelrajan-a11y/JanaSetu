"""Authentication, profile sync, and dev-only simulated demo login endpoints (Day 4)."""

from __future__ import annotations

import hmac
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import (
    AuthContext,
    build_auth_context,
    create_dev_demo_jwt,
    get_current_claims,
    get_current_user,
)
from app.models.entities import AuditLog, Role, User, UserProfile, UserRole
from app.schemas.auth import (
    AuthenticatedUserOut,
    DemoAccountOut,
    DemoAdminInfoOut,
    DemoAdminLoginRequest,
    DemoCitizenInfoOut,
    DemoCitizenLoginRequest,
    DemoTokenRequest,
    DemoTokenResponse,
    ProfileUpdateRequest,
    UserRoleOut,
)

router = APIRouter(tags=["Auth & Profile"])


def _to_user_out(ctx: AuthContext) -> AuthenticatedUserOut:
    return AuthenticatedUserOut(
        id=ctx.user_id,
        email=ctx.email,
        full_name=ctx.full_name,
        phone=ctx.phone,
        preferred_language=ctx.preferred_language,
        is_demo_account=ctx.is_demo_account,
        roles=[UserRoleOut(**r) for r in ctx.roles],
        role_codes=ctx.role_codes,
        permissions=ctx.permissions,
        auth_source=ctx.auth_source,
    )


@router.get("/me", response_model=AuthenticatedUserOut, summary="Get current authenticated user")
def get_me(current_user: AuthContext = Depends(get_current_user)) -> AuthenticatedUserOut:
    return _to_user_out(current_user)


@router.patch("/me", response_model=AuthenticatedUserOut, summary="Update current user's profile")
def update_me(
    payload: ProfileUpdateRequest,
    current_user: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthenticatedUserOut:
    profile = db.get(UserProfile, current_user.user_id)
    if profile is None:
        raise AppError(code="NOT_FOUND", message="Profile record not found.", status_code=404)

    if payload.full_name is not None:
        profile.full_name = payload.full_name.strip()
    if payload.phone is not None:
        profile.phone = payload.phone.strip() or None
    if payload.preferred_language is not None:
        profile.preferred_language = payload.preferred_language

    db.add(
        AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else None,
            action="profile.updated",
            entity_type="user_profiles",
            entity_id=current_user.user_id,
            summary_json={"fields": [k for k, v in payload.model_dump(exclude_none=True).items()]},
        )
    )
    db.commit()

    refreshed = db.execute(
        select(User).where(User.id == current_user.user_id).options(joinedload(User.profile))
    ).scalar_one()
    return _to_user_out(build_auth_context(db, refreshed, current_user.auth_source))


@router.post(
    "/auth/sync-profile",
    response_model=AuthenticatedUserOut,
    summary="Sync Supabase Auth user into JanaSetu database (citizen role only on self-signup)",
)
def sync_profile(
    payload: ProfileUpdateRequest,
    claims_and_source: tuple[dict, str] = Depends(get_current_claims),
    db: Session = Depends(get_db),
) -> AuthenticatedUserOut:
    """Create or update local user record for a verified JWT.

    Security Guarantee: Self-registration ALWAYS assigns the `citizen` role only.
    Elevated government/admin roles cannot be requested through this endpoint.
    """
    claims, auth_source = claims_and_source
    try:
        user_uuid = uuid.UUID(str(claims["sub"]))
    except (ValueError, KeyError) as exc:
        raise AppError(code="INVALID_TOKEN_SUBJECT", message="Invalid JWT subject.", status_code=401) from exc

    email = str(claims.get("email") or "").strip().lower()
    if not email:
        raise AppError(code="MISSING_EMAIL_CLAIM", message="JWT must include an email claim.", status_code=400)

    user = db.execute(
        select(User).where(User.id == user_uuid).options(joinedload(User.profile))
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if user is None:
        # Guard against an email already owned by a different user ID (no silent account takeover).
        existing_email_owner = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing_email_owner is not None:
            raise AppError(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email is already linked to a different user identity.",
                status_code=409,
            )

        user = User(id=user_uuid, email=email, is_active=True, is_demo_account=False, last_login_at=now)
        db.add(user)
        db.flush()

        meta_name = (claims.get("user_metadata") or {}).get("full_name")
        display_name = (payload.full_name or meta_name or email.split("@")[0]).strip()
        db.add(
            UserProfile(
                user_id=user.id,
                full_name=display_name[:150],
                phone=payload.phone.strip() if payload.phone else None,
                preferred_language=payload.preferred_language or "en",
            )
        )

        citizen_role = db.execute(select(Role).where(Role.code == "citizen")).scalar_one_or_none()
        if citizen_role is None:
            raise AppError(code="ROLE_SEED_MISSING", message="Database roles are not seeded.", status_code=500)
        db.add(UserRole(user_id=user.id, role_id=citizen_role.id, is_active=True))
        db.add(
            AuditLog(
                actor_id=user.id,
                actor_role="citizen",
                action="user.registered_synced",
                entity_type="users",
                entity_id=user.id,
                summary_json={"auth_source": auth_source},
            )
        )
        try:
            db.commit()
        except IntegrityError as exc:
            # Handle concurrent first-login sync requests safely without creating duplicates.
            db.rollback()
            existing = db.execute(
                select(User).where(User.id == user_uuid).options(joinedload(User.profile))
            ).scalar_one_or_none()
            if existing is None:
                raise AppError(
                    code="SYNC_CONFLICT",
                    message="Profile synchronization conflicted with an existing account record.",
                    status_code=409,
                ) from exc
            if not existing.is_active:
                raise AppError(
                    code="ACCOUNT_DISABLED",
                    message="This account has been deactivated.",
                    status_code=403,
                ) from exc
            return _to_user_out(build_auth_context(db, existing, auth_source))
    else:
        if not user.is_active:
            raise AppError(
                code="ACCOUNT_DISABLED",
                message="This account has been deactivated.",
                status_code=403,
            )
        user.last_login_at = now
        if user.profile is None:
            meta_name = (claims.get("user_metadata") or {}).get("full_name")
            display_name = (payload.full_name or meta_name or email.split("@")[0]).strip()
            db.add(
                UserProfile(
                    user_id=user.id,
                    full_name=display_name[:150],
                    phone=payload.phone.strip() if payload.phone else None,
                    preferred_language=payload.preferred_language or "en",
                )
            )
        else:
            if payload.full_name:
                user.profile.full_name = payload.full_name.strip()
            if payload.preferred_language:
                user.profile.preferred_language = payload.preferred_language
        db.commit()

    refreshed = db.execute(
        select(User).where(User.id == user_uuid).options(joinedload(User.profile))
    ).scalar_one()
    return _to_user_out(build_auth_context(db, refreshed, auth_source))


@router.get("/auth/demo-accounts", response_model=list[DemoAccountOut])
def list_demo_accounts(db: Session = Depends(get_db)) -> list[DemoAccountOut]:
    """List simulated prototype accounts ONLY when dev-mode demo auth is enabled."""
    settings = get_settings()
    if not settings.effective_demo_auth_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Simulated demo accounts are disabled in this environment.",
            status_code=404,
        )

    users = db.execute(
        select(User)
        .where(User.is_demo_account.is_(True), User.is_active.is_(True))
        .options(
            joinedload(User.profile),
            joinedload(User.role_assignments).joinedload(UserRole.role),
            joinedload(User.role_assignments).joinedload(UserRole.region),
            joinedload(User.role_assignments).joinedload(UserRole.department),
        )
        .order_by(User.email.asc())
    ).unique().scalars().all()

    results: list[DemoAccountOut] = []
    for u in users:
        assignment = next((ra for ra in u.role_assignments if ra.is_active), None)
        if not assignment:
            continue
        scope_parts = []
        if assignment.department:
            scope_parts.append(assignment.department.name_en)
        if assignment.region:
            scope_parts.append(assignment.region.name_en)
        results.append(
            DemoAccountOut(
                email=u.email,
                full_name=u.profile.full_name if u.profile else u.email,
                role_code=assignment.role.code,
                role_label=assignment.role.name_en,
                scope_label=" • ".join(scope_parts) or "Global",
                description=assignment.role.description or "Simulated prototype account",
            )
        )
    return results


@router.post("/auth/demo-token", response_model=DemoTokenResponse)
def issue_demo_token(payload: DemoTokenRequest, db: Session = Depends(get_db)) -> DemoTokenResponse:
    """Issue a real signed HS256 dev JWT for a seeded simulated demo account ONLY.

    Strictly returns 404 in production or when DEMO_AUTH_ENABLED=false.
    """
    settings = get_settings()
    if not settings.effective_demo_auth_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Simulated demo authentication is disabled in this environment.",
            status_code=404,
        )

    user = db.execute(
        select(User)
        .where(User.email == payload.email.lower(), User.is_demo_account.is_(True), User.is_active.is_(True))
        .options(joinedload(User.profile))
    ).scalar_one_or_none()
    if user is None:
        raise AppError(
            code="DEMO_ACCOUNT_NOT_FOUND",
            message="Requested simulated demo account was not found.",
            status_code=404,
        )

    ctx = build_auth_context(db, user, "demo_local")
    ttl = 3600
    token = create_dev_demo_jwt(user, ctx.role_codes, ttl_seconds=ttl)
    return DemoTokenResponse(
        access_token=token,
        expires_in=ttl,
        user=_to_user_out(ctx),
        warning="SIMULATED LOCAL DEV TOKEN ONLY — Disabled automatically in production.",
    )


@router.get(
    "/auth/demo-admin-info",
    response_model=DemoAdminInfoOut,
    summary="Return local dev-only Demo Admin login credentials (404 in production)",
)
def get_demo_admin_info() -> DemoAdminInfoOut:
    """Expose Demo Admin credentials strictly in local dev/demo mode."""
    settings = get_settings()
    if not settings.effective_demo_admin_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Demo administrator access is disabled in this environment.",
            status_code=404,
        )
    return DemoAdminInfoOut(
        enabled=True,
        email=settings.demo_admin_email.strip().lower(),
        password=settings.demo_admin_password,
        role_code="platform_admin",
        account_type="Demo Administrator",
        warning="DEMO ADMIN ACCESS — Local development/demo mode only. Disabled automatically in production.",
    )


@router.post(
    "/auth/demo-admin-login",
    response_model=DemoTokenResponse,
    summary="Authenticate the configured dev-only Demo Administrator account (404 in production)",
)
def demo_admin_login(
    payload: DemoAdminLoginRequest,
    db: Session = Depends(get_db),
) -> DemoTokenResponse:
    """Verify configured dev-only Demo Admin email + password and authoritative DB role.

    Security Guarantees:
    - Strictly returns 404 in production or when DEMO_AUTH_ENABLED / DEMO_ADMIN_PASSWORD is unset.
    - Verifies email and password using constant-time `hmac.compare_digest`.
    - Resolves ONLY an existing active `is_demo_account=True` user (never touches real accounts).
    - Never auto-grants or mutates roles; verifies `platform_admin` exists in DB `user_roles`.
    - Issues a signed local-dev HS256 JWT (`iss="janasetu-local-demo"`), blocked in production.
    """
    settings = get_settings()
    if not settings.effective_demo_admin_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Demo administrator authentication is disabled in this environment.",
            status_code=404,
        )

    supplied_email = payload.email.strip().lower().encode("utf-8")
    expected_email = settings.demo_admin_email.strip().lower().encode("utf-8")
    supplied_pw = payload.password.encode("utf-8")
    expected_pw = settings.demo_admin_password.encode("utf-8")

    email_ok = hmac.compare_digest(supplied_email, expected_email)
    password_ok = hmac.compare_digest(supplied_pw, expected_pw)
    if not (email_ok and password_ok):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid administrator email or password.",
            status_code=401,
        )

    # Prefer an explicit demo account with the configured email, otherwise map to the
    # existing seeded demo platform administrator (STRICTLY is_demo_account=True only).
    demo_email_str = settings.demo_admin_email.strip().lower()
    target_email_str = settings.demo_admin_target_email.strip().lower()

    user = db.execute(
        select(User)
        .where(
            User.email == demo_email_str,
            User.is_demo_account.is_(True),
            User.is_active.is_(True),
        )
        .options(joinedload(User.profile))
    ).scalar_one_or_none()

    if user is None and target_email_str and target_email_str != demo_email_str:
        user = db.execute(
            select(User)
            .where(
                User.email == target_email_str,
                User.is_demo_account.is_(True),
                User.is_active.is_(True),
            )
            .options(joinedload(User.profile))
        ).scalar_one_or_none()

    if user is None:
        raise AppError(
            code="DEMO_ACCOUNT_NOT_FOUND",
            message="No active demo administrator account is provisioned in the database.",
            status_code=404,
        )

    ctx = build_auth_context(db, user, "demo_local")
    if "platform_admin" not in ctx.role_codes:
        raise AppError(
            code="INSUFFICIENT_PERMISSIONS",
            message="This account does not have the required platform_admin role.",
            status_code=403,
        )

    ttl = 3600
    token = create_dev_demo_jwt(user, ctx.role_codes, ttl_seconds=ttl)
    return DemoTokenResponse(
        access_token=token,
        expires_in=ttl,
        user=_to_user_out(ctx),
        warning="SIMULATED LOCAL DEV ADMIN TOKEN ONLY — Disabled automatically in production.",
    )


@router.get(
    "/auth/demo-citizen-info",
    response_model=DemoCitizenInfoOut,
    summary="Return local dev-only Citizen Demo login credentials (404 in production)",
)
def get_demo_citizen_info() -> DemoCitizenInfoOut:
    """Expose Citizen Demo credentials strictly in local dev/demo mode."""
    settings = get_settings()
    if not settings.effective_demo_citizen_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Citizen demo access is disabled in this environment.",
            status_code=404,
        )
    return DemoCitizenInfoOut(
        enabled=True,
        email=settings.demo_citizen_email.strip().lower(),
        password=settings.demo_citizen_password,
        role_code="citizen",
        account_type="Citizen Demo",
        warning="CITIZEN DEMO ACCESS — Local development/demo mode only. Disabled automatically in production.",
    )


@router.post(
    "/auth/demo-citizen-login",
    response_model=DemoTokenResponse,
    summary="Authenticate the configured dev-only Citizen Demo account (404 in production)",
)
def demo_citizen_login(
    payload: DemoCitizenLoginRequest,
    db: Session = Depends(get_db),
) -> DemoTokenResponse:
    """Verify configured dev-only Citizen Demo email + password and authoritative DB role.

    Security Guarantees:
    - Strictly returns 404 in production or when DEMO_AUTH_ENABLED / DEMO_CITIZEN_PASSWORD is unset.
    - Verifies email and password using constant-time `hmac.compare_digest`.
    - Resolves ONLY an existing active `is_demo_account=True` user (never touches real accounts).
    - Never auto-grants or mutates roles; verifies `citizen` exists in DB `user_roles`.
    - Issues a signed local-dev HS256 JWT (`iss="janasetu-local-demo"`), blocked in production.
    """
    settings = get_settings()
    if not settings.effective_demo_citizen_enabled:
        raise AppError(
            code="DEMO_AUTH_DISABLED",
            message="Citizen demo authentication is disabled in this environment.",
            status_code=404,
        )

    supplied_email = payload.email.strip().lower().encode("utf-8")
    expected_email = settings.demo_citizen_email.strip().lower().encode("utf-8")
    supplied_pw = payload.password.encode("utf-8")
    expected_pw = settings.demo_citizen_password.encode("utf-8")

    email_ok = hmac.compare_digest(supplied_email, expected_email)
    password_ok = hmac.compare_digest(supplied_pw, expected_pw)
    if not (email_ok and password_ok):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid citizen demo email or password.",
            status_code=401,
        )

    demo_email_str = settings.demo_citizen_email.strip().lower()
    target_email_str = settings.demo_citizen_target_email.strip().lower()

    user = db.execute(
        select(User)
        .where(
            User.email == demo_email_str,
            User.is_demo_account.is_(True),
            User.is_active.is_(True),
        )
        .options(joinedload(User.profile))
    ).scalar_one_or_none()

    if user is None and target_email_str and target_email_str != demo_email_str:
        user = db.execute(
            select(User)
            .where(
                User.email == target_email_str,
                User.is_demo_account.is_(True),
                User.is_active.is_(True),
            )
            .options(joinedload(User.profile))
        ).scalar_one_or_none()

    if user is None:
        raise AppError(
            code="DEMO_ACCOUNT_NOT_FOUND",
            message="No active citizen demo account is provisioned in the database.",
            status_code=404,
        )

    ctx = build_auth_context(db, user, "demo_local")
    if "citizen" not in ctx.role_codes:
        raise AppError(
            code="INSUFFICIENT_PERMISSIONS",
            message="This account does not have the required citizen role.",
            status_code=403,
        )

    ttl = 3600
    token = create_dev_demo_jwt(user, ctx.role_codes, ttl_seconds=ttl)
    return DemoTokenResponse(
        access_token=token,
        expires_in=ttl,
        user=_to_user_out(ctx),
        warning="SIMULATED LOCAL DEV CITIZEN TOKEN ONLY — Disabled automatically in production.",
    )
