from app.models.schemas import (
    CalibrationSpec,
    DetectedRegion,
    MaterialAssignment,
    Point2D,
    RateOverride,
)
from app.services.cost_calculator import build_estimate


def _rect(x1: float, y1: float, x2: float, y2: float) -> list[Point2D]:
    return [
        Point2D(x=x1, y=y1),
        Point2D(x=x2, y=y1),
        Point2D(x=x2, y=y2),
        Point2D(x=x1, y=y2),
    ]


def test_cutout_subtraction_and_door_calibration():
    # 1000x800 house canvas; door height = 0.25*800 = 200px => 7ft => ~28.57 px/ft
    regions = [
        DetectedRegion(
            id="wall_1",
            label="main_wall",
            display_name="Front Main Wall",
            polygon=_rect(0.1, 0.2, 0.9, 0.8),
        ),
        DetectedRegion(
            id="door_1",
            label="door",
            display_name="Main Door",
            polygon=_rect(0.45, 0.55, 0.55, 0.8),
        ),
        DetectedRegion(
            id="win_1",
            label="window",
            display_name="Left Window",
            polygon=_rect(0.2, 0.4, 0.35, 0.55),
        ),
        DetectedRegion(
            id="balcony_1",
            label="balcony",
            display_name="Upper Balcony Railing",
            polygon=_rect(0.2, 0.2, 0.8, 0.28),
        ),
    ]

    est = build_estimate(
        image_width=1000,
        image_height=800,
        regions=regions,
        calibration=CalibrationSpec(mode="auto_opening"),
        assignments=[
            MaterialAssignment(region_id="wall_1", material_id="paint_std_terracotta"),
            MaterialAssignment(region_id="balcony_1", material_id="glass_std_clear"),
        ],
        currency="INR",
    )

    assert est.calibration.mode == "auto_opening"
    assert abs(est.calibration.pixels_per_foot - 28.571) < 0.1

    wall_item = next(i for i in est.items if i.region_id == "wall_1")
    # Gross wall = 800*480 = 384000 px^2; door = 100*200 = 20000; win = 150*120 = 18000 => net = 346000 px^2
    expected_sqft = 346000.0 / (est.calibration.pixels_per_foot ** 2)
    assert abs(wall_item.base_area_sqft - expected_sqft) < 0.5
    assert wall_item.effective_quantity > 0
    assert wall_item.primer_liters and wall_item.primer_liters > 0
    assert wall_item.pack_breakdown

    railing_item = next(i for i in est.items if i.region_id == "balcony_1")
    # Width = 0.6 * 1000 = 600px => ~21 r.ft
    assert abs(railing_item.base_linear_ft - 21.0) < 0.2
    assert railing_item.posts_count and railing_item.posts_count >= 6
    assert est.grand_total == round(
        est.total_material_cost + est.total_labor_cost + est.total_prep_cost, 2
    )


def test_user_calibration_and_rate_override():
    regions = [
        DetectedRegion(
            id="wall_1",
            label="main_wall",
            display_name="Front Wall",
            polygon=_rect(0.1, 0.2, 0.9, 0.8),
        )
    ]
    est = build_estimate(
        image_width=1000,
        image_height=800,
        regions=regions,
        calibration=CalibrationSpec(
            mode="user_reference",
            reference_region_id="wall_1",
            reference_dimension_type="width",
            reference_real_ft=40.0,
        ),
        assignments=[MaterialAssignment(region_id="wall_1", material_id="stone_std_slate")],
        currency="USD",
        rate_overrides={
            "wall_1": RateOverride(material_rate=10.0, labor_rate=5.0, prep_rate=0.0, wastage_pct=10.0)
        },
    )

    assert est.calibration.confidence == "high"
    # 800px / 40ft = 20 px/ft; height = 480px = 24ft => area = 40*24 = 960 sq.ft
    assert abs(est.items[0].base_area_sqft - 960.0) < 0.5
    # Effective qty with 10% wastage = 1056 sq.ft => mat cost 10560 + labor 4800 = 15360
    assert abs(est.items[0].effective_quantity - 1056.0) < 0.5
    assert abs(est.grand_total - 15360.0) < 1.0
