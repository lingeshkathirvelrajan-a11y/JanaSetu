"""Day 5 backend tests: civic issue creation, routing, permissions, isolation, and rollback."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

import pytest

from app.core.database import get_session_factory
from app.models.entities import (
    AuditLog,
    CivicIssue,
    IssueAssignment,
    IssueLocation,
    IssueStatusHistory,
)
from tests.conftest import make_test_jwt

# Seeded IDs from seed_service.py
CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"
WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_LOCAL_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_STATE_HWY = "50000000-0000-0000-0000-000000000002"
DEPT_NAT_HWY = "50000000-0000-0000-0000-000000000003"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"


def _create_citizen_headers(client, email: str = "reporter.a@example.com") -> tuple[dict, str]:
    uid = str(uuid.uuid4())
    token = make_test_jwt(uid, email, full_name="Citizen Reporter")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert r.status_code == 200
    return headers, uid


def _valid_payload(**overrides) -> dict:
    base = {
        "title": "Deep pothole near bus stop",
        "description": "Large pothole across the left lane causing two-wheelers to swerve dangerously.",
        "category_id": CAT_ROADS,
        "region_id": WARD_W01,
        "latitude": 11.016842,
        "longitude": 76.967418,
        "address_text": "12 Cross Cut Road, Gandhipuram",
        "landmark_text": "Opposite Gandhipuram Town Bus Stand",
        "location_source": "map_pin",
        "asset_class_hint": "local_road",
        "safety_hazard_flag": True,
    }
    base.update(overrides)
    return base


def test_create_issue_succeeds_with_ref_code_routing_and_audit(client) -> None:
    headers, uid = _create_citizen_headers(client)
    resp = client.post("/api/v1/issues", headers=headers, json=_valid_payload())
    assert resp.status_code == 201
    body = resp.json()

    year = datetime.now(timezone.utc).year
    assert re.match(rf"^JS-CBE-{year}-000001$", body["reference_code"])
    assert body["status"] == "submitted"
    assert body["department_id"] == DEPT_LOCAL_ROADS
    assert "auto-routed" in body["routing_explanation"].lower()
    # Roads base_severity=3 (45 pts) + safety_hazard (25 pts) = 70 -> high
    assert body["priority_score"] == 70.0
    assert body["priority_level"] == "high"
    # Privacy rounding
    assert body["location"]["latitude"] == 11.016842
    assert body["location"]["public_lat"] == 11.017
    assert body["location"]["public_lng"] == 76.967

    # Verify DB child records created atomically
    session = get_session_factory()()
    try:
        iid = uuid.UUID(body["id"])
        assert session.get(CivicIssue, iid).reporter_id == uuid.UUID(uid)
        assert session.get(IssueLocation, iid) is not None
        assert session.query(IssueStatusHistory).filter(IssueStatusHistory.issue_id == iid).count() == 1
        assignments = session.query(IssueAssignment).filter(IssueAssignment.issue_id == iid).all()
        assert len(assignments) == 1 and assignments[0].assignment_type == "auto_route"
        audits = session.query(AuditLog).filter(AuditLog.entity_id == iid, AuditLog.action == "issue.created").all()
        assert len(audits) == 1
    finally:
        session.close()


def test_jurisdiction_routing_distinguishes_local_state_central_and_water(client) -> None:
    headers, _ = _create_citizen_headers(client, "routing.test@example.com")

    r_state = client.post(
        "/api/v1/issues", headers=headers, json=_valid_payload(asset_class_hint="state_highway")
    )
    assert r_state.status_code == 201
    assert r_state.json()["department_id"] == DEPT_STATE_HWY
    assert r_state.json()["reference_code"].endswith("-000001")

    r_nat = client.post(
        "/api/v1/issues", headers=headers, json=_valid_payload(asset_class_hint="national_highway")
    )
    assert r_nat.status_code == 201
    assert r_nat.json()["department_id"] == DEPT_NAT_HWY
    assert r_nat.json()["reference_code"].endswith("-000002")

    r_water = client.post(
        "/api/v1/issues",
        headers=headers,
        json=_valid_payload(category_id=CAT_WATER, asset_class_hint="water_pipeline", safety_hazard_flag=False),
    )
    assert r_water.status_code == 201
    assert r_water.json()["department_id"] == DEPT_WATER
    assert r_water.json()["reference_code"].endswith("-000003")


def test_rejects_client_injected_server_owned_fields(client) -> None:
    headers, _ = _create_citizen_headers(client, "inject@example.com")
    for forbidden_field, val in [
        ("reporter_id", str(uuid.uuid4())),
        ("current_department_id", DEPT_NAT_HWY),
        ("status", "resolved"),
        ("priority_level", "critical"),
    ]:
        payload = _valid_payload(**{forbidden_field: val})
        resp = client.post("/api/v1/issues", headers=headers, json=payload)
        assert resp.status_code == 422, f"Expected 422 for {forbidden_field}, got {resp.status_code}"


def test_invalid_category_and_region_return_400_without_persisting(client) -> None:
    headers, _ = _create_citizen_headers(client, "badrefs@example.com")

    r_cat = client.post("/api/v1/issues", headers=headers, json=_valid_payload(category_id=str(uuid.uuid4())))
    assert r_cat.status_code == 400
    assert r_cat.json()["error"]["code"] == "INVALID_CATEGORY"

    r_reg = client.post("/api/v1/issues", headers=headers, json=_valid_payload(region_id=str(uuid.uuid4())))
    assert r_reg.status_code == 400
    assert r_reg.json()["error"]["code"] == "INVALID_REGION"

    session = get_session_factory()()
    try:
        assert session.query(CivicIssue).count() == 0
    finally:
        session.close()


def test_unauthorized_and_wrong_role_rejected(client) -> None:
    # Unauthenticated -> 401
    assert client.post("/api/v1/issues", json=_valid_payload()).status_code == 401
    assert client.get("/api/v1/issues/my").status_code == 401
    assert client.get(f"/api/v1/issues/{uuid.uuid4()}").status_code == 401

    # Demo dept_operator and platform_admin do NOT hold issue:create -> 403
    for email in ["operator.demo@janasetu.local", "platform.demo@janasetu.local"]:
        tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
        resp = client.post("/api/v1/issues", headers={"Authorization": f"Bearer {tok}"}, json=_valid_payload())
        assert resp.status_code == 403


def test_citizen_only_sees_own_issues(client) -> None:
    headers_a, _ = _create_citizen_headers(client, "owner.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "owner.b@example.com")

    created = client.post("/api/v1/issues", headers=headers_a, json=_valid_payload())
    assert created.status_code == 201
    issue_id = created.json()["id"]

    # Owner can view list and detail
    list_a = client.get("/api/v1/issues/my", headers=headers_a).json()
    assert list_a["total"] == 1 and list_a["items"][0]["id"] == issue_id
    assert client.get(f"/api/v1/issues/{issue_id}", headers=headers_a).status_code == 200

    # Other citizen cannot view list entry or detail (404 avoids existence leak)
    list_b = client.get("/api/v1/issues/my", headers=headers_b).json()
    assert list_b["total"] == 0
    assert client.get(f"/api/v1/issues/{issue_id}", headers=headers_b).status_code == 404


def test_transaction_rolls_back_completely_on_failure(client, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, _ = _create_citizen_headers(client, "rollback@example.com")

    from app.repositories import issue_repository

    real_persist = issue_repository.persist_issue_bundle

    def failing_persist(*args, **kwargs):
        real_persist(*args, **kwargs)
        raise RuntimeError("Simulated DB failure before commit")

    monkeypatch.setattr(issue_repository, "persist_issue_bundle", failing_persist)

    resp = client.post("/api/v1/issues", headers=headers, json=_valid_payload())
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "ISSUE_CREATION_FAILED"

    session = get_session_factory()()
    try:
        assert session.query(CivicIssue).count() == 0
        assert session.query(IssueLocation).count() == 0
        assert session.query(IssueStatusHistory).count() == 0
        assert session.query(IssueAssignment).count() == 0
        assert session.query(AuditLog).filter(AuditLog.action == "issue.created").count() == 0
    finally:
        session.close()
