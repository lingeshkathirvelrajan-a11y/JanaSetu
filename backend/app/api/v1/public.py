"""Unauthenticated, zero-PII Public Transparency endpoints (Day 11 Task 1).

Note: `GET /api/v1/public/projects` already exists in `app.api.v1.taxonomy` and is reused directly.
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.gov import IssueStatus
from app.schemas.public import (
    PublicDepartmentActivityListOut,
    PublicIssueDetailOut,
    PublicIssueListOut,
    PublicMapListOut,
    PublicStatsOut,
)
from app.services import public_service

router = APIRouter(prefix="/public", tags=["Public Transparency"])


@router.get(
    "/stats",
    response_model=PublicStatsOut,
    summary="Aggregate public civic issue statistics (no authentication, zero PII)",
)
def get_public_stats(db: Session = Depends(get_db)) -> PublicStatsOut:
    return public_service.get_public_stats(db)


@router.get(
    "/map",
    response_model=PublicMapListOut,
    summary="Privacy-safe rounded public map points (~110 m grid, zero PII)",
)
def get_public_map(
    category_code: Optional[str] = Query(default=None, max_length=40),
    status: Optional[IssueStatus] = Query(default=None),
    region_code: Optional[str] = Query(default=None, max_length=40),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PublicMapListOut:
    return public_service.list_public_map_points(
        db,
        category_code=category_code,
        status_filter=status,
        region_code=region_code,
        limit=limit,
    )


@router.get(
    "/issues",
    response_model=PublicIssueListOut,
    summary="List paginated public issue summaries with anonymised verification & community stats",
)
def list_public_issues(
    category_code: Optional[str] = Query(default=None, max_length=40),
    status: Optional[IssueStatus] = Query(default=None),
    region_code: Optional[str] = Query(default=None, max_length=40),
    department_code: Optional[str] = Query(default=None, max_length=50),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PublicIssueListOut:
    return public_service.list_public_issues(
        db,
        category_code=category_code,
        status_filter=status,
        region_code=region_code,
        department_code=department_code,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/issues/{issue_id}",
    response_model=PublicIssueDetailOut,
    summary="Get a single public issue summary with anonymised status dates and feedback totals",
)
def get_public_issue(
    issue_id: UUID,
    db: Session = Depends(get_db),
) -> PublicIssueDetailOut:
    return public_service.get_public_issue_detail(db, issue_id)


@router.get(
    "/departments/summary",
    response_model=PublicDepartmentActivityListOut,
    summary="Department-wise public issue volume and average resolution duration",
)
def get_public_department_summary(
    db: Session = Depends(get_db),
) -> PublicDepartmentActivityListOut:
    return public_service.get_public_department_activity(db)
