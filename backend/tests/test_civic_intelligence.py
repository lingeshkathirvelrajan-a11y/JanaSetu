"""Day 12 Task 3 tests: Civic Intelligence APIs (summary, recurring, hotspots, assets, recommendations)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import get_session_factory
from app.models.entities import (
    CivicIssue,
    Dispute,
    InfrastructureAsset,
    IssueLocation,
    IssueStatusHistory,
    Role,
    User,
    UserProfile,
    UserRole,
)

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"
REGION_STATE_TN = "30000000-0000-0000-0000-000000000002"
REGION_W01 = "30000000-0000-0000-0000-000000000007"
REGION_W02 = "30000000-0000-0000-0000-000000000008"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"

DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"

CITIZEN_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"
SUPERVISOR_EMAIL = "supervisor.demo@janasetu.local"
DISTRICT_EMAIL = "district.demo@janasetu.local"
PLATFORM_EMAIL = "platform.demo@janasetu.local"
UNSCOPED_SUP_EMAIL = "unscoped.sup.d12t3@janasetu.local"

SECRET_TITLE = "INTEL-PRIVATE-TITLE-SENTINEL"
SECRET_DESC = "INTEL-PRIVATE-DESC-SENTINEL"
SECRET_ADDR = "99 Private Residence Street"
EXACT_LAT = 11.016842
EXACT_LNG = 76.967418


def _demo_headers(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_unscoped_supervisor(session) -> None:
    if session.query(User).filter_by(email=UNSCOPED_SUP_EMAIL).one_or_none() is not None:
        return
    sup_role = session.query(Role).filter_by(code="dept_supervisor").one()
    u = User(
        id=uuid.UUID("e0000000-0000-0000-0000-000000000099"),
        email=UNSCOPED_SUP_EMAIL,
        is_active=True,
        is_demo_account=True,
    )
    session.add(u)
    session.flush()
    session.add(UserProfile(user_id=u.id, full_name="Unscoped Supervisor"))
    # Missing department_id -> must FAIL CLOSED (zero rows)
    session.add(UserRole(user_id=u.id, role_id=sup_role.id, department_id=None, region_id=None, is_active=True))
    session.commit()


def _make_issue(
    session,
    *,
    ref_code: str,
    cat_id: str,
    region_id: str,
    dept_id: str | None,
    status: str,
    submitted_at: datetime,
    asset_id: uuid.UUID | None = None,
    is_public: bool = True,
    public_lat: float = 11.017,
    public_lng: float = 76.967,
    resolved_at: datetime | None = None,
) -> CivicIssue:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(cat_id),
        region_id=uuid.UUID(region_id),
        current_department_id=uuid.UUID(dept_id) if dept_id else None,
        asset_id=asset_id,
        title=SECRET_TITLE,
        description=SECRET_DESC,
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=is_public,
        is_demo_data=True,
        submitted_at=submitted_at,
        resolved_at=resolved_at,
    )
    session.add(iss)
    session.flush()
    session.add(
        IssueLocation(
            issue_id=iss.id,
            latitude=EXACT_LAT,
            longitude=EXACT_LNG,
            public_lat=public_lat,
            public_lng=public_lng,
            address_text=SECRET_ADDR,
            location_source="map_pin",
        )
    )
    return iss


def _assert_no_pii_or_exact_coords(raw_text: str) -> None:
    for s in (
        SECRET_TITLE,
        SECRET_DESC,
        SECRET_ADDR,
        DEMO_CITIZEN_ID,
        CITIZEN_EMAIL,
        str(EXACT_LAT),
        str(EXACT_LNG),
    ):
        assert s not in raw_text, f"Leaked forbidden value: {s}"


def test_intelligence_empty_auth_and_fail_closed_scope(client) -> None:
    session = get_session_factory()()
    try:
        _create_unscoped_supervisor(session)
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)
    unscoped_sup = _demo_headers(client, UNSCOPED_SUP_EMAIL)

    for path in (
        "/api/v1/gov/intelligence/summary",
        "/api/v1/gov/intelligence/recurring",
        "/api/v1/gov/intelligence/hotspots",
        "/api/v1/gov/intelligence/assets",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=citizen).status_code == 403
        assert client.get(path, headers=operator).status_code == 403

    # Empty dataset handled honestly with null rates/durations
    empty_sum = client.get("/api/v1/gov/intelligence/summary", headers=platform)
    assert empty_sum.status_code == 200
    body = empty_sum.json()
    assert body["total_issues"] == 0
    assert body["avg_resolution_hours"] is None

    # Query-parameter boundary validation on recurring & hotspots
    assert client.get("/api/v1/gov/intelligence/recurring?window_days=0", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/recurring?window_days=366", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/recurring?window_days=abc", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/recurring?min_issues=1", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/recurring?min_issues=51", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/hotspots?period_days=0", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/hotspots?period_days=366", headers=platform).status_code == 422
    assert client.get("/api/v1/gov/intelligence/hotspots?period_days=xyz", headers=platform).status_code == 422

    # Valid extreme boundaries succeed cleanly with zero errors
    assert client.get("/api/v1/gov/intelligence/recurring?window_days=1&min_issues=2", headers=platform).status_code == 200
    assert client.get("/api/v1/gov/intelligence/recurring?window_days=365&min_issues=50", headers=platform).status_code == 200
    assert client.get("/api/v1/gov/intelligence/hotspots?period_days=1", headers=platform).status_code == 200
    assert client.get("/api/v1/gov/intelligence/hotspots?period_days=365", headers=platform).status_code == 200
    assert body["avg_backlog_age_hours"] is None
    assert body["dispute_rate"] is None
    assert body["reopen_rate"] is None
    assert len(body["trend_buckets"]) == 4

    empty_hot = client.get("/api/v1/gov/intelligence/hotspots", headers=platform)
    assert empty_hot.status_code == 200
    assert empty_hot.json()["items"] == []
    assert empty_hot.json()["is_predictive_risk_score"] is False

    # Missing department scope fails closed (zero rows across every endpoint)
    assert client.get("/api/v1/gov/intelligence/summary", headers=unscoped_sup).json()["total_issues"] == 0
    assert client.get("/api/v1/gov/intelligence/recurring", headers=unscoped_sup).json()["total_clusters"] == 0
    assert client.get("/api/v1/gov/intelligence/hotspots", headers=unscoped_sup).json()["total_groups"] == 0
    assert client.get("/api/v1/gov/intelligence/assets", headers=unscoped_sup).json()["total"] == 0


def test_intelligence_summary_recurring_hotspots_assets_and_recommendations(client) -> None:
    session = get_session_factory()()
    try:
        road_asset = (
            session.query(InfrastructureAsset)
            .filter_by(owner_department_id=uuid.UUID(DEPT_ROADS))
            .first()
        )
        assert road_asset is not None
        asset_id = road_asset.id

        now = datetime.now(timezone.utc)

        # 1) Asset-linked resolved Roads issue (24h resolution) + TWO disputes (must count ONCE) + reopen history
        i1 = _make_issue(
            session,
            ref_code="JS-CBE-2026-995001",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            status="resolved",
            submitted_at=now - timedelta(days=10),
            asset_id=asset_id,
            is_public=True,
            resolved_at=now - timedelta(days=9),
        )
        session.add_all([
            IssueStatusHistory(
                issue_id=i1.id,
                from_status="pending_verification",
                to_status="resolved",
                changed_by=uuid.UUID(DEMO_ROADS_SUP_ID),
                created_at=now - timedelta(days=9),
            ),
            IssueStatusHistory(
                issue_id=i1.id,
                from_status="resolved",
                to_status="disputed",
                created_at=now - timedelta(days=8),
            ),
            IssueStatusHistory(
                issue_id=i1.id,
                from_status="disputed",
                to_status="reopened",
                created_at=now - timedelta(days=7),
            ),
            Dispute(
                issue_id=i1.id,
                raised_by=uuid.UUID(DEMO_CITIZEN_ID),
                reason_code="partial_fix",
                description="First dispute on issue.",
                status="upheld_reopened",
            ),
            Dispute(
                issue_id=i1.id,
                raised_by=uuid.UUID(DEMO_CITIZEN_ID),
                reason_code="poor_quality",
                description="Second dispute must not double-count issue.",
                status="dismissed",
            ),
        ])

        # 2) Second recent issue on SAME asset & SAME category (triggers asset recurring cluster)
        _make_issue(
            session,
            ref_code="JS-CBE-2026-995002",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            status="in_progress",
            submitted_at=now - timedelta(days=8),  # >= 7 days unresolved -> triggers backlog recommendation
            asset_id=asset_id,
            is_public=False,  # private issue must NOT increment asset public_issue_count
        )

        # 3) Old issue (> 60 days) on SAME asset (must NOT enter 60-day recurring cluster)
        _make_issue(
            session,
            ref_code="JS-CBE-2026-995003",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            status="closed",
            submitted_at=now - timedelta(days=75),
            asset_id=asset_id,
            resolved_at=now - timedelta(days=74),
        )

        # 4) & 5) Two non-asset Roads issues in SAME rounded grid cell (11.025, 77.003) -> grid cluster
        _make_issue(
            session,
            ref_code="JS-CBE-2026-995004",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            status="submitted",
            submitted_at=now - timedelta(days=3),
            public_lat=11.025,
            public_lng=77.003,
        )
        _make_issue(
            session,
            ref_code="JS-CBE-2026-995005",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            status="submitted",
            submitted_at=now - timedelta(days=2),
            public_lat=11.025,
            public_lng=77.003,
        )

        # 6) Different category (Water) in same grid cell & Water dept (must NOT combine with Roads)
        _make_issue(
            session,
            ref_code="JS-CBE-2026-995006",
            cat_id=CAT_WATER,
            region_id=REGION_W02,
            dept_id=DEPT_WATER,
            status="submitted",
            submitted_at=now - timedelta(days=1),
            public_lat=11.025,
            public_lng=77.003,
        )

        # 7) State-level issue (outside Coimbatore district_admin scope)
        _make_issue(
            session,
            ref_code="JS-CBE-2026-995007",
            cat_id=CAT_ROADS,
            region_id=REGION_STATE_TN,
            dept_id=None,
            status="submitted",
            submitted_at=now - timedelta(days=1),
        )

        session.commit()
    finally:
        session.close()

    roads_sup = _demo_headers(client, SUPERVISOR_EMAIL)
    district = _demo_headers(client, DISTRICT_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)

    # Summary checks (Roads supervisor sees ONLY 5 Roads issues)
    sup_sum_res = client.get("/api/v1/gov/intelligence/summary", headers=roads_sup)
    assert sup_sum_res.status_code == 200, sup_sum_res.text
    _assert_no_pii_or_exact_coords(sup_sum_res.text)
    sup_sum = sup_sum_res.json()
    assert sup_sum["total_issues"] == 5
    assert sup_sum["resolved_issues"] == 1
    assert sup_sum["closed_issues"] == 1
    assert sup_sum["in_progress_issues"] == 1
    assert sup_sum["avg_resolution_hours"] is not None
    assert 23.0 <= sup_sum["avg_resolution_hours"] <= 25.0
    assert sup_sum["avg_backlog_age_hours"] is not None
    # Two disputes on i1 count as 1 disputed issue out of 2 eligible (resolved + closed)
    assert sup_sum["disputed_issue_count"] == 1
    assert sup_sum["dispute_eligible_issue_count"] == 2
    assert sup_sum["dispute_rate"] == 0.5
    # i1 transitioned resolved -> disputed -> reopened; i3 closed (no reopen) => 1 / 2 = 0.5
    assert sup_sum["reopened_issue_count"] == 1
    assert sup_sum["ever_resolved_issue_count"] == 2
    assert sup_sum["reopen_rate"] == 0.5
    assert sum(b["issue_count"] for b in sup_sum["trend_buckets"]) == 4  # 4 within last 28 days

    # Recurring clusters & deterministic recommendations
    rec_res1 = client.get("/api/v1/gov/intelligence/recurring?window_days=60&min_issues=2", headers=roads_sup)
    rec_res2 = client.get("/api/v1/gov/intelligence/recurring?window_days=60&min_issues=2", headers=roads_sup)
    assert rec_res1.status_code == 200
    _assert_no_pii_or_exact_coords(rec_res1.text)
    assert rec_res1.json() == rec_res2.json()  # Deterministic!

    clusters = rec_res1.json()["clusters"]
    assert len(clusters) == 2
    types = {c["grouping_type"] for c in clusters}
    assert types == {"asset", "public_grid_cell"}
    asset_cluster = next(c for c in clusters if c["grouping_type"] == "asset")
    assert asset_cluster["distinct_issue_count"] == 2  # Old 75-day issue excluded!
    grid_cluster = next(c for c in clusters if c["grouping_type"] == "public_grid_cell")
    assert grid_cluster["distinct_issue_count"] == 2
    assert grid_cluster["public_lat"] == 11.025
    assert grid_cluster["public_lng"] == 77.003

    recs = rec_res1.json()["recommendations"]
    rec_types = {r["recommendation_type"] for r in recs}
    assert {
        "asset_recurring_maintenance",
        "area_recurring_inspection",
        "regional_cluster_review",
        "backlog_age_review",
    }.issubset(rec_types)
    assert all(r["is_rule_based"] is True and r["triggering_count"] > 0 for r in recs)

    # Hotspots scope check (district sees Coimbatore W01 + W02, NOT State-level issue)
    dist_hot = client.get("/api/v1/gov/intelligence/hotspots?period_days=60", headers=district)
    assert dist_hot.status_code == 200
    _assert_no_pii_or_exact_coords(dist_hot.text)
    hot_body = dist_hot.json()
    assert hot_body["is_predictive_risk_score"] is False
    assert hot_body["classification"] == "observed_issue_counts"
    assert sum(h["total_count"] for h in hot_body["items"]) == 5  # 4 recent Roads + 1 Water (75d & State excluded)

    # Platform admin sees all 6 recent issues across TN
    plat_hot = client.get("/api/v1/gov/intelligence/hotspots?period_days=60", headers=platform)
    assert plat_hot.status_code == 200
    assert sum(h["total_count"] for h in plat_hot.json()["items"]) == 6

    # Asset intelligence scope & counts
    asset_res = client.get("/api/v1/gov/intelligence/assets", headers=roads_sup)
    assert asset_res.status_code == 200
    _assert_no_pii_or_exact_coords(asset_res.text)
    assert all(a["department_id"] == DEPT_ROADS for a in asset_res.json()["items"])
    matched_asset = next(a for a in asset_res.json()["items"] if a["id"] == str(asset_id))
    assert matched_asset["public_issue_count"] == 2  # i1 + i3 (i2 is private)
    assert matched_asset["recurring_issue_count"] == 2  # i1 + i2 within 60 days
