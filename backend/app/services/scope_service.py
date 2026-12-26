"""Fail-closed department and regional jurisdiction scope engine (Day 8 Task 2).

Security Guarantees:
- All authorization scoping happens strictly inside backend SQL queries and services.
- Empty or invalid department/region scope ALWAYS fails closed (zero rows), never
  interpreted as unrestricted access.
- Region hierarchy traversal (`parent_region_id`) is cycle-safe using a BFS visited set.
- `district_admin` and `state_admin` see issues within their descendant region subtree,
  including unassigned / manual-triage issues (`current_department_id IS NULL`).
- `platform_admin` (when not also holding an operational gov role) is restricted to
  technical governance and redacted aggregates — never granted automatic access to
  citizen exact addresses, contact info, or private evidence photos.
"""

from __future__ import annotations

import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Iterable, Optional

from sqlalchemy import and_, false, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import AdministrativeRegion, CivicIssue

DEPT_SCOPED_ROLES = frozenset({"dept_operator", "dept_supervisor"})
REGIONAL_ADMIN_ROLES = frozenset({"district_admin", "state_admin"})
NATIONAL_ADMIN_ROLES = frozenset({"central_admin"})
OPERATIONAL_GOV_ROLES = DEPT_SCOPED_ROLES | REGIONAL_ADMIN_ROLES | NATIONAL_ADMIN_ROLES
PLATFORM_ADMIN_ROLE = "platform_admin"


def is_platform_admin_only(user: AuthContext) -> bool:
    """True when caller holds `platform_admin` without any operational gov role."""
    roles = set(user.role_codes)
    return PLATFORM_ADMIN_ROLE in roles and not bool(roles & OPERATIONAL_GOV_ROLES)


def can_view_private_evidence(user: AuthContext) -> bool:
    """`platform_admin`-only accounts are blocked from individual private evidence photos."""
    if is_platform_admin_only(user):
        return False
    return bool(set(user.role_codes) & OPERATIONAL_GOV_ROLES)


def can_view_internal_notes(user: AuthContext) -> bool:
    """Allow internal notes only for operational gov roles explicitly holding `notes:view_internal`."""
    if is_platform_admin_only(user):
        return False
    return "notes:view_internal" in user.permissions and bool(
        set(user.role_codes) & OPERATIONAL_GOV_ROLES
    )


def expand_region_descendants(
    db: Session,
    root_region_ids: Iterable[uuid.UUID],
) -> frozenset[uuid.UUID]:
    """Return `root_region_ids` plus all descendant regions (cycle-safe BFS, single query)."""
    roots = [rid for rid in root_region_ids if rid is not None]
    if not roots:
        return frozenset()

    rows = db.execute(
        select(AdministrativeRegion.id, AdministrativeRegion.parent_region_id)
    ).all()

    known_ids: set[uuid.UUID] = set()
    children_by_parent: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for region_id, parent_id in rows:
        known_ids.add(region_id)
        if parent_id is not None:
            children_by_parent[parent_id].append(region_id)

    visited: set[uuid.UUID] = set()
    queue: deque[uuid.UUID] = deque()

    for root in roots:
        if root in known_ids and root not in visited:
            visited.add(root)
            queue.append(root)

    while queue:
        current = queue.popleft()
        for child_id in children_by_parent.get(current, ()):
            if child_id not in visited:
                visited.add(child_id)
                queue.append(child_id)

    return frozenset(visited)


@dataclass(frozen=True)
class IssueScopeFilter:
    """Resolved database-level visibility scope for a staff/admin caller."""

    clauses: tuple[ColumnElement[bool], ...]
    is_national_unrestricted: bool
    is_platform_admin_only: bool
    allowed_department_ids: Optional[frozenset[uuid.UUID]]
    allowed_region_ids: Optional[frozenset[uuid.UUID]]
    has_unrestricted_departments: bool
    has_unrestricted_regions: bool

    @property
    def is_empty(self) -> bool:
        return not self.is_national_unrestricted and not self.is_platform_admin_only and len(self.clauses) == 0


