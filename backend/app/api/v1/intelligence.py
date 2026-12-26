"""Read-only Civic Intelligence API endpoints (Day 12 Task 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.intelligence import (
    AssetIntelligenceListOut,
    HotspotSummaryOut,
    IntelligenceSummaryOut,
    RecurringIntelligenceOut,
)
from app.services import intelligence_service

router = APIRouter(prefix="/gov/intelligence", tags=["Civic Intelligence"])


@router.get(
    "/summary",
    response_model=IntelligenceSummaryOut,
    summary="Scoped performance metrics, rates, trends, and breakdowns (no AI forecasting)",
)
def get_intelligence_summary(
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> IntelligenceSummaryOut:
    return intelligence_service.get_intelligence_summary(db, current_user)


@router.get(
    "/recurring",
    response_model=RecurringIntelligenceOut,
    summary="Deterministic 60-day recurring issue detection and rule-based recommendations",
)
def get_recurring_intelligence(
    window_days: int = Query(default=60, ge=1, le=365),
    min_issues: int = Query(default=2, ge=2, le=50),
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> RecurringIntelligenceOut:
    return intelligence_service.get_recurring_issues_and_recommendations(
        db,
        current_user,
        window_days=window_days,
        min_issues=min_issues,
    )


@router.get(
    "/hotspots",
    response_model=HotspotSummaryOut,
    summary="Observed regional/category/status hotspot counts (not predictive risk scores)",
)
def get_civic_hotspots(
    period_days: int = Query(default=60, ge=1, le=365),
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> HotspotSummaryOut:
    return intelligence_service.get_civic_hotspots(
        db,
        current_user,
        period_days=period_days,
    )


@router.get(
    "/assets",
    response_model=AssetIntelligenceListOut,
    summary="Scoped infrastructure asset registry with safe public and recurring issue counts",
)
def list_intelligence_assets(
    current_user: AuthContext = Depends(require_permission("analytics:view_scoped")),
    db: Session = Depends(get_db),
) -> AssetIntelligenceListOut:
    return intelligence_service.list_asset_intelligence(db, current_user)
