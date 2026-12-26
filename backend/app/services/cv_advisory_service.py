"""OpenCV-based advisory image quality & comparison service (Day 9 Task 3).

Strict Positioning:
- Computer-vision analysis provides preliminary technical signals ONLY.
- It cannot establish that the reported repair or resolution work was genuinely
  completed. All findings require independent human verification.
- Never raises uncaught exceptions to crash optional analysis inside evidence upload;
  returns a structured `unavailable` / `error` status instead.
- Never logs raw image bytes, private storage paths, signed URLs, or credentials.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger("janasetu.cv_advisory")

ANALYSIS_VERSION = "cv_advisory_v1"

ADVISORY_STATEMENT = (
    "Computer-vision analysis provides preliminary technical signals only. "
    "It cannot establish that the reported repair or resolution work was genuinely "
    "completed. All findings require independent human verification."
)

# Defensive limits aligned with file_validation.py (5 MB, 25 MP, max 8000 px)
MAX_DECODE_BYTES = 5 * 1024 * 1024
MAX_DIMENSION_PX = 8_000
MAX_ANALYSIS_SIDE_PX = 1_024
COMPARE_SIZE_PX = (256, 256)

# Transparent advisory thresholds (heuristic — never proof of repair/fraud)
BLUR_LAPLACIAN_THRESHOLD = 80.0
UNDEREXPOSED_LUMINANCE_THRESHOLD = 45.0
OVEREXPOSED_LUMINANCE_THRESHOLD = 215.0
LOW_CONTRAST_STD_THRESHOLD = 15.0
BLANK_STD_THRESHOLD = 3.0
SIMILAR_HISTOGRAM_THRESHOLD = 0.92
VISUAL_DIFF_MEAN_THRESHOLD = 12.0


def _unavailable_result(status: str, warning: str) -> dict[str, Any]:
    return {
        "cv_analysis_status": status,
        "image_sharpness_score": None,
        "blur_advisory": "unavailable",
        "mean_luminance": None,
        "brightness_advisory": "unavailable",
        "contrast_std": None,
        "low_contrast_detected": None,
        "blank_image_suspected": None,
        "image_comparison_available": False,
        "histogram_correlation": None,
        "mean_abs_grayscale_diff": None,
        "visual_difference_detected": None,
        "advisory_warnings": [warning],
        "analysis_version": ANALYSIS_VERSION,
        "advisory_statement": ADVISORY_STATEMENT,
    }


def _import_cv():
    """Import cv2 and numpy lazily so unavailable environments fail gracefully."""
    import cv2  # type: ignore[import-not-found]
    import numpy as np  # type: ignore[import-not-found]

    return cv2, np


def _decode_bgr_image(cv2, np, image_bytes: bytes):
    """Safely decode raw bytes into a BGR ndarray with size & dimension guards."""
    if not image_bytes or len(image_bytes) > MAX_DECODE_BYTES:
        return None
    buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    if buffer.size == 0:
        return None
    img = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        return None
    height, width = img.shape[:2]
    if height <= 0 or width <= 0 or height > MAX_DIMENSION_PX or width > MAX_DIMENSION_PX:
        return None
    return img


def _resize_max_side(cv2, img, max_side: int = MAX_ANALYSIS_SIDE_PX):
    """Downscale large photos for predictable CPU/RAM usage during analysis."""
    height, width = img.shape[:2]
    longest = max(height, width)
    if longest <= max_side:
        return img
    scale = max_side / float(longest)
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)


def compute_sharpness(cv2, gray) -> tuple[float, str]:
    """Compute Laplacian variance as a preliminary blur/sharpness indicator."""
    variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    score = round(variance, 2)
    advisory = "possibly_blurry" if score < BLUR_LAPLACIAN_THRESHOLD else "clear"
    return score, advisory


def compute_brightness_and_contrast(gray) -> tuple[float, str, float, bool, bool]:
    """Compute mean luminance, brightness band, contrast std, and blank/low-contrast flags."""
    mean_lum = round(float(gray.mean()), 2)
    contrast_std = round(float(gray.std()), 2)

    if mean_lum < UNDEREXPOSED_LUMINANCE_THRESHOLD:
        brightness = "possibly_underexposed"
    elif mean_lum > OVEREXPOSED_LUMINANCE_THRESHOLD:
        brightness = "possibly_overexposed"
    else:
        brightness = "balanced"

    blank_suspected = contrast_std < BLANK_STD_THRESHOLD
    low_contrast = contrast_std < LOW_CONTRAST_STD_THRESHOLD
    return mean_lum, brightness, contrast_std, low_contrast, blank_suspected


def compare_before_and_after(
    cv2,
    before_gray,
    after_gray,
) -> tuple[float, float, bool]:
    """Compare resized grayscale histograms and mean absolute pixel difference."""
    before_resized = cv2.resize(before_gray, COMPARE_SIZE_PX, interpolation=cv2.INTER_AREA)
    after_resized = cv2.resize(after_gray, COMPARE_SIZE_PX, interpolation=cv2.INTER_AREA)

    hist_before = cv2.calcHist([before_resized], [0], None, [64], [0, 256])
    hist_after = cv2.calcHist([after_resized], [0], None, [64], [0, 256])
    cv2.normalize(hist_before, hist_before)
    cv2.normalize(hist_after, hist_after)

    corr_raw = float(cv2.compareHist(hist_before, hist_after, cv2.HISTCMP_CORREL))
    # Guard against NaN/inf on flat constant histograms
    if corr_raw != corr_raw or corr_raw in (float("inf"), float("-inf")):
        corr = 1.0 if float(before_resized.mean()) == float(after_resized.mean()) else 0.0
    else:
        corr = max(-1.0, min(1.0, corr_raw))

    diff = cv2.absdiff(before_resized, after_resized)
    mean_diff = float(diff.mean())
    visual_diff = mean_diff >= VISUAL_DIFF_MEAN_THRESHOLD

    return round(corr, 4), round(mean_diff, 2), visual_diff


def analyze_resolution_evidence(
    after_image_bytes: bytes,
    before_image_bytes: Optional[bytes] = None,
) -> dict[str, Any]:
    """Run safe, advisory-only OpenCV analysis on resolution evidence bytes.

    Optionally compares against an authorized same-issue `before_image_bytes` buffer.
    Never throws on CV/decode failure — returns an honest `unavailable` or `error` dict.
    """
    try:
        cv2, np = _import_cv()
    except Exception as exc:
        logger.warning("OpenCV library unavailable (%s)", type(exc).__name__)
        return _unavailable_result(
            "unavailable",
            "OpenCV library is unavailable in this environment; manual inspection required.",
        )

    try:
        after_bgr = _decode_bgr_image(cv2, np, after_image_bytes)
        if after_bgr is None:
            return _unavailable_result(
                "decode_failed",
                "Could not decode image buffer for OpenCV advisory analysis.",
            )

        after_scaled = _resize_max_side(cv2, after_bgr)
        after_gray = cv2.cvtColor(after_scaled, cv2.COLOR_BGR2GRAY)

        sharpness_score, blur_advisory = compute_sharpness(cv2, after_gray)
        mean_lum, brightness_advisory, contrast_std, low_contrast, blank_suspected = (
            compute_brightness_and_contrast(after_gray)
        )

        warnings: list[str] = []
        if blank_suspected:
            warnings.append("Image appears nearly blank or single-color; inspect manually.")
        elif low_contrast:
            warnings.append("Image has very low contrast and may lack clear visual detail.")
        if blur_advisory == "possibly_blurry":
            warnings.append("Image may be blurry based on Laplacian variance; verify clarity manually.")
        if brightness_advisory == "possibly_underexposed":
            warnings.append("Image appears dark / possibly underexposed.")
        elif brightness_advisory == "possibly_overexposed":
            warnings.append("Image appears very bright / possibly overexposed.")

        comparison_available = False
        hist_corr: Optional[float] = None
        mean_abs_diff: Optional[float] = None
        visual_diff_detected: Optional[bool] = None

        if before_image_bytes:
            before_bgr = _decode_bgr_image(cv2, np, before_image_bytes)
            if before_bgr is None:
                warnings.append("Optional before-image could not be decoded for comparison.")
            else:
                before_scaled = _resize_max_side(cv2, before_bgr)
                before_gray = cv2.cvtColor(before_scaled, cv2.COLOR_BGR2GRAY)
                hist_corr, mean_abs_diff, visual_diff_detected = compare_before_and_after(
                    cv2, before_gray, after_gray
                )
                comparison_available = True
                if hist_corr >= SIMILAR_HISTOGRAM_THRESHOLD and not visual_diff_detected:
                    warnings.append(
                        "Before and after images appear visually very similar; please inspect closely."
                    )

        return {
            "cv_analysis_status": "completed",
            "image_sharpness_score": sharpness_score,
            "blur_advisory": blur_advisory,
            "mean_luminance": mean_lum,
            "brightness_advisory": brightness_advisory,
            "contrast_std": contrast_std,
            "low_contrast_detected": low_contrast,
            "blank_image_suspected": blank_suspected,
            "image_comparison_available": comparison_available,
            "histogram_correlation": hist_corr,
            "mean_abs_grayscale_diff": mean_abs_diff,
            "visual_difference_detected": visual_diff_detected,
            "advisory_warnings": warnings,
            "analysis_version": ANALYSIS_VERSION,
            "advisory_statement": ADVISORY_STATEMENT,
        }
    except MemoryError:
        logger.warning("OpenCV advisory analysis encountered MemoryError")
        return _unavailable_result(
            "error",
            "Image analysis skipped due to memory constraints; manual inspection required.",
        )
    except Exception as exc:
        logger.warning("OpenCV advisory analysis failed (%s)", type(exc).__name__)
        return _unavailable_result(
            "error",
            "Automated OpenCV advisory analysis could not be completed; manual inspection required.",
        )
