"""Strict image upload validation, SHA-256 hashing, and honest EXIF inspection.

Security Principles:
- Never trust filename extensions or client-supplied `Content-Type` headers alone.
- Decode actual bytes with Pillow, verify format matches extension and declared MIME,
  protect against decompression bombs, and hash the exact original uploaded bytes.
- Never fabricate missing EXIF metadata.
"""

from __future__ import annotations

import hashlib
import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image, UnidentifiedImageError

from app.core.errors import AppError

# Safe decompression-bomb and dimension limits for civic issue photos
MAX_IMAGE_PIXELS = 25_000_000  # ~25 megapixels
MAX_DIMENSION_PX = 8_000

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

ALLOWED_FORMATS: dict[str, dict[str, Any]] = {
    "JPEG": {
        "extensions": {".jpg", ".jpeg"},
        "mimes": {"image/jpeg", "image/jpg"},
        "canonical_mime": "image/jpeg",
        "canonical_ext": "jpg",
    },
    "PNG": {
        "extensions": {".png"},
        "mimes": {"image/png"},
        "canonical_mime": "image/png",
        "canonical_ext": "png",
    },
    "WEBP": {
        "extensions": {".webp"},
        "mimes": {"image/webp"},
        "canonical_mime": "image/webp",
        "canonical_ext": "webp",
    },
}

_ALL_ALLOWED_EXTS = set().union(*(cfg["extensions"] for cfg in ALLOWED_FORMATS.values()))
_ALL_ALLOWED_MIMES = set().union(*(cfg["mimes"] for cfg in ALLOWED_FORMATS.values()))
_EXIF_SAFE_TAGS = {"DateTimeOriginal", "DateTime", "Make", "Model", "Orientation", "Software"}


@dataclass(frozen=True)
class ValidatedImage:
    """Verified image bytes and extracted factual metadata."""

    content: bytes
    file_size_bytes: int
    canonical_mime: str
    canonical_ext: str
    decoded_format: str
    sha256_hash: str
    width_px: int
    height_px: int
    exif_metadata: dict[str, Any]
    quality_signals: dict[str, Any]


def _extract_safe_exif(img: Image.Image) -> dict[str, Any]:
    """Extract a small JSON-safe subset of EXIF metadata honestly."""
    try:
        exif = img.getexif()
    except Exception:
        return {"exif_present": False}

    if not exif:
        return {"exif_present": False}

    extracted: dict[str, Any] = {}
    has_gps = False
    for tag_id, value in exif.items():
        tag_name = ExifTags.TAGS.get(tag_id, "")
        if tag_name == "GPSInfo":
            has_gps = True
            continue
        if tag_name in _EXIF_SAFE_TAGS:
            if isinstance(value, (int, float, bool)):
                extracted[tag_name] = value
            elif isinstance(value, str):
                cleaned = value.replace("\x00", "").strip()
                if cleaned:
                    extracted[tag_name] = cleaned[:120]

    result: dict[str, Any] = {"exif_present": True, "gps_tag_present": has_gps}
    if extracted:
        result["fields"] = extracted
    return result


def validate_and_inspect_image(
    content: bytes,
    filename: str | None,
    declared_mime: str | None,
    max_upload_mb: int = 5,
) -> ValidatedImage:
    """Validate uploaded bytes as a safe JPEG/PNG/WebP image and return metadata."""
    max_bytes = max_upload_mb * 1024 * 1024
    size = len(content)

    if size == 0:
        raise AppError(
            code="EMPTY_FILE",
            message="Uploaded file is empty.",
            status_code=400,
        )
    if size > max_bytes:
        raise AppError(
            code="FILE_TOO_LARGE",
            message=f"Uploaded image exceeds the maximum allowed size of {max_upload_mb} MB.",
            status_code=413,
        )

    ext = Path(filename or "").suffix.lower()
    if ext not in _ALL_ALLOWED_EXTS:
        raise AppError(
            code="UNSUPPORTED_FILE_TYPE",
            message="Only JPEG, PNG, and WebP image files are allowed.",
            status_code=400,
        )

    mime = (declared_mime or "").split(";", 1)[0].strip().lower()
    if mime not in _ALL_ALLOWED_MIMES:
        raise AppError(
            code="UNSUPPORTED_FILE_TYPE",
            message="Declared MIME type must be image/jpeg, image/png, or image/webp.",
            status_code=400,
        )

    # Decode and verify actual image bytes (with strict decompression-bomb protection)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as probe:
                decoded_format = (probe.format or "").upper()
                probe.verify()

            with Image.open(BytesIO(content)) as img:
                exif_meta = _extract_safe_exif(img)
                width_px, height_px = img.size
                # Fully load pixel data to catch truncated or corrupted streams
                img.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise AppError(
            code="SUSPICIOUS_IMAGE",
            message="Image dimensions or pixel count exceed safe processing limits.",
            status_code=400,
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise AppError(
            code="INVALID_IMAGE",
            message="Uploaded file is corrupted or is not a valid image.",
            status_code=400,
        ) from exc

    if decoded_format not in ALLOWED_FORMATS:
        raise AppError(
            code="UNSUPPORTED_FILE_TYPE",
            message="Decoded image format is not supported. Allowed: JPEG, PNG, WebP.",
            status_code=400,
        )

    cfg = ALLOWED_FORMATS[decoded_format]
    if ext not in cfg["extensions"] or mime not in cfg["mimes"]:
        raise AppError(
            code="FILE_FORMAT_MISMATCH",
            message="File extension or MIME type does not match the actual image format.",
            status_code=400,
        )

    if width_px <= 0 or height_px <= 0 or width_px > MAX_DIMENSION_PX or height_px > MAX_DIMENSION_PX:
        raise AppError(
            code="INVALID_IMAGE_DIMENSIONS",
            message=f"Image dimensions must be between 1x1 and {MAX_DIMENSION_PX}x{MAX_DIMENSION_PX} pixels.",
            status_code=400,
        )

    sha256_hash = hashlib.sha256(content).hexdigest()
    aspect_ratio = round(width_px / height_px, 3)

    return ValidatedImage(
        content=content,
        file_size_bytes=size,
        canonical_mime=cfg["canonical_mime"],
        canonical_ext=cfg["canonical_ext"],
        decoded_format=decoded_format,
        sha256_hash=sha256_hash,
        width_px=width_px,
        height_px=height_px,
        exif_metadata=exif_meta,
        quality_signals={
            "format_verified": True,
            "decoded_format": decoded_format,
            "aspect_ratio": aspect_ratio,
            "analysis_stage": "day5_basic_validation",
            "note": "Basic upload validation only; photo metadata does not prove issue reality.",
        },
    )
