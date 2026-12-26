"""RBAC-protected portal overview endpoints (Day 4 verification gate)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import check_postgis_status, detect_database_backend, get_db
from app.core.security import AuthContext, require_roles
from app.models.entities import (
    AdministrativeRegion,
    CivicIssue,
    Department,
    DepartmentJurisdiction,
    Notification,
    Role,
)
from app.services import scope_service

router = APIRouter(tags=["Protected Portals (RBAC)"])


@router.get("/citizen/overview", summary="Citizen portal overview (citizen/platform_admin)")
def citizen_overview(
    current_user: AuthContext = Depends(require_roles(["citizen", "platform_admin"])),
    db: Session = Depends(get_db),
) -> dict:
    my_issues = db.query(CivicIssue).filter(CivicIssue.reporter_id == current_user.user_id).count()
    unread = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.user_id, Notification.is_read.is_(False))
        .count()
    )
    return {
        "portal": "citizen",
        "message": "Authenticated citizen overview verified by backend RBAC.",
        "my_issues_count": my_issues,
        "unread_notifications": unread,
        "next_milestone": "Day 8: Government Operations Portal",
        "permissions": current_user.permissions,
    }


@router.get("/gov/overview", summary="Government operations overview (simulated gov roles)")
def gov_overview(
    current_user: AuthContext = Depends(
        require_roles(
            [
                "dept_operator",
                "dept_supervisor",
                "district_admin",
                "state_admin",
                "central_admin",
                "platform_admin",
            ]
        )
    ),
    db: Session = Depends(get_db),
) -> dict:
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    query = scope_service.apply_issue_scope(db.query(CivicIssue), scope)

    open_count = query.filter(
        CivicIssue.status.in_(["submitted", "under_review", "assigned", "in_progress", "reopened", "disputed"])
    ).count()
    pending_ver = query.filter(CivicIssue.status == "pending_verification").count()

    if scope.is_platform_admin_only:
        dept_labels = ["Technical Governance (Aggregate Only)"]
    else:
        dept_labels = [
            label
            for r in current_user.roles
            for label in ([r.get("department_name") or r.get("region_name")] if (r.get("department_name") or r.get("region_name")) else [])
        ]
    return {
        "portal": "gov_ops",
        "message": "Authenticated government operations overview verified by backend RBAC.",
        "department_scopes": dept_labels,
        "open_queue_count": open_count,
        "pending_verification_count": pending_ver,
        "is_platform_admin_redacted": scope.is_platform_admin_only,
        "next_milestone": "Day 8: Government queue, assignments & state machine",
        "permissions": current_user.permissions,
    }


@router.get("/admin/overview", summary="Admin console overview (district/state/central/platform admin)")
def admin_overview(
    _current_user: AuthContext = Depends(
        require_roles(["district_admin", "state_admin", "central_admin", "platform_admin"])
    ),
    db: Session = Depends(get_db),
) -> dict:
    roles = db.query(Role).order_by(Role.code.asc()).all()
    return {
        "portal": "admin",
        "message": "Authenticated administrative overview verified by backend RBAC.",
        "role_count": len(roles),
        "department_count": db.query(Department).count(),
        "region_count": db.query(AdministrativeRegion).count(),
        "routing_rule_count": db.query(DepartmentJurisdiction).count(),
        "database_backend": detect_database_backend(db.get_bind()),
        "postgis_status": check_postgis_status(db),
        "roles": [
            {"code": r.code, "name_en": r.name_en, "is_government_role": r.is_government_role}
            for r in roles
        ],
    }
