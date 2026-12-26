"""Day 13 Task 2 tests: In-App Notification Service & APIs."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import get_session_factory
from app.models.entities import Notification
from app.services import notification_service

DEMO_CITIZEN_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEMO_OPERATOR_ID = uuid.UUID("a0000000-0000-0000-0000-000000000002")

CITIZEN_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"


def _demo_headers(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_notifications_unauthenticated_and_empty_state(client) -> None:
    fake_id = uuid.uuid4()
    # 1–4. All four endpoints strictly require authentication
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401
    assert client.post(f"/api/v1/notifications/{fake_id}/read").status_code == 401
    assert client.post("/api/v1/notifications/read-all").status_code == 401

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    # 14. Valid empty response
    empty = client.get("/api/v1/notifications", headers=citizen)
    assert empty.status_code == 200
    assert empty.json() == {
        "items": [],
        "total": 0,
        "unread_count": 0,
        "limit": 20,
        "offset": 0,
    }
    assert client.get("/api/v1/notifications/unread-count", headers=citizen).json() == {
        "unread_count": 0
    }


def test_notifications_ownership_pagination_ordering_mark_read_and_privacy(client) -> None:
    session = get_session_factory()()
    try:
        t0 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
        n1 = notification_service.create_notification(
            session,
            recipient_user_id=DEMO_CITIZEN_ID,
            notification_type="issue_submitted",
            title="Report submitted",
            body="Your report JS-CBE-2026-000101 has been received.",
            commit=False,
        )
        n1.created_at = t0

        n2 = notification_service.create_notification(
            session,
            recipient_user_id=DEMO_CITIZEN_ID,
            notification_type="status_updated",
            title="Status updated",
            body="Your report JS-CBE-2026-000101 moved to assigned.",
            commit=False,
        )
        n2.created_at = t0 + timedelta(minutes=10)

        n3 = notification_service.create_notification(
            session,
            recipient_user_id=DEMO_CITIZEN_ID,
            notification_type="status_updated",
            title="Already read update",
            body="Earlier read status update.",
            commit=False,
        )
        n3.created_at = t0 + timedelta(minutes=5)
        n3.is_read = True

        other = notification_service.create_notification(
            session,
            recipient_user_id=DEMO_OPERATOR_ID,
            notification_type="issue_assigned",
            title="Operator notification",
            body="Assigned issue alert.",
            commit=False,
        )
        other.created_at = t0 + timedelta(minutes=20)
        session.commit()

        n1_id, n2_id, n3_id, other_id = n1.id, n2.id, n3.id, other.id
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)

    # 5, 6, 9, 13. Citizen sees ONLY own notifications, newest first
    res = client.get("/api/v1/notifications", headers=citizen)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 3
    assert body["unread_count"] == 2
    assert [item["id"] for item in body["items"]] == [str(n2_id), str(n3_id), str(n1_id)]
    assert str(other_id) not in res.text

    # 20–22. No user_id or sensitive keys exposed
    for item in body["items"]:
        assert "user_id" not in item
        for forbidden in ("email", "phone", "address_text", "signed_url", "token", "internal_note"):
            assert forbidden not in item
        assert set(item.keys()) == {
            "id",
            "issue_id",
            "notification_type",
            "title",
            "body",
            "is_read",
            "created_at",
        }

    # Unread count excludes other users
    assert client.get("/api/v1/notifications/unread-count", headers=citizen).json() == {
        "unread_count": 2
    }
    assert client.get("/api/v1/notifications/unread-count", headers=operator).json() == {
        "unread_count": 1
    }

    # 10–12. Custom pagination & max page size enforcement
    page = client.get("/api/v1/notifications?limit=1&offset=1", headers=citizen)
    assert page.status_code == 200
    assert len(page.json()["items"]) == 1
    assert page.json()["items"][0]["id"] == str(n3_id)
    assert client.get("/api/v1/notifications?limit=101", headers=citizen).status_code == 422
    assert client.get("/api/v1/notifications?limit=0", headers=citizen).status_code == 422

    # 7–8. Non-owned and nonexistent both return identical 404
    non_owned = client.post(f"/api/v1/notifications/{other_id}/read", headers=citizen)
    missing = client.post(f"/api/v1/notifications/{uuid.uuid4()}/read", headers=citizen)
    assert non_owned.status_code == 404
    assert missing.status_code == 404
    assert non_owned.json()["error"]["code"] == missing.json()["error"]["code"]

    # 15–16. Single mark-read persists & repeated call is idempotent
    r1 = client.post(f"/api/v1/notifications/{n2_id}/read", headers=citizen)
    assert r1.status_code == 200
    assert r1.json()["is_read"] is True
    r2 = client.post(f"/api/v1/notifications/{n2_id}/read", headers=citizen)
    assert r2.status_code == 200
    assert r2.json()["is_read"] is True
    assert client.get("/api/v1/notifications/unread-count", headers=citizen).json() == {
        "unread_count": 1
    }

    # 17–19. Mark-all-read updates only current user's remaining unread (n1); repeat returns 0
    bulk1 = client.post("/api/v1/notifications/read-all", headers=citizen)
    assert bulk1.status_code == 200
    assert bulk1.json() == {"updated_count": 1}
    bulk2 = client.post("/api/v1/notifications/read-all", headers=citizen)
    assert bulk2.status_code == 200
    assert bulk2.json() == {"updated_count": 0}

    # Operator's notification remains untouched & unread
    session = get_session_factory()()
    try:
        assert session.get(Notification, other_id).is_read is False
        assert session.get(Notification, n1_id).is_read is True
        assert session.get(Notification, n2_id).is_read is True
        assert session.get(Notification, n3_id).is_read is True
    finally:
        session.close()


def test_notifications_routes_registered_in_openapi(client) -> None:
    oa = client.get("/openapi.json")
    assert oa.status_code == 200
    paths = oa.json()["paths"]
    assert "get" in paths["/api/v1/notifications"]
    assert "get" in paths["/api/v1/notifications/unread-count"]
    assert "post" in paths["/api/v1/notifications/{notification_id}/read"]
    assert "post" in paths["/api/v1/notifications/read-all"]
