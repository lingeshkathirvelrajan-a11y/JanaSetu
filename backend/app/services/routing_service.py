"""Jurisdiction-based department routing service (Day 6 Task 3).

Strict Safety Policy — Option A:
1. `exact_asset`: Match an active rule on the current or ancestor region whose
   `asset_class` exactly matches the citizen's specified asset hint.
2. `wildcard_region`: Match an active rule whose `asset_class IS NULL`.
3. `manual_triage`: If no safe match exists across up to 8 cycle-safe ancestors,
   return manual district triage. NEVER pick an unrelated asset-specific rule
   (such as `national_highway` priority 300) as a catch-all fallback.

Internal administrative notes on `DepartmentJurisdiction.notes` are never
exposed in user-facing explanations or preview responses.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal, Optional

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.entities import AdministrativeRegion, Department, DepartmentJurisdiction
from app.repositories import issue_repository
from app.schemas.issue import RoutingPreviewRequest, RoutingPreviewResponse

MAX_REGION_TRAVERSAL_DEPTH = 8
RoutingMatchType = Literal["exact_asset", "wildcard_region", "manual_triage"]


@dataclass(frozen=True)
class RoutingDecision:
    """Structured result of resolving the responsible department for an issue."""

    rule: Optional[DepartmentJurisdiction]
    department: Optional[Department]
    matched_region: Optional[AdministrativeRegion]
    match_type: RoutingMatchType
    explanation: str

    @property
    def matched(self) -> bool:
        return self.department is not None and self.match_type != "manual_triage"


def resolve_department(
    db: Session,
    category_id: uuid.UUID,
    start_region: AdministrativeRegion,
    asset_class_hint: Optional[str],
) -> RoutingDecision:
    """Walk region ancestors upward (cycle-safe, max depth 8) using Option A precedence."""
    clean_hint = asset_class_hint.strip() if isinstance(asset_class_hint, str) else None
    has_specific_hint = bool(clean_hint) and clean_hint != "unknown"

    visited: set[uuid.UUID] = set()
    current: Optional[AdministrativeRegion] = start_region

    for _ in range(MAX_REGION_TRAVERSAL_DEPTH):
        if current is None or current.id in visited:
            break
        visited.add(current.id)

        match = issue_repository.find_routing_rule_for_region(
            db, category_id, current.id, clean_hint
        )
        if match is not None:
            rule, dept, match_type = match
            if match_type == "exact_asset":
                explanation = (
                    f"Auto-routed to {dept.name_en} via jurisdiction rule "
                    f"matching region '{current.name_en}' (asset hint: '{clean_hint}') "
                    f"(priority {rule.match_priority})."
                )
            else:
                explanation = (
                    f"Auto-routed to {dept.name_en} via default jurisdiction rule "
                    f"matching region '{current.name_en}' (priority {rule.match_priority})."
                )
            return RoutingDecision(
                rule=rule,
                department=dept,
                matched_region=current,
                match_type=match_type,
                explanation=explanation,
            )

        if current.parent_region_id is None:
            break
        current = issue_repository.get_region_by_id(db, current.parent_region_id)

    if not has_specific_hint:
        explanation = (
            "Asset class not specified and no default routing rule configured; "
            "queued for manual district triage."
        )
    else:
        explanation = (
            f"No matching jurisdiction rule found for asset hint '{clean_hint}'; "
            "queued for manual district triage."
        )

    return RoutingDecision(
        rule=None,
        department=None,
        matched_region=None,
        match_type="manual_triage",
        explanation=explanation,
    )


def preview_routing(
    db: Session,
    payload: RoutingPreviewRequest,
) -> RoutingPreviewResponse:
    """Execute a read-only routing preview using the exact same resolver as issue creation."""
    category = issue_repository.get_active_category(db, payload.category_id)
    if category is None:
        raise AppError(
            code="INVALID_CATEGORY",
            message="Selected issue category does not exist or is inactive.",
            status_code=400,
        )

    region = issue_repository.get_region_by_id(db, payload.region_id)
    if region is None:
        raise AppError(
            code="INVALID_REGION",
            message="Selected administrative region does not exist.",
            status_code=400,
        )

    decision = resolve_department(db, category.id, region, payload.asset_class_hint)
    return RoutingPreviewResponse(
        matched=decision.matched,
        match_type=decision.match_type,
        department_id=decision.department.id if decision.department else None,
        department_name=decision.department.name_en if decision.department else None,
        matched_region_id=decision.matched_region.id if decision.matched_region else None,
        matched_region_name=decision.matched_region.name_en if decision.matched_region else None,
        routing_rule_id=decision.rule.id if decision.rule else None,
        routing_explanation=decision.explanation,
        read_only=True,
    )