def resolve_gov_issue_scope(db: Session, user: AuthContext) -> IssueScopeFilter:
    """Compute strict fail-closed SQL scope filter from authoritative DB role assignments."""
    if is_platform_admin_only(user):
        return IssueScopeFilter(
            clauses=(),
            is_national_unrestricted=False,
            is_platform_admin_only=True,
            allowed_department_ids=None,
            allowed_region_ids=None,
            has_unrestricted_departments=True,
            has_unrestricted_regions=True,
        )

    clauses: list[ColumnElement[bool]] = []
    allowed_depts: set[uuid.UUID] = set()
    allowed_regions: set[uuid.UUID] = set()
    unrestricted_depts = False
    unrestricted_regions = False
    is_national = False

    # Pre-collect all region IDs that need expansion to keep queries minimal
    for assignment in user.roles:
        role_code = assignment.get("role_code")
        dept_id: Optional[uuid.UUID] = assignment.get("department_id")
        reg_id: Optional[uuid.UUID] = assignment.get("region_id")

        if role_code in NATIONAL_ADMIN_ROLES:
            if reg_id is None:
                is_national = True
                unrestricted_depts = True
                unrestricted_regions = True
            else:
                subtree = expand_region_descendants(db, [reg_id])
                if subtree:
                    clauses.append(CivicIssue.region_id.in_(subtree))
                    allowed_regions.update(subtree)
                    unrestricted_depts = True
            continue

        if role_code in REGIONAL_ADMIN_ROLES:
            # Fail closed if a district_admin/state_admin lacks a region assignment
            if reg_id is None:
                continue
            subtree = expand_region_descendants(db, [reg_id])
            if subtree:
                # Includes manual-triage issues (current_department_id IS NULL) in this subtree
                clauses.append(CivicIssue.region_id.in_(subtree))
                allowed_regions.update(subtree)
                unrestricted_depts = True
            continue

        if role_code in DEPT_SCOPED_ROLES:
            # Fail closed if a dept_operator/dept_supervisor lacks a department assignment
            if dept_id is None:
                continue
            allowed_depts.add(dept_id)
            if reg_id is not None:
                subtree = expand_region_descendants(db, [reg_id])
                if not subtree:
                    # Invalid region assignment -> fail closed for this role assignment
                    continue
                allowed_regions.update(subtree)
                clauses.append(
                    and_(
                        CivicIssue.current_department_id == dept_id,
                        CivicIssue.region_id.in_(subtree),
                    )
                )
            else:
                unrestricted_regions = True
                clauses.append(CivicIssue.current_department_id == dept_id)

    return IssueScopeFilter(
        clauses=tuple(clauses),
        is_national_unrestricted=is_national,
        is_platform_admin_only=False,
        allowed_department_ids=None if unrestricted_depts else frozenset(allowed_depts),
        allowed_region_ids=None if unrestricted_regions else frozenset(allowed_regions),
        has_unrestricted_departments=unrestricted_depts,
        has_unrestricted_regions=unrestricted_regions,
    )


def apply_issue_scope(stmt, scope: IssueScopeFilter):
    """Apply resolved `IssueScopeFilter` directly to a SQLAlchemy statement targeting `CivicIssue`."""
    if scope.is_national_unrestricted or scope.is_platform_admin_only:
        return stmt
    if not scope.clauses:
        return stmt.where(false())
    return stmt.where(or_(*scope.clauses))


def validate_requested_filters(
    db: Session,
    scope: IssueScopeFilter,
    *,
    department_id: Optional[uuid.UUID] = None,
    region_id: Optional[uuid.UUID] = None,
) -> Optional[frozenset[uuid.UUID]]:
    """Reject explicit `?department_id=` / `?region_id=` filters outside the caller's scope.

    Returns expanded descendant region IDs when `region_id` is authorized, else `None`.
    """
    if department_id is not None and not scope.is_national_unrestricted and not scope.is_platform_admin_only:
        if scope.has_unrestricted_departments:
            pass
        elif scope.allowed_department_ids is None or department_id not in scope.allowed_department_ids:
            raise AppError(
                code="FORBIDDEN_DEPARTMENT_SCOPE",
                message="You are not authorized to filter by the requested department.",
                status_code=403,
            )

    if region_id is not None:
        if not scope.is_national_unrestricted and not scope.is_platform_admin_only:
            if not scope.has_unrestricted_regions:
                if scope.allowed_region_ids is None or region_id not in scope.allowed_region_ids:
                    raise AppError(
                        code="FORBIDDEN_REGION_SCOPE",
                        message="You are not authorized to filter by the requested region.",
                        status_code=403,
                    )
        requested_subtree = expand_region_descendants(db, [region_id])
        if not requested_subtree:
            return frozenset()
        return requested_subtree

    return None


def get_scoped_issue_or_404(
    db: Session,
    issue_id: uuid.UUID,
    scope: IssueScopeFilter,
) -> CivicIssue:
    """Fetch a single `CivicIssue` strictly within `scope`, returning 404 otherwise."""
    stmt = apply_issue_scope(select(CivicIssue).where(CivicIssue.id == issue_id), scope)
    issue = db.execute(stmt).scalar_one_or_none()
    if issue is None:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )
    return issue
