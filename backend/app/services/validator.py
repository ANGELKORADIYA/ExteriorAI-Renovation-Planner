from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import ValidationReport


def run_cv_quality_checks(image_bgr: np.ndarray) -> ValidationReport:
    height, width = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)

    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness_mean = float(np.mean(gray))
    contrast_std = float(np.std(gray))

    issues: list[str] = []
    score = 100
    usable = True
    warning_level = "none"

    if min(width, height) < 400:
        issues.append(f"Image resolution is very low ({width}×{height}px). Upload at least 800×600px.")
        score -= 55
        usable = False
        warning_level = "rejected"
    elif min(width, height) < 600:
        issues.append(f"Moderate resolution ({width}×{height}px); fine details like railings may soften.")
        score -= 15

    if blur_score < 28.0:
        issues.append(f"Severe motion blur or out-of-focus shot (sharpness {blur_score:.1f}).")
        score -= 50
        usable = False
        warning_level = "rejected"
    elif blur_score < 65.0:
        issues.append(f"Image is slightly soft (sharpness {blur_score:.1f}); sharp daylight shots work best.")
        score -= 12

    if brightness_mean < 32.0:
        issues.append("Photo is too dark (night or heavy backlight). Exterior surfaces cannot be reliably mapped.")
        score -= 50
        usable = False
        warning_level = "rejected"
    elif brightness_mean > 235.0:
        issues.append("Photo is heavily overexposed/washed out.")
        score -= 45
        usable = False
        warning_level = "rejected"
    elif brightness_mean < 58.0 or brightness_mean > 215.0:
        issues.append("Uneven exposure detected; shaded walls may need manual region tweaking.")
        score -= 12

    if contrast_std < 18.0:
        issues.append("Very low contrast image (possible fog, lens smudge, or blank wall close-up).")
        score -= 35
        if score < 50:
            usable = False
            warning_level = "rejected"

    score = max(0, min(100, score))
    if usable and issues and warning_level == "none":
        warning_level = "caution"

    if not usable:
        guidance = (
            "Please upload a clearer, well-lit daylight photo taken from across the street "
            "showing the full front exterior of the house."
        )
    elif issues:
        guidance = (
            "Photo is usable with minor cautions. Review the auto-detected wall/window regions "
            "in Step 2 and adjust any shaded edges before costing."
        )
    else:
        guidance = "Clear exterior photo detected. Ready for facade mapping."

    return ValidationReport(
        usable=usable,
        quality_score=score,
        is_building_exterior=True,
        warning_level=warning_level,  # type: ignore[arg-type]
        issues=issues,
        user_guidance=guidance,
        blur_score=round(blur_score, 1),
        brightness_mean=round(brightness_mean, 1),
        width=width,
        height=height,
        estimated_floors=1,
        facade_angle_deg=0.0,
        provider="opencv",
    )
