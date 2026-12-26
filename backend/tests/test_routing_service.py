"""Day 6 Task 3 tests: Option A strict-safety jurisdiction routing & preview endpoint."""

from __future__ import annotations

import uuid

from app.core.database import get_session_factory
from app.models.entities import (
    AdministrativeRegion,
    CivicIssue,
    Department,
    DepartmentJurisdiction,
)
from app.services import routing_service
from tests.conftest import make_test_jwt

# Seeded IDs from seed_service.py
CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_DISRUPTIONS = "60000000-0000-0000-0000-000000000008"

REGION_TN = "30000000-0000-0000-0000-000000000002"       # Tamil Nadu (state level)
REGION_CBE = "30000000-0000-0000-0000-000000000003"      # Coimbatore District
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007" # Gandhipuram Ward W01

DEPT_LOCAL_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_STATE_HWY = "50000000-0000-0000-0000-000000000002"
DEPT_NAT_HWY = "50000000-0000-0000-0000-000000000003"
DEPT_FACILITIES = "50000000-0000-0000-0000-000000000008"

RULE_LOCAL_ROAD = "70000000-0000-0000-0000-000000000001"


def _create_citizen_headers(client, email: str = "route.user@example.com") -> tuple[dict, str]:
    uid = str(uuid.uuid4())
    token = make_test_jwt(uid, email, full_name="Routing Tester")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert r.status_code == 200
    return headers, uid


