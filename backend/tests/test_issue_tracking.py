"""Day 7 Task 3 tests: timeline, private evidence signed URLs, and public communication."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import (
    AuditLog,
    IssueAttachment,
    IssueCommunication,
    IssueStatusHistory,
)
from app.services import storage_service
from tests.conftest import make_test_jwt

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
WARD_W01 = "30000000-0000-0000-0000-000000000007"


def _create_citizen_headers(client, email: str) -> tuple[dict, str]:
    uid = str(uuid.uuid4())
    token = make_test_jwt(uid, email, full_name="Citizen Tester")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert r.status_code == 200
    return headers, uid


def _create_issue(client, headers: dict, title: str = "Streetlight out near park") -> str:
    r = client.post(
        "/api/v1/issues",
        headers=headers,
        json={
            "title": title,
            "description": "Two consecutive street road lamps are damaged and dark every night.",
            "category_id": CAT_ROADS,
            "region_id": WARD_W01,
            "latitude": 11.016842,
            "longitude": 76.967418,
            "location_source": "map_pin",
            "asset_class_hint": "local_road",
            "safety_hazard_flag": False,
        },
    )
    assert r.status_code == 201
    return r.json()["id"]


# ---------------------------------------------------------------------------
# Timeline Tests
# ---------------------------------------------------------------------------

def test_timeline_owner_chronological_and_hides_internal_notes(client) -> None:
    headers_a, uid_a = _create_citizen_headers(client, "tl.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "tl.b@example.com")
    issue_id = _create_issue(client, headers_a)

    session = get_session_factory()()
    try:
        t0 = datetime.now(timezone.utc)
        session.add(
            IssueStatusHistory(
                issue_id=uuid.UUID(issue_id),
                from_status="submitted",
                to_status="in_progress",
                changed_by=uuid.UUID(uid_a),
                public_note="Field team scheduled inspection.",
                internal_note="SECRET-INTERNAL-NOTE-NEVER-LEAK",
                created_at=t0 + timedelta(minutes=10),
            )
        )
        session.commit()
    finally:
        session.close()

    # Owner gets chronological entries without internal_note or changed_by
    r = client.get(f"/api/v1/issues/{issue_id}/timeline", headers=headers_a)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 2
    assert body["items"][0]["to_status"] == "submitted"
    assert body["items"][1]["to_status"] == "in_progress"
    assert body["items"][1]["public_note"] == "Field team scheduled inspection."
    assert "SECRET-INTERNAL-NOTE-NEVER-LEAK" not in r.text
    for item in body["items"]:
        assert "internal_note" not in item
        assert "changed_by" not in item

    # Non-owner gets 404; unauthenticated gets 401
    assert client.get(f"/api/v1/issues/{issue_id}/timeline", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/issues/{issue_id}/timeline").status_code == 401


def test_timeline_empty_returns_valid_list(client) -> None:
    headers, _ = _create_citizen_headers(client, "tl.empty@example.com")
    issue_id = _create_issue(client, headers)

    session = get_session_factory()()
    try:
        session.query(IssueStatusHistory).filter(
            IssueStatusHistory.issue_id == uuid.UUID(issue_id)
        ).delete()
        session.commit()
    finally:
        session.close()

    r = client.get(f"/api/v1/issues/{issue_id}/timeline", headers=headers)
    assert r.status_code == 200
    assert r.json() == {"issue_id": issue_id, "items": []}


# ---------------------------------------------------------------------------
# Private Evidence & Signed URL Tests
# ---------------------------------------------------------------------------

def test_attachments_list_signed_url_security_and_isolation(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers_a, uid_a = _create_citizen_headers(client, "ev.a@example.com")
    headers_b, uid_b = _create_citizen_headers(client, "ev.b@example.com")
    issue_a = _create_issue(client, headers_a, "Owner A road pothole")
    issue_b = _create_issue(client, headers_b, "Owner B road pothole")

    bucket = get_settings().storage_bucket_private
    att_a_path = f"issues/{issue_a}/secret-uuid-object-a.jpg"
    att_wrong_bucket_path = f"issues/{issue_a}/wrong-bucket.jpg"

    session = get_session_factory()()
    try:
        att_a = IssueAttachment(
            issue_id=uuid.UUID(issue_a),
            uploaded_by=uuid.UUID(uid_a),
            storage_bucket=bucket,
            storage_path=att_a_path,
            mime_type="image/jpeg",
            file_size_bytes=12345,
            sha256_hash="a" * 64,
            width_px=800,
            height_px=600,
            exif_metadata={"exif_present": False},
            is_public_permitted=False,
        )
        att_b = IssueAttachment(
            issue_id=uuid.UUID(issue_b),
            uploaded_by=uuid.UUID(uid_b),
            storage_bucket=bucket,
            storage_path=f"issues/{issue_b}/secret-uuid-object-b.jpg",
            mime_type="image/png",
            file_size_bytes=5432,
            sha256_hash="b" * 64,
            width_px=400,
            height_px=300,
            exif_metadata={"exif_present": True, "gps_tag_present": False},
            is_public_permitted=False,
        )
        att_bad_bucket = IssueAttachment(
            issue_id=uuid.UUID(issue_a),
            uploaded_by=uuid.UUID(uid_a),
            storage_bucket="public-bucket-mismatch",
            storage_path=att_wrong_bucket_path,
            mime_type="image/jpeg",
            file_size_bytes=100,
            sha256_hash="c" * 64,
            exif_metadata={"exif_present": False},
            is_public_permitted=False,
        )
        session.add_all([att_a, att_b, att_bad_bucket])
        session.commit()
        att_a_id = str(att_a.id)
        att_b_id = str(att_b.id)
        att_bad_bucket_id = str(att_bad_bucket.id)
    finally:
        session.close()

    # Owner lists attachments — raw storage_path & storage_bucket must NOT appear
    r_list = client.get(f"/api/v1/issues/{issue_a}/attachments", headers=headers_a)
    assert r_list.status_code == 200
    assert att_a_path not in r_list.text
    for item in r_list.json()["items"]:
        assert "storage_path" not in item
        assert "storage_bucket" not in item
        assert "exif_available" in item
    assert r_list.json()["items"][0]["exif_available"] is False

    # Non-owner gets 404 on listing
    assert client.get(f"/api/v1/issues/{issue_a}/attachments", headers=headers_b).status_code == 404

    # Mock Supabase Storage signed URL call
    seen_calls: list[tuple[str, str, int]] = []

    def fake_sign(bucket: str, object_path: str, expires_in_seconds: int = 300) -> tuple[str, int]:
        seen_calls.append((bucket, object_path, expires_in_seconds))
        return "https://mockproject.supabase.co/storage/v1/object/sign/janasetu-evidence-private/tok?token=abc", 300

    monkeypatch.setattr(storage_service, "create_signed_download_url", fake_sign)

    # Owner gets short-lived signed URL (300s) with NO raw path or credentials exposed
    r_sign = client.get(
        f"/api/v1/issues/{issue_a}/attachments/{att_a_id}/signed-url",
        headers=headers_a,
    )
    assert r_sign.status_code == 200
    sb = r_sign.json()
    assert sb["expires_in_seconds"] == 300
    assert sb["signed_url"].startswith("https://mockproject.supabase.co/storage/v1/object/sign/")
    assert "storage_path" not in sb
    assert "storage_bucket" not in sb
    assert att_a_path not in r_sign.text
    assert seen_calls == [(bucket, att_a_path, 300)]

    # Non-owner gets 404
    assert (
        client.get(
            f"/api/v1/issues/{issue_a}/attachments/{att_a_id}/signed-url",
            headers=headers_b,
        ).status_code
        == 404
    )

    # Attachment belonging to another issue returns 404 even when caller owns issue_a
    assert (
        client.get(
            f"/api/v1/issues/{issue_a}/attachments/{att_b_id}/signed-url",
            headers=headers_a,
        ).status_code
        == 404
    )

    # Attachment with unexpected bucket is rejected with 404 (never signed)
    assert (
        client.get(
            f"/api/v1/issues/{issue_a}/attachments/{att_bad_bucket_id}/signed-url",
            headers=headers_a,
        ).status_code
        == 404
    )
    # Only the single authorized call reached Storage
    assert len(seen_calls) == 1


def test_storage_create_signed_download_url_clamps_expiry_and_normalizes(
    test_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fake-service-role-key-for-unit-test")
    get_settings.cache_clear()

    captured: dict = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"signedURL": "/object/sign/janasetu-evidence-private/issues/1/a.jpg?token=xyz"}

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json, headers):
            captured["url"] = url
            captured["json"] = json
            return FakeResponse()

    monkeypatch.setattr(storage_service.httpx, "Client", FakeClient)

    signed_url, expiry = storage_service.create_signed_download_url(
        "janasetu-evidence-private", "issues/1/a.jpg", expires_in_seconds=9999
    )
    assert expiry == 300
    assert captured["json"] == {"expiresIn": 300}
    assert signed_url == (
        "https://mockproject.supabase.co/storage/v1/object/sign/"
        "janasetu-evidence-private/issues/1/a.jpg?token=xyz"
    )


# ---------------------------------------------------------------------------
# Public Citizen–Official Communication Tests
# ---------------------------------------------------------------------------

def test_messages_filter_internal_enforce_ownership_and_audit(client) -> None:
    headers_a, uid_a = _create_citizen_headers(client, "msg.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "msg.b@example.com")
    issue_id = _create_issue(client, headers_a)

    session = get_session_factory()()
    try:
        t0 = datetime.now(timezone.utc)
        session.add(
            IssueCommunication(
                issue_id=uuid.UUID(issue_id),
                sender_id=uuid.UUID("a0000000-0000-0000-0000-000000000002"),
                sender_role_label="Roads Operator (Simulated)",
                message_text="Internal crew note — do not expose to citizen.",
                is_internal=True,
                created_at=t0 - timedelta(minutes=10),
            )
        )
        session.add(
            IssueCommunication(
                issue_id=uuid.UUID(issue_id),
                sender_id=uuid.UUID("a0000000-0000-0000-0000-000000000002"),
                sender_role_label="Roads Operator (Simulated)",
                message_text="Team will inspect this stretch tomorrow morning.",
                is_internal=False,
                created_at=t0 - timedelta(minutes=5),
            )
        )
        session.commit()
    finally:
        session.close()

    # Citizen sends a public reply
    r_send = client.post(
        f"/api/v1/issues/{issue_id}/messages",
        headers=headers_a,
        json={"message_text": "Thank you, the pothole is right beside the bus shelter."},
    )
    assert r_send.status_code == 201
    sent = r_send.json()
    assert sent["sender_role_label"] == "Citizen"
    assert sent["is_own_message"] is True
    assert "is_internal" not in sent

    # Reading returns ONLY public messages in chronological order
    r_get = client.get(f"/api/v1/issues/{issue_id}/messages", headers=headers_a)
    assert r_get.status_code == 200
    items = r_get.json()["items"]
    assert len(items) == 2
    assert items[0]["sender_role_label"] == "Roads Operator (Simulated)"
    assert items[0]["is_own_message"] is False
    assert items[1]["sender_role_label"] == "Citizen"
    assert items[1]["is_own_message"] is True
    assert "Internal crew note" not in r_get.text

    # Audit log & DB sender identity check
    session = get_session_factory()()
    try:
        db_msg = session.get(IssueCommunication, uuid.UUID(sent["id"]))
        assert db_msg.sender_id == uuid.UUID(uid_a)
        assert db_msg.is_internal is False
        assert db_msg.sender_role_label == "Citizen"

        audit = (
            session.query(AuditLog)
            .filter(
                AuditLog.entity_id == db_msg.id,
                AuditLog.action == "issue.citizen_message_sent",
            )
            .one()
        )
        assert audit.actor_id == uuid.UUID(uid_a)
        assert audit.summary_json["is_internal"] is False
    finally:
        session.close()

    # Non-owner gets 404 on both GET and POST
    assert client.get(f"/api/v1/issues/{issue_id}/messages", headers=headers_b).status_code == 404
    assert (
        client.post(
            f"/api/v1/issues/{issue_id}/messages",
            headers=headers_b,
            json={"message_text": "Trying to reply to someone else's issue."},
        ).status_code
        == 404
    )

    # Rejects empty / whitespace-only messages (422)
    assert (
        client.post(
            f"/api/v1/issues/{issue_id}/messages",
            headers=headers_a,
            json={"message_text": "   "},
        ).status_code
        == 422
    )

    # Rejects injected sender_id, sender_role_label, is_internal (422)
    for field, val in [
        ("sender_id", str(uuid.uuid4())),
        ("sender_role_label", "District Administrator"),
        ("is_internal", True),
        ("issue_id", issue_id),
    ]:
        r_inj = client.post(
            f"/api/v1/issues/{issue_id}/messages",
            headers=headers_a,
            json={"message_text": "Valid text", field: val},
        )
        assert r_inj.status_code == 422, f"Expected 422 for injected field {field}"
