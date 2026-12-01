from __future__ import annotations

import math
from typing import Any

from app.models.schemas import (
    CalibrationSpec,
    CategorySummary,
    CurrencyCode,
    DetectedRegion,
    EstimateResponse,
    LineItemEstimate,
    MaterialAssignment,
    RateOverride,
)
from app.services.area_estimator import compute_region_measurements, derive_calibration
from app.services.catalog_service import get_material_by_id, load_catalog

SYSTEM_LIMITATIONS = [
    "Single-view visibility: Measurements cover only exterior surfaces visible in the uploaded photo; side, rear, and recessed return walls are excluded unless manually added.",
    "Monocular scale estimation: Without a user-supplied reference dimension, areas typically carry ±10–25% variance due to camera focal length, perspective skew, and non-standard door/window sizes.",
    "Advisory costing only: Material & labor prices reflect configurable baseline market averages and exclude structural repairs, scaffolding extremes, plumbing/electrical shifting, and municipal taxes.",
    "Visual preview fidelity: AI-rendered textures approximate daylight appearance; physical shade cards and stone samples should be verified under natural site lighting prior to procurement.",
]


def _format_paint_packs(liters_needed: float, pack_sizes: list[int] | None) -> str:
    if not pack_sizes or liters_needed <= 0:
        return f"{math.ceil(liters_needed)} L"
    remaining = math.ceil(liters_needed)
    packs: list[str] = []
    for size in sorted(pack_sizes, reverse=True):
        count = remaining // size
        if count > 0:
            packs.append(f"{count}×{size}L")
            remaining -= count * size
    if remaining > 0:
        smallest = min(pack_sizes)
        packs.append(f"1×{smallest}L")
    return " + ".join(packs)


