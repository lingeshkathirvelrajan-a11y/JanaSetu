"""Master router combining all `/api/v1` sub-routers."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    assistant,
    auth,
    complaint_analyzer,
    feedback_disputes,
    gov_issues,
    gov_ops,
    gov_verification,
    health,
    intelligence,
    issues,
    notifications,
    portals,
    prediction,
    public,
    routing,
    taxonomy,
    visual_analyzer,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(taxonomy.router)
api_v1_router.include_router(public.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(portals.router)
api_v1_router.include_router(issues.router)
api_v1_router.include_router(feedback_disputes.citizen_router)
api_v1_router.include_router(routing.router)
api_v1_router.include_router(gov_issues.router)
api_v1_router.include_router(gov_ops.router)
api_v1_router.include_router(intelligence.router)
api_v1_router.include_router(gov_verification.router)
api_v1_router.include_router(feedback_disputes.gov_router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(assistant.router)
api_v1_router.include_router(complaint_analyzer.router)
api_v1_router.include_router(visual_analyzer.router)
api_v1_router.include_router(prediction.router)
