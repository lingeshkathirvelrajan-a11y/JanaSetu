"""Day 9 Task 3 tests: OpenCV advisory image analysis & evidence_service integration."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from io import BytesIO

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import CivicIssue, IssueAttachment, IssueLocation
from app.services import cv_advisory_service, storage_service

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"


def _encode(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _sharp_checkerboard(size: tuple[int, int] = (256, 256)) -> Image.Image:
    img = Image.new("RGB", size, (25, 25, 25))
    draw = ImageDraw.Draw(img)
    step = 16
    for y in range(0, size[1], step):
        for x in range(0, size[0], step):
            if ((x // step) + (y // step)) % 2 == 0:
                draw.rectangle([x, y, x + step - 1, y + step - 1], fill=(235, 235, 235))
    return img


def _solid_image(color: tuple[int, int, int], size: tuple[int, int] = (128, 128)) -> Image.Image:
    return Image.new("RGB", size, color)


def _demo_headers(client, email: str) -> dict:
    tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _seed_issue(session, *, ref_code: str, status: str = "in_progress") -> CivicIssue:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(CAT_ROADS),
        region_id=uuid.UUID(REGION_WARD_W01),
        current_department_id=uuid.UUID(DEPT_ROADS),
        assigned_operator_id=uuid.UUID(DEMO_ROADS_OP_ID),
        title="CV advisory test issue",
        description="Synthetic issue for testing OpenCV advisory integration.",
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=True,
        is_demo_data=True,
        submitted_at=datetime.now(timezone.utc),
    )
    session.add(iss)
    session.flush()
    session.add(
        IssueLocation(
            issue_id=iss.id,
            latitude=11.016842,
            longitude=76.967418,
            public_lat=11.017,
            public_lng=76.967,
            location_source="map_pin",
        )
    )
    session.commit()
    return iss


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_decode_valid_formats_and_sharp_analysis(fmt: str) -> None:
    data = _encode(_sharp_checkerboard(), fmt=fmt)
    res = cv_advisory_service.analyze_resolution_evidence(data)
    assert res["cv_analysis_status"] == "completed"
    assert res["analysis_version"] == cv_advisory_service.ANALYSIS_VERSION
    assert res["image_sharpness_score"] is not None
    assert res["blur_advisory"] == "clear"
    assert res["blank_image_suspected"] is False
    assert res["low_contrast_detected"] is False
    assert res["image_comparison_available"] is False
    assert res["histogram_correlation"] is None
    assert "preliminary technical signals only" in res["advisory_statement"].lower()


def test_blurry_brightness_blank_and_low_contrast_advisories() -> None:
    # Blurry image
    blurry = _sharp_checkerboard().filter(ImageFilter.GaussianBlur(radius=10))
    r_blur = cv_advisory_service.analyze_resolution_evidence(_encode(blurry, "PNG"))
    assert r_blur["cv_analysis_status"] == "completed"
    assert r_blur["blur_advisory"] == "possibly_blurry"
    assert any("blurry" in w.lower() for w in r_blur["advisory_warnings"])

    # Underexposed dark image
    r_dark = cv_advisory_service.analyze_resolution_evidence(_encode(_solid_image((10, 10, 10))))
    assert r_dark["brightness_advisory"] == "possibly_underexposed"
    assert r_dark["mean_luminance"] < 45.0
    assert r_dark["blank_image_suspected"] is True
    assert r_dark["low_contrast_detected"] is True

    # Overexposed bright image
    r_bright = cv_advisory_service.analyze_resolution_evidence(_encode(_solid_image((248, 248, 248))))
    assert r_bright["brightness_advisory"] == "possibly_overexposed"
    assert r_bright["mean_luminance"] > 215.0
    assert r_bright["blank_image_suspected"] is True

    # Low contrast mid-tone gradient (not completely blank, std between ~3 and 15)
    lc = Image.new("RGB", (128, 128), (120, 120, 120))
    draw = ImageDraw.Draw(lc)
    for x in range(0, 128, 8):
        draw.rectangle([x, 0, x + 3, 128], fill=(134, 134, 134))
    r_lc = cv_advisory_service.analyze_resolution_evidence(_encode(lc))
    assert r_lc["low_contrast_detected"] is True
    assert r_lc["blank_image_suspected"] is False


def test_invalid_buffer_unavailable_and_processing_failure_fallbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Invalid bytes -> decode_failed
    r_bad = cv_advisory_service.analyze_resolution_evidence(b"definitely-not-an-image")
    assert r_bad["cv_analysis_status"] == "decode_failed"
    assert r_bad["image_sharpness_score"] is None
    assert r_bad["mean_luminance"] is None
    assert r_bad["blur_advisory"] == "unavailable"

    # Missing OpenCV import -> unavailable
    def boom_import():
        raise ImportError("cv2 missing")

    monkeypatch.setattr(cv_advisory_service, "_import_cv", boom_import)
    r_unavail = cv_advisory_service.analyze_resolution_evidence(_encode(_sharp_checkerboard()))
    assert r_unavail["cv_analysis_status"] == "unavailable"
    assert r_unavail["image_sharpness_score"] is None

    # Unexpected runtime failure during processing -> error
    monkeypatch.undo()
    monkeypatch.setattr(
        cv_advisory_service,
        "compute_sharpness",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("CV boom")),
    )
    r_err = cv_advisory_service.analyze_resolution_evidence(_encode(_sharp_checkerboard()))
    assert r_err["cv_analysis_status"] == "error"
    assert r_err["image_sharpness_score"] is None


def test_before_and_after_histogram_and_diff_across_different_sizes() -> None:
    # Smooth gradient + shapes resembles real camera tones (unlike binary 2-value spikes)
    before_img = Image.new("RGB", (320, 240))
    for y in range(240):
        for x in range(320):
            before_img.putpixel((x, y), (int(x * 0.7), int(y * 0.9), 110))
    draw_b = ImageDraw.Draw(before_img)
    draw_b.rectangle([60, 50, 180, 160], fill=(70, 130, 180))
    similar_after = before_img.resize((160, 120))  # Different dimensions, same scene
    different_after = Image.new("RGB", (200, 300), (220, 225, 230))
    draw_d = ImageDraw.Draw(different_after)
    draw_d.rectangle([20, 40, 180, 220], fill=(20, 30, 45))

    r_sim = cv_advisory_service.analyze_resolution_evidence(
        _encode(similar_after, "PNG"),
        _encode(before_img, "JPEG"),
    )
    assert r_sim["image_comparison_available"] is True
    assert r_sim["histogram_correlation"] >= 0.92
    assert r_sim["visual_difference_detected"] is False
    assert any("similar" in w.lower() for w in r_sim["advisory_warnings"])

    r_diff = cv_advisory_service.analyze_resolution_evidence(
        _encode(different_after, "PNG"),
        _encode(before_img, "JPEG"),
    )
    assert r_diff["image_comparison_available"] is True
    assert r_diff["visual_difference_detected"] is True
    assert r_diff["mean_abs_grayscale_diff"] > 12.0


def test_evidence_submission_integrates_cv_preserves_hash_reuse_and_survives_cv_error(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    before_bytes = _encode(_sharp_checkerboard((200, 150)), "JPEG")
    after_bytes = _encode(_solid_image((120, 130, 140), (180, 180)), "PNG")

    session = get_session_factory()()
    try:
        iss = _seed_issue(session, ref_code="JS-CBE-2026-950001")
        session.add(
            IssueAttachment(
                issue_id=iss.id,
                uploaded_by=uuid.UUID(DEMO_CITIZEN_ID),
                storage_bucket=get_settings().storage_bucket_private,
                storage_path=f"issues/{iss.id}/before.jpg",
                mime_type="image/jpeg",
                file_size_bytes=len(before_bytes),
                sha256_hash="f" * 64,
                exif_metadata={"exif_present": False},
                is_public_permitted=False,
            )
        )
        session.commit()
        iss_id = str(iss.id)
    finally:
        session.close()

    monkeypatch.setattr(storage_service, "upload_private_object", lambda *a, **k: None)
    monkeypatch.setattr(storage_service, "download_private_object", lambda *a, **k: before_bytes)

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")

    r1 = client.post(
        f"/api/v1/gov/issues/{iss_id}/evidence",
        headers=sup_hdr,
        files={"file": ("after.png", after_bytes, "image/png")},
        data={"work_summary": "Resurfaced patch with fresh cold-mix asphalt."},
    )
    assert r1.status_code == 201
    sig1 = r1.json()["cv_signals"]
    # Both hash-reuse fields AND CV advisory fields coexist
    assert sig1["before_evidence_hash_match"] is False
    assert sig1["previous_resolution_evidence_hash_match"] is False
    assert sig1["any_hash_reuse_detected"] is False
    assert sig1["cv_analysis_status"] == "completed"
    assert sig1["opencv_analyzed"] is True
    assert sig1["image_comparison_available"] is True
    assert "storage_path" not in r1.text and "storage_bucket" not in r1.text

    # Re-upload exact same bytes -> hash reuse flagged AND CV still completed
    r2 = client.post(
        f"/api/v1/gov/issues/{iss_id}/evidence",
        headers=sup_hdr,
        files={"file": ("after_dup.png", after_bytes, "image/png")},
        data={"work_summary": "Second upload with identical bytes for reuse test."},
    )
    assert r2.status_code == 201
    sig2 = r2.json()["cv_signals"]
    assert sig2["previous_resolution_evidence_hash_match"] is True
    assert sig2["any_hash_reuse_detected"] is True
    assert sig2["cv_analysis_status"] == "completed"

    # Evidence submission STILL succeeds when CV fails unexpectedly
    monkeypatch.setattr(
        cv_advisory_service,
        "analyze_resolution_evidence",
        lambda **kwargs: {
            "cv_analysis_status": "error",
            "image_sharpness_score": None,
            "advisory_warnings": ["Simulated CV outage"],
            "analysis_version": cv_advisory_service.ANALYSIS_VERSION,
            "advisory_statement": cv_advisory_service.ADVISORY_STATEMENT,
        },
    )
    r3 = client.post(
        f"/api/v1/gov/issues/{iss_id}/evidence",
        headers=sup_hdr,
        files={"file": ("after_cv_fail.png", after_bytes, "image/png")},
        data={"work_summary": "Submission survives optional CV outage."},
    )
    assert r3.status_code == 201
    sig3 = r3.json()["cv_signals"]
    assert sig3["cv_analysis_status"] == "error"
    assert sig3["opencv_analyzed"] is False
    assert sig3["previous_resolution_evidence_hash_match"] is True
