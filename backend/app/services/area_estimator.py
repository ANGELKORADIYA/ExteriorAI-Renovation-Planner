from __future__ import annotations

from statistics import median
from typing import Iterable

from shapely.geometry import Polygon
from shapely.ops import unary_union

from app.models.schemas import CalibrationSpec, ConfidenceLevel, DetectedRegion

OPENING_LABELS = {"window", "door", "gate"}
DEFAULT_DOOR_HEIGHT_FT = 7.0
DEFAULT_WINDOW_HEIGHT_FT = 4.0
DEFAULT_FLOOR_HEIGHT_FT = 10.0


def _to_pixel_polygon(region: DetectedRegion, width: int, height: int) -> Polygon | None:
    if len(region.polygon) < 3:
        return None
    pts = [(p.x * width, p.y * height) for p in region.polygon]
    poly = Polygon(pts)
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty or poly.area <= 1.0:
        return None
    return poly


def _bbox_dimensions_px(region: DetectedRegion, width: int, height: int) -> tuple[float, float]:
    xs = [p.x * width for p in region.polygon]
    ys = [p.y * height for p in region.polygon]
    if not xs or not ys:
        return 0.0, 0.0
    return max(xs) - min(xs), max(ys) - min(ys)


def derive_calibration(
    regions: list[DetectedRegion],
    width: int,
    height: int,
    estimated_floors: int = 1,
    existing_calibration: CalibrationSpec | None = None,
) -> CalibrationSpec:
    # Priority 1: explicit user reference measurement
    if existing_calibration and existing_calibration.mode == "user_reference":
        ref_region = next(
            (r for r in regions if r.id == existing_calibration.reference_region_id),
            None,
        )
        if ref_region and existing_calibration.reference_real_ft > 0.2:
            w_px, h_px = _bbox_dimensions_px(ref_region, width, height)
            ref_px = (
                w_px
                if existing_calibration.reference_dimension_type == "width"
                else h_px
            )
            if ref_px > 5.0:
                ppf = ref_px / existing_calibration.reference_real_ft
                return CalibrationSpec(
                    mode="user_reference",
                    reference_region_id=ref_region.id,
                    reference_dimension_type=existing_calibration.reference_dimension_type,
                    reference_real_ft=existing_calibration.reference_real_ft,
                    pixels_per_foot=round(ppf, 3),
                    confidence="high",
                    explanation=(
                        f"Calibrated using user measurement: {ref_region.display_name} "
                        f"{existing_calibration.reference_dimension_type} = "
                        f"{existing_calibration.reference_real_ft:.2f} ft "
                        f"({ppf:.1f} px/ft)."
                    ),
                )

    # Priority 2: standard architectural openings (doors first, then windows)
    door_ppfs: list[tuple[str, float]] = []
    window_ppfs: list[tuple[str, float]] = []

    for r in regions:
        _, h_px = _bbox_dimensions_px(r, width, height)
        if h_px < 12.0:
            continue
        if r.label == "door":
            door_ppfs.append((r.id, h_px / DEFAULT_DOOR_HEIGHT_FT))
        elif r.label == "window":
            window_ppfs.append((r.id, h_px / DEFAULT_WINDOW_HEIGHT_FT))

    if door_ppfs:
        med_ppf = median([v for _, v in door_ppfs])
        ref_id = door_ppfs[0][0]
        return CalibrationSpec(
            mode="auto_opening",
            reference_region_id=ref_id,
            reference_dimension_type="height",
            reference_real_ft=DEFAULT_DOOR_HEIGHT_FT,
            pixels_per_foot=round(med_ppf, 3),
            confidence="medium",
            explanation=(
                f"Auto-calibrated from detected entrance door assuming standard "
                f"{DEFAULT_DOOR_HEIGHT_FT:.1f} ft height ({med_ppf:.1f} px/ft)."
            ),
        )

    if window_ppfs:
        med_ppf = median([v for _, v in window_ppfs])
        ref_id = window_ppfs[0][0]
        return CalibrationSpec(
            mode="auto_opening",
            reference_region_id=ref_id,
            reference_dimension_type="height",
            reference_real_ft=DEFAULT_WINDOW_HEIGHT_FT,
            pixels_per_foot=round(med_ppf, 3),
            confidence="medium",
            explanation=(
                f"Auto-calibrated from {len(window_ppfs)} detected window(s) assuming "
                f"standard {DEFAULT_WINDOW_HEIGHT_FT:.1f} ft height ({med_ppf:.1f} px/ft)."
            ),
        )

    # Priority 3: building vertical span divided by estimated floor count
    structural_ys: list[float] = []
    for r in regions:
        if r.label in {"main_wall", "parapet_wall", "balcony", "pillar"}:
            structural_ys.extend([p.y * height for p in r.polygon])

    facade_height_px = (
        (max(structural_ys) - min(structural_ys))
        if structural_ys
        else height * 0.65
    )
    floors = max(1, min(estimated_floors, 5))
    est_real_height_ft = floors * DEFAULT_FLOOR_HEIGHT_FT
    ppf = max(5.0, facade_height_px / est_real_height_ft)
    return CalibrationSpec(
        mode="floor_count",
        reference_region_id=None,
        reference_dimension_type="height",
        reference_real_ft=est_real_height_ft,
        pixels_per_foot=round(ppf, 3),
        confidence="low",
        explanation=(
            f"Estimated from {floors}-floor building elevation (~{est_real_height_ft:.0f} ft "
            f"total height, {ppf:.1f} px/ft). Add one known measurement for High confidence."
        ),
    )


