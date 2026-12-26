"""Scoped government lookup and analytics endpoints (Day 8 Task 3)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.gov import (
    GovAnalyticsSummaryOut,
    GovDepartmentOptionOut,
    GovOperatorOptionOut,
)
from app.services import gov_workflow_service

router = APIRouter(prefix="/gov", tags=["Government Operations (Lookups & Analytics)"])


@router.get(
    "/departments",
    response_model=list[GovDepartmentOptionOut],
    summary="List active departments authorized for assignment by caller",
)
def list_gov_departments(
    current_user: AuthContext = Depends(require_permission("issue:assign")),
    db: Session = Depends(get_db),
) -> list[GovDepartmentOptionOut]:
    return gov_workflow_service.list_scoped_departments(db, current_user)


@router.get(
    "/staff/operators",
    response_model=list[GovOperatorOptionOut],
    summary="List active assignable operators within caller's authorized scope",
)
def list_gov_operators(
    department_id: Optional[UUID] = Query(default=None),
    current_user: AuthContext = Depends(require_permission("issue:assign")),
    db: Session = Depends(get_db),
) -> list[GovOperatorOptionOut]:
    return gov_workflow_service.list_scoped_operators(db, current_user, department_id=department_id)


@router.get(
    "/analytics/summary",
    response_model=GovAnalyticsSummaryOut,
    summary="Get strictly scoped government analytics summary",
)
def get_gov_analytics_summary(
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> GovAnalyticsSummaryOut:
    return gov_workflow_service.get_gov_analytics_summary(db, current_user)
