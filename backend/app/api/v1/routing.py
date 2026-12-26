"""Read-only department routing preview endpoint (Day 6 Task 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.issue import RoutingPreviewRequest, RoutingPreviewResponse
from app.services import routing_service

router = APIRouter(prefix="/routing", tags=["Routing Preview"])


@router.post(
    "/preview",
    response_model=RoutingPreviewResponse,
    summary="Read-only preview of jurisdiction-based department routing",
)
def preview_department_routing(
    payload: RoutingPreviewRequest,
    current_user: AuthContext = Depends(require_permission("issue:create")),
    db: Session = Depends(get_db),
) -> RoutingPreviewResponse:
    return routing_service.preview_routing(db, payload)