def compute_region_measurements(
    regions: Iterable[DetectedRegion],
    width: int,
    height: int,
    calibration: CalibrationSpec,
    pillar_wrap_overrides: dict[str, float] | None = None,
    facade_angle_deg: float = 0.0,
) -> list[DetectedRegion]:
    region_list = [r.model_copy(deep=True) for r in regions]
    ppf = max(1.0, calibration.pixels_per_foot)
    px2_per_sqft = ppf * ppf

    poly_map: dict[str, Polygon] = {}
    for r in region_list:
        poly = _to_pixel_polygon(r, width, height)
        if poly is not None:
            poly_map[r.id] = poly

    # Openings & architectural overlays subtracted from main walls so we never double-count
    cutout_polys = [
        poly_map[r.id]
        for r in region_list
        if r.label in OPENING_LABELS and r.id in poly_map
    ]
    pillar_polys = [
        poly_map[r.id]
        for r in region_list
        if r.label == "pillar" and r.id in poly_map
    ]
    wall_subtract_union = (
        unary_union(cutout_polys + pillar_polys)
        if (cutout_polys or pillar_polys)
        else None
    )

    # Confidence downgraded if extreme camera skew
    base_conf: ConfidenceLevel = calibration.confidence
    if abs(facade_angle_deg) > 32.0 and base_conf == "high":
        base_conf = "medium"
    elif abs(facade_angle_deg) > 35.0 and base_conf == "medium":
        base_conf = "low"

    for r in region_list:
        poly = poly_map.get(r.id)
        if poly is None:
            r.raw_pixel_area = 0.0
            r.net_pixel_area = 0.0
            r.estimated_sqft = 0.0
            r.estimated_linear_ft = 0.0
            r.measurement_confidence = "low"
            continue

        raw_px = float(poly.area)
        net_px = raw_px

        if r.label == "main_wall" and wall_subtract_union is not None:
            net_poly = poly.difference(wall_subtract_union)
            net_px = max(0.0, float(net_poly.area))

        w_px, h_px = _bbox_dimensions_px(r, width, height)
        tilt_factor = max(1.0, min(r.tilt_factor or 1.0, 1.82))

        wrap_factor = r.pillar_wrap_factor or 1.0
        if pillar_wrap_overrides and r.id in pillar_wrap_overrides:
            wrap_factor = pillar_wrap_overrides[r.id]
        elif r.label == "pillar" and wrap_factor == 1.0:
            # Default 2.5x visible-face wrap estimate for square/rectangular exterior columns
            wrap_factor = 2.5

        sqft = (net_px / px2_per_sqft) * tilt_factor * (wrap_factor if r.label == "pillar" else 1.0)
        linear_ft = (w_px / ppf) * tilt_factor

        r.raw_pixel_area = round(raw_px, 1)
        r.net_pixel_area = round(net_px, 1)
        r.tilt_factor = round(tilt_factor, 2)
        r.pillar_wrap_factor = round(wrap_factor, 2)
        r.estimated_sqft = round(max(0.0, sqft), 1)
        r.estimated_linear_ft = round(max(0.0, linear_ft), 1)
        r.measurement_confidence = base_conf

        if r.label == "main_wall" and raw_px > net_px * 1.02:
            deducted_sqft = (raw_px - net_px) / px2_per_sqft * tilt_factor
            r.notes = f"Subtracted ~{deducted_sqft:.1f} sq.ft of overlapping windows/doors/pillars."
        elif r.label == "pillar":
            r.notes = f"Includes {wrap_factor:.1f}× column wrap factor over visible front face."
        elif r.label in {"balcony", "parapet_wall"}:
            r.notes = f"Horizontal span ~{r.estimated_linear_ft:.1f} r.ft; surface ~{r.estimated_sqft:.1f} sq.ft."

    return region_list