def test_exact_asset_matches_local_state_and_national_highway(client) -> None:
    headers, _ = _create_citizen_headers(client, "exact.route@example.com")

    for hint, expected_dept in [
        ("local_road", DEPT_LOCAL_ROADS),
        ("state_highway", DEPT_STATE_HWY),
        ("national_highway", DEPT_NAT_HWY),
    ]:
        r = client.post(
            "/api/v1/routing/preview",
            headers=headers,
            json={
                "category_id": CAT_ROADS,
                "region_id": REGION_WARD_W01,
                "asset_class_hint": hint,
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["matched"] is True
        assert body["match_type"] == "exact_asset"
        assert body["department_id"] == expected_dept
        assert body["matched_region_id"] == REGION_CBE
        assert body["read_only"] is True
        assert "auto-routed" in body["routing_explanation"].lower()


def test_wildcard_rule_matches_when_asset_hint_unspecified(client) -> None:
    headers, _ = _create_citizen_headers(client, "wild.route@example.com")

    r = client.post(
        "/api/v1/routing/preview",
        headers=headers,
        json={
            "category_id": CAT_DISRUPTIONS,
            "region_id": REGION_WARD_W01,
            "asset_class_hint": None,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["matched"] is True
    assert body["match_type"] == "wildcard_region"
    assert body["department_id"] == DEPT_FACILITIES
    assert body["matched_region_id"] == REGION_CBE


def test_option_a_unknown_none_and_unsupported_hints_never_route_to_national_highway(client) -> None:
    headers, _ = _create_citizen_headers(client, "optA.route@example.com")

    # 1. Unknown hint on roads_potholes (no wildcard rule) -> manual_triage
    r_unk = client.post(
        "/api/v1/routing/preview",
        headers=headers,
        json={
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "asset_class_hint": "unknown",
        },
    )
    assert r_unk.status_code == 200
    b_unk = r_unk.json()
    assert b_unk["matched"] is False
    assert b_unk["match_type"] == "manual_triage"
    assert b_unk["department_id"] is None
    assert "not specified" in b_unk["routing_explanation"].lower()

    # 2. None hint on roads_potholes -> manual_triage (NOT national_highway priority 300)
    r_none = client.post(
        "/api/v1/routing/preview",
        headers=headers,
        json={
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "asset_class_hint": None,
        },
    )
    assert r_none.status_code == 200
    b_none = r_none.json()
    assert b_none["matched"] is False
    assert b_none["match_type"] == "manual_triage"
    assert b_none["department_id"] is None

    # 3. Mismatched specific hint (e.g., storm_drain on roads_potholes) -> manual_triage
    r_mismatch = client.post(
        "/api/v1/routing/preview",
        headers=headers,
        json={
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "asset_class_hint": "storm_drain",
        },
    )
    assert r_mismatch.status_code == 200
    b_mismatch = r_mismatch.json()
    assert b_mismatch["matched"] is False
    assert b_mismatch["match_type"] == "manual_triage"
    assert b_mismatch["department_id"] is None
    assert "storm_drain" in b_mismatch["routing_explanation"]

    # 4. Arbitrary unsupported hint directly at service layer -> manual_triage
    session = get_session_factory()()
    try:
        ward = session.get(AdministrativeRegion, uuid.UUID(REGION_WARD_W01))
        decision = routing_service.resolve_department(
            session, uuid.UUID(CAT_ROADS), ward, "custom_unsupported_asset"
        )
        assert decision.matched is False
        assert decision.match_type == "manual_triage"
        assert decision.department is None
        assert "custom_unsupported_asset" in decision.explanation
    finally:
        session.close()


def test_parent_state_region_in_tn_falls_back_to_manual_triage(client) -> None:
    headers, _ = _create_citizen_headers(client, "state.route@example.com")

    r = client.post(
        "/api/v1/routing/preview",
        headers=headers,
        json={
            "category_id": CAT_ROADS,
            "region_id": REGION_TN,
            "asset_class_hint": "local_road",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["matched"] is False
    assert body["match_type"] == "manual_triage"
    assert body["department_id"] is None


def test_inactive_rule_and_inactive_department_are_skipped(client) -> None:
    session = get_session_factory()()
    try:
        ward = session.get(AdministrativeRegion, uuid.UUID(REGION_WARD_W01))
        rule = session.get(DepartmentJurisdiction, uuid.UUID(RULE_LOCAL_ROAD))
        rule.is_active = False
        session.commit()

        d_rule_off = routing_service.resolve_department(
            session, uuid.UUID(CAT_ROADS), ward, "local_road"
        )
        assert d_rule_off.match_type == "manual_triage"
        assert d_rule_off.department is None

        # Re-activate rule, deactivate department instead
        rule.is_active = True
        dept = session.get(Department, uuid.UUID(DEPT_LOCAL_ROADS))
        dept.is_active = False
        session.commit()

        d_dept_off = routing_service.resolve_department(
            session, uuid.UUID(CAT_ROADS), ward, "local_road"
        )
        assert d_dept_off.match_type == "manual_triage"
        assert d_dept_off.department is None
    finally:
        session.close()


def test_parent_region_cycle_terminates_safely(client) -> None:
    session = get_session_factory()()
    try:
        reg_a = AdministrativeRegion(
            id=uuid.uuid4(),
            parent_region_id=None,
            region_type="ward",
            code="SIM-CYC-A",
            name_en="Cycle Node A",
            is_pilot_region=False,
            is_simulated=True,
        )
        reg_b = AdministrativeRegion(
            id=uuid.uuid4(),
            parent_region_id=reg_a.id,
            region_type="zone",
            code="SIM-CYC-B",
            name_en="Cycle Node B",
            is_pilot_region=False,
            is_simulated=True,
        )
        session.add_all([reg_a, reg_b])
        session.flush()
        reg_a.parent_region_id = reg_b.id
        session.commit()

        decision = routing_service.resolve_department(
            session, uuid.UUID(CAT_ROADS), reg_a, "local_road"
        )
        assert decision.matched is False
        assert decision.match_type == "manual_triage"
    finally:
        session.close()


def test_preview_is_read_only_hides_admin_notes_and_enforces_rbac(client) -> None:
    # Unauthenticated -> 401
    assert (
        client.post(
            "/api/v1/routing/preview",
            json={"category_id": CAT_ROADS, "region_id": REGION_WARD_W01},
        ).status_code
        == 401
    )

    # Non-citizen roles without issue:create -> 403
    for email in ["operator.demo@janasetu.local", "platform.demo@janasetu.local"]:
        tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
        r = client.post(
            "/api/v1/routing/preview",
            headers={"Authorization": f"Bearer {tok}"},
            json={"category_id": CAT_ROADS, "region_id": REGION_WARD_W01},
        )
        assert r.status_code == 403

    headers, _ = _create_citizen_headers(client, "sec.route@example.com")

    # Inject internal admin routing notes on seeded rule and ensure preview never exposes them
    session = get_session_factory()()
    try:
        rule = session.get(DepartmentJurisdiction, uuid.UUID(RULE_LOCAL_ROAD))
        rule.notes = "INTERNAL-SECRET-ADMIN-NOTE-DO-NOT-EXPOSE"
        session.commit()
    finally:
        session.close()

    r_ok = client.post(
        "/api/v1/routing/preview",
        headers=headers,
        json={
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "asset_class_hint": "local_road",
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["read_only"] is True
    assert "INTERNAL-SECRET-ADMIN-NOTE-DO-NOT-EXPOSE" not in r_ok.text

    # Confirm zero DB issues written by preview
    session = get_session_factory()()
    try:
        assert session.query(CivicIssue).count() == 0
    finally:
        session.close()

    # Injected department_id and routing_rule_id rejected with 422
    for field, val in [
        ("department_id", DEPT_NAT_HWY),
        ("routing_rule_id", RULE_LOCAL_ROAD),
        ("current_department_id", DEPT_NAT_HWY),
    ]:
        r_inj = client.post(
            "/api/v1/routing/preview",
            headers=headers,
            json={
                "category_id": CAT_ROADS,
                "region_id": REGION_WARD_W01,
                field: val,
            },
        )
        assert r_inj.status_code == 422, f"Expected 422 for {field}"

    # Invalid category / region -> 400
    assert (
        client.post(
            "/api/v1/routing/preview",
            headers=headers,
            json={"category_id": str(uuid.uuid4()), "region_id": REGION_WARD_W01},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/routing/preview",
            headers=headers,
            json={"category_id": CAT_ROADS, "region_id": str(uuid.uuid4())},
        ).status_code
        == 400
    )


def test_issue_creation_uses_option_a_routing_safely(client) -> None:
    headers, _ = _create_citizen_headers(client, "create.optA@example.com")

    resp = client.post(
        "/api/v1/issues",
        headers=headers,
        json={
            "title": "Unspecified road pothole near corner",
            "description": "Deep pothole on an unfamiliar road where I am unsure which agency maintains it.",
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "latitude": 11.016842,
            "longitude": 76.967418,
            "location_source": "map_pin",
            "asset_class_hint": "unknown",
            "safety_hazard_flag": False,
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["department_id"] is None
    assert "manual district triage" in body["routing_explanation"].lower()
