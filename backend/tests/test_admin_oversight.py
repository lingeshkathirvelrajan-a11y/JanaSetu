"""Day 12 Task 2 tests: Admin Oversight APIs (scoped audit logs & read-only jurisdictions)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import get_session_factory
from app.models.entities import AuditLog, DepartmentJurisdiction

REGION_STATE_TN = "30000000-0000-0000-0000-000000000002"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"
DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"

CITIZEN_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"
SUPERVISOR_EMAIL = "supervisor.demo@janasetu.local"
DISTRICT_EMAIL = "district.demo@janasetu.local"
PLATFORM_EMAIL = "platform.demo@janasetu.local"

SECRET_EMAIL = "leak.test@example.com"
SECRET_PHONE = "9998887776"
SECRET_TOKEN = "eyJhbGciOiJIUzI1NiJ9.secret"
SECRET_SIGNED_URL = "https://mock.supabase.co/storage/v1/object/sign/bucket/path?token=xyz"
SECRET_RULE_NOTE = "INTERNAL-JURISDICTION-NOTE-DO-NOT-EXPOSE"


def _demo_headers(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_audit_logs(session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, datetime]:
    base_time = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    ent_a = uuid.uuid4()
    ent_b = uuid.uuid4()
    ent_c = uuid.uuid4()

    # Roads Coimbatore audit with sensitive fields that MUST be redacted
    a1 = AuditLog(
        actor_id=uuid.UUID(DEMO_CITIZEN_ID),
        actor_role="citizen",
        action="issue.created",
        entity_type="civic_issues",
        entity_id=ent_a,
        region_id=uuid.UUID(REGION_WARD_W01),
        department_id=uuid.UUID(DEPT_ROADS),
        summary_json={
            "from_status": None,
            "to_status": "submitted",
            "email": SECRET_EMAIL,
            "phone": SECRET_PHONE,
            "token": SECRET_TOKEN,
            "nested": {"signed_url": SECRET_SIGNED_URL, "note_hint": f"contact {SECRET_EMAIL}"},
            "has_public_note": True,
        },
        request_id="req-secret-123",
        created_at=base_time + timedelta(hours=2),
    )
    # Water Coimbatore audit (must be hidden from Roads supervisor)
    a2 = AuditLog(
        actor_id=uuid.UUID(DEMO_CITIZEN_ID),
        actor_role="dept_supervisor",
        action="issue.status_updated",
        entity_type="civic_issues",
        entity_id=ent_b,
        region_id=uuid.UUID(REGION_WARD_W01),
        department_id=uuid.UUID(DEPT_WATER),
        summary_json={"from_status": "assigned", "to_status": "in_progress"},
        created_at=base_time + timedelta(hours=1),
    )
    # State-level audit (outside Coimbatore district_admin scope)
    a3 = AuditLog(
        actor_id=uuid.UUID(DEMO_CITIZEN_ID),
        actor_role="state_admin",
        action="dispute.reviewed",
        entity_type="disputes",
        entity_id=ent_c,
        region_id=uuid.UUID(REGION_STATE_TN),
        department_id=None,
        summary_json={"new_dispute_status": "under_review"},
        created_at=base_time,
    )
    session.add_all([a1, a2, a3])

    # Stamp a sentinel internal note on one seeded jurisdiction rule
    rule = session.query(DepartmentJurisdiction).first()
    assert rule is not None
    rule.notes = SECRET_RULE_NOTE

    session.commit()
    return ent_a, ent_b, ent_c, base_time


def test_audit_logs_auth_scope_filters_pagination_and_redaction(client) -> None:
    session = get_session_factory()()
    try:
        ent_a, ent_b, ent_c, base_time = _seed_audit_logs(session)
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)
    roads_sup = _demo_headers(client, SUPERVISOR_EMAIL)
    district = _demo_headers(client, DISTRICT_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)

    # Unauthenticated (401) & unauthorized roles (403)
    assert client.get("/api/v1/admin/audit-logs").status_code == 401
    assert client.get("/api/v1/admin/audit-logs", headers=citizen).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=operator).status_code == 403

    # Platform admin sees all 3 rows, deterministic newest-first, redacted metadata
    plat_res = client.get("/api/v1/admin/audit-logs?page=1&page_size=2", headers=platform)
    assert plat_res.status_code == 200, plat_res.text
    plat_body = plat_res.json()
    assert plat_body["total"] == 3
    assert plat_body["page"] == 1
    assert plat_body["page_size"] == 2
    assert plat_body["total_pages"] == 2
    assert len(plat_body["items"]) == 2
    assert plat_body["items"][0]["entity_id"] == str(ent_a)
    assert plat_body["items"][1]["entity_id"] == str(ent_b)

    # Sensitive values & actor_id / request_id MUST NOT leak
    raw_text = plat_res.text
    for secret in (SECRET_EMAIL, SECRET_PHONE, SECRET_TOKEN, SECRET_SIGNED_URL, "req-secret-123", DEMO_CITIZEN_ID):
        assert secret not in raw_text, f"Leaked sensitive value: {secret}"
    top_item = plat_body["items"][0]
    assert "actor_id" not in top_item
    assert "request_id" not in top_item
    assert top_item["summary"]["email"] == "[REDACTED]"
    assert top_item["summary"]["phone"] == "[REDACTED]"
    assert top_item["summary"]["token"] == "[REDACTED]"
    assert top_item["summary"]["nested"]["signed_url"] == "[REDACTED]"
    assert top_item["summary"]["nested"]["note_hint"] == "[REDACTED]"
    assert top_item["summary"]["has_public_note"] is True

    # Roads supervisor sees ONLY Roads department rows (Water & State hidden)
    sup_res = client.get("/api/v1/admin/audit-logs", headers=roads_sup)
    assert sup_res.status_code == 200
    sup_ids = [item["entity_id"] for item in sup_res.json()["items"]]
    assert sup_ids == [str(ent_a)]
    assert str(ent_b) not in sup_ids
    assert str(ent_c) not in sup_ids

    # District admin sees Coimbatore rows (Roads & Water), NOT State-level row
    dist_res = client.get("/api/v1/admin/audit-logs", headers=district)
    assert dist_res.status_code == 200
    dist_ids = {item["entity_id"] for item in dist_res.json()["items"]}
    assert dist_ids == {str(ent_a), str(ent_b)}
    assert str(ent_c) not in dist_ids

    # Filtering by action, entity_type, entity_id, and date range
    by_action = client.get("/api/v1/admin/audit-logs?action=dispute.reviewed", headers=platform)
    assert by_action.status_code == 200
    assert by_action.json()["total"] == 1
    assert by_action.json()["items"][0]["entity_id"] == str(ent_c)

    by_entity = client.get(
        f"/api/v1/admin/audit-logs?entity_type=civic_issues&entity_id={ent_b}",
        headers=platform,
    )
    assert by_entity.status_code == 200
    assert by_entity.json()["total"] == 1

    d_from = (base_time + timedelta(minutes=30)).isoformat().replace("+00:00", "Z")
    d_to = (base_time + timedelta(minutes=90)).isoformat().replace("+00:00", "Z")
    by_date = client.get(
        f"/api/v1/admin/audit-logs?date_from={d_from}&date_to={d_to}",
        headers=platform,
    )
    assert by_date.status_code == 200
    assert by_date.json()["total"] == 1
    assert by_date.json()["items"][0]["entity_id"] == str(ent_b)

    # Empty result returns clean pagination metadata
    empty = client.get("/api/v1/admin/audit-logs?action=nonexistent.action", headers=platform)
    assert empty.status_code == 200
    assert empty.json() == {"items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0}

    # Invalid pagination & inverted date range handled safely
    assert client.get("/api/v1/admin/audit-logs?page=0", headers=platform).status_code == 422
    assert client.get("/api/v1/admin/audit-logs?page_size=500", headers=platform).status_code == 422
    bad_range = client.get(
        f"/api/v1/admin/audit-logs?date_from={d_to}&date_to={d_from}",
        headers=platform,
    )
    assert bad_range.status_code == 400
    assert bad_range.json()["error"]["code"] == "INVALID_DATE_RANGE"


def test_jurisdictions_auth_relationships_redaction_and_readonly(client) -> None:
    session = get_session_factory()()
    try:
        _seed_audit_logs(session)
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)
    supervisor = _demo_headers(client, SUPERVISOR_EMAIL)
    district = _demo_headers(client, DISTRICT_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)

    # Auth matrix: only district/state/central/platform admin permitted
    assert client.get("/api/v1/admin/jurisdictions").status_code == 401
    for headers in (citizen, operator, supervisor):
        assert client.get("/api/v1/admin/jurisdictions", headers=headers).status_code == 403

    # Authorized retrieval with full joined department/category/region labels
    for headers in (district, platform):
        res = client.get("/api/v1/admin/jurisdictions?page=1&page_size=20", headers=headers)
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["total"] == 10
        assert body["page"] == 1
        assert body["total_pages"] == 1
        first = body["items"][0]
        assert first["department_code"]
        assert first["department_name"]
        assert first["category_code"]
        assert first["region_code"]
        assert first["region_name"]
        # Internal notes MUST NOT be exposed
        assert "notes" not in first
        assert SECRET_RULE_NOTE not in res.text

    # Empty filter result handled cleanly
    inactive = client.get("/api/v1/admin/jurisdictions?is_active=false", headers=platform)
    assert inactive.status_code == 200
    assert inactive.json() == {"items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0}

    # Read-only guarantee (no POST / DELETE allowed)
    assert client.post("/api/v1/admin/jurisdictions", headers=platform, json={}).status_code == 405
    assert client.delete("/api/v1/admin/jurisdictions", headers=platform).status_code == 405


def test_admin_oversight_negative_filters_and_scope_bypass_resistance(client) -> None:
    session = get_session_factory()()
    try:
        _ent_a, ent_b, ent_c, _ = _seed_audit_logs(session)
    finally:
        session.close()

    roads_sup = _demo_headers(client, SUPERVISOR_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)

    # Roads supervisor requesting a specific Water entity_id or State entity_id gets 0 rows (no leak!)
    cross_dept = client.get(f"/api/v1/admin/audit-logs?entity_id={ent_b}", headers=roads_sup)
    assert cross_dept.status_code == 200
    assert cross_dept.json()["total"] == 0
    cross_reg = client.get(f"/api/v1/admin/audit-logs?entity_id={ent_c}", headers=roads_sup)
    assert cross_reg.status_code == 200
    assert cross_reg.json()["total"] == 0

    # Malformed UUID & date parameters rejected safely without stack traces
    assert client.get("/api/v1/admin/audit-logs?entity_id=bad-uuid", headers=platform).status_code == 422
    assert client.get("/api/v1/admin/audit-logs?date_from=not-a-date", headers=platform).status_code == 422
    assert client.get("/api/v1/admin/audit-logs?date_to=99-99-9999", headers=platform).status_code == 422
    assert client.get("/api/v1/admin/audit-logs?page_size=0", headers=platform).status_code == 422
    assert client.get("/api/v1/admin/jurisdictions?page=0", headers=platform).status_code == 422
    assert client.get("/api/v1/admin/jurisdictions?page_size=101", headers=platform).status_code == 422

    # Injection-like filter strings cannot bypass SQL scoping
    sqli = client.get(
        "/api/v1/admin/audit-logs",
        headers=roads_sup,
        params={"action": "' OR '1'='1", "entity_type": "civic_issues' OR '1'='1"},
    )
    assert sqli.status_code == 200
    assert sqli.json()["total"] == 0