def build_estimate(
    image_width: int,
    image_height: int,
    regions: list[DetectedRegion],
    calibration: CalibrationSpec,
    assignments: list[MaterialAssignment],
    currency: CurrencyCode = "INR",
    rate_overrides: dict[str, RateOverride] | None = None,
) -> EstimateResponse:
    catalog = load_catalog()
    currency_symbol = catalog["currency_defaults"][currency]["symbol"]
    overrides = rate_overrides or {}

    calibrated = derive_calibration(
        regions=regions,
        width=image_width,
        height=image_height,
        existing_calibration=calibration,
    )
    pillar_wraps = {
        a.region_id: a.pillar_wrap_factor
        for a in assignments
        if a.pillar_wrap_factor and a.pillar_wrap_factor != 1.0
    }
    updated_regions = compute_region_measurements(
        regions=regions,
        width=image_width,
        height=image_height,
        calibration=calibrated,
        pillar_wrap_overrides=pillar_wraps,
    )
    region_by_id = {r.id: r for r in updated_regions}

    items: list[LineItemEstimate] = []
    cat_totals: dict[str, dict[str, Any]] = {}

    for assign in assignments:
        region = region_by_id.get(assign.region_id)
        mat = get_material_by_id(assign.material_id)
        if not region or not mat:
            continue

        override = overrides.get(assign.region_id) or overrides.get(assign.material_id)
        rate_suffix = "inr" if currency == "INR" else "usd"
        mat_rate = (
            override.material_rate
            if override and override.material_rate is not None
            else float(mat[f"material_rate_{rate_suffix}"])
        )
        lab_rate = (
            override.labor_rate
            if override and override.labor_rate is not None
            else float(mat[f"labor_rate_{rate_suffix}"])
        )
        prep_rate = (
            override.prep_rate
            if override and override.prep_rate is not None
            else float(mat[f"prep_rate_{rate_suffix}"])
        )
        wastage_pct = (
            override.wastage_pct
            if override and override.wastage_pct is not None
            else float(mat["wastage_pct"])
        )

        is_linear_railing = mat["rate_unit"] == "r.ft"
        base_area = region.estimated_sqft
        base_linear = region.estimated_linear_ft
        billing_basis = base_linear if is_linear_railing else base_area
        effective_basis = billing_basis * (1.0 + wastage_pct / 100.0)

        formula_steps: list[str] = []
        pack_breakdown: str | None = None
        primer_liters: float | None = None
        posts_count: int | None = None

        if mat["category"] == "paint":
            coverage = float(mat["coverage_sqft_per_unit"])
            coats = int(mat.get("coats") or 2)
            # Catalog coverage represents finished multi-coat coverage per liter
            eff_qty = round(effective_basis / coverage, 1)
            primer_cov = float(mat.get("primer_coverage_sqft_per_l") or 100.0)
            primer_liters = round(effective_basis / primer_cov, 1)
            pack_breakdown = _format_paint_packs(eff_qty, mat.get("pack_sizes"))
            formula_steps = [
                f"Net surface area: {base_area:.1f} sq.ft (scale: {calibrated.pixels_per_foot:.1f} px/ft, tilt ×{region.tilt_factor:.2f})",
                f"With {wastage_pct:.0f}% wastage: {base_area:.1f} × {1 + wastage_pct/100:.2f} = {effective_basis:.1f} sq.ft",
                f"Finish paint ({coats} coats @ {coverage:.0f} sq.ft/L): {effective_basis:.1f} / {coverage:.0f} = {eff_qty:.1f} L ({pack_breakdown})",
                f"Exterior primer (1 coat @ {primer_cov:.0f} sq.ft/L): {primer_liters:.1f} L",
            ]
        elif mat["category"] in {"tiles", "panels"}:
            piece_area = float(mat.get("piece_area_sqft") or mat["coverage_sqft_per_unit"])
            pieces = math.ceil(effective_basis / piece_area) if effective_basis > 0 else 0
            eff_qty = float(pieces)
            formula_steps = [
                f"Net cladding area: {base_area:.1f} sq.ft",
                f"With {wastage_pct:.0f}% cutting/breakage wastage: {effective_basis:.1f} sq.ft",
                f"Unit area: {piece_area:.1f} sq.ft/{mat['unit']} → ceil({effective_basis:.1f} / {piece_area:.1f}) = {pieces} {mat['unit']}",
            ]
        elif mat["category"] == "texture_finish":
            cov = float(mat["coverage_sqft_per_unit"])
            eff_qty = round(effective_basis / cov, 1)
            pack_breakdown = f"{math.ceil(eff_qty / 25.0)}×25kg bags" if eff_qty > 0 else "0"
            formula_steps = [
                f"Net wall area: {base_area:.1f} sq.ft",
                f"With {wastage_pct:.0f}% wastage: {effective_basis:.1f} sq.ft",
                f"Material ({cov:.1f} sq.ft/kg): {effective_basis:.1f} / {cov:.1f} = {eff_qty:.1f} kg ({pack_breakdown})",
            ]
        elif is_linear_railing:
            eff_qty = round(effective_basis, 1)
            posts_count = (math.ceil(base_linear / 4.0) + 1) if base_linear > 0 else 0
            formula_steps = [
                f"Measured horizontal railing span: {base_linear:.1f} r.ft",
                f"With {wastage_pct:.0f}% fabrication wastage: {eff_qty:.1f} r.ft",
                f"Estimated vertical support posts (~4 ft spacing): {posts_count} posts",
            ]
        else:
            # Stone cladding or direct sq.ft material
            eff_qty = round(effective_basis, 1)
            formula_steps = [
                f"Net cladding area: {base_area:.1f} sq.ft",
                f"With {wastage_pct:.0f}% cutting wastage: {base_area:.1f} × {1 + wastage_pct/100:.2f} = {eff_qty:.1f} sq.ft",
            ]

        mat_cost = round(effective_basis * mat_rate, 2)
        lab_cost = round(billing_basis * lab_rate, 2)
        prep_cost = round(billing_basis * prep_rate, 2)
        total_cost = round(mat_cost + lab_cost + prep_cost, 2)

        formula_steps.append(
            f"Cost: ({effective_basis:.1f}×{currency_symbol}{mat_rate:.2f} mat) + "
            f"({billing_basis:.1f}×{currency_symbol}{lab_rate:.2f} labor) + "
            f"({billing_basis:.1f}×{currency_symbol}{prep_rate:.2f} prep) = {currency_symbol}{total_cost:,.2f}"
        )

        items.append(
            LineItemEstimate(
                region_id=region.id,
                region_name=region.display_name,
                region_label=region.label,
                material_id=mat["id"],
                material_name=mat["name"],
                category=mat["category"],
                category_label=mat["category_label"],
                base_area_sqft=base_area,
                base_linear_ft=base_linear,
                wastage_pct=wastage_pct,
                effective_quantity=eff_qty,
                quantity_unit=mat["unit"],
                pack_breakdown=pack_breakdown,
                primer_liters=primer_liters,
                posts_count=posts_count,
                material_rate=mat_rate,
                labor_rate=lab_rate,
                prep_rate=prep_rate,
                rate_unit=mat["rate_unit"],
                material_cost=mat_cost,
                labor_cost=lab_cost,
                prep_cost=prep_cost,
                total_cost=total_cost,
                formula_steps=formula_steps,
                advisory_note=mat["advisory_note"],
                durability_years=mat["durability_years"],
                maintenance_level=mat["maintenance_level"],
                confidence=region.measurement_confidence,
            )
        )

        bucket = cat_totals.setdefault(
            mat["category"],
            {
                "category": mat["category"],
                "category_label": mat["category_label"],
                "material_cost": 0.0,
                "labor_cost": 0.0,
                "prep_cost": 0.0,
                "total_cost": 0.0,
            },
        )
        bucket["material_cost"] += mat_cost
        bucket["labor_cost"] += lab_cost
        bucket["prep_cost"] += prep_cost
        bucket["total_cost"] += total_cost

    category_summaries = [
        CategorySummary(
            category=v["category"],
            category_label=v["category_label"],
            material_cost=round(v["material_cost"], 2),
            labor_cost=round(v["labor_cost"], 2),
            prep_cost=round(v["prep_cost"], 2),
            total_cost=round(v["total_cost"], 2),
        )
        for v in cat_totals.values()
    ]

    total_mat = round(sum(i.material_cost for i in items), 2)
    total_lab = round(sum(i.labor_cost for i in items), 2)
    total_prep = round(sum(i.prep_cost for i in items), 2)
    grand = round(total_mat + total_lab + total_prep, 2)

    return EstimateResponse(
        currency=currency,
        currency_symbol=currency_symbol,
        calibration=calibrated,
        updated_regions=updated_regions,
        items=items,
        category_summaries=category_summaries,
        total_material_cost=total_mat,
        total_labor_cost=total_lab,
        total_prep_cost=total_prep,
        grand_total=grand,
        limitations=SYSTEM_LIMITATIONS,
    )
