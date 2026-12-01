from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

RegionLabel = Literal[
    "main_wall",
    "window",
    "door",
    "balcony",
    "pillar",
    "parapet_wall",
    "gate",
    "roof_edge",
]

ConfidenceLevel = Literal["high", "medium", "low"]
CurrencyCode = Literal["INR", "USD"]


class Point2D(BaseModel):
    x: float  # normalized 0..1 relative to image width
    y: float  # normalized 0..1 relative to image height


class DetectedRegion(BaseModel):
    id: str
    label: RegionLabel
    display_name: str
    polygon: list[Point2D]
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)
    raw_pixel_area: float = 0.0
    net_pixel_area: float = 0.0
    estimated_sqft: float = 0.0
    estimated_linear_ft: float = 0.0
    tilt_factor: float = 1.0
    pillar_wrap_factor: float = 1.0
    measurement_confidence: ConfidenceLevel = "medium"
    notes: str = ""


class ValidationReport(BaseModel):
    usable: bool
    quality_score: int = Field(ge=0, le=100)
    is_building_exterior: bool = True
    warning_level: Literal["none", "caution", "rejected"] = "none"
    issues: list[str] = Field(default_factory=list)
    user_guidance: str = ""
    blur_score: float = 0.0
    brightness_mean: float = 128.0
    width: int = 0
    height: int = 0
    estimated_floors: int = 1
    facade_angle_deg: float = 0.0
    provider: str = "opencv+gemini"


class CalibrationSpec(BaseModel):
    mode: Literal["auto_opening", "user_reference", "floor_count"] = "auto_opening"
    reference_region_id: Optional[str] = None
    reference_dimension_type: Literal["height", "width"] = "height"
    reference_real_ft: float = 7.0
    pixels_per_foot: float = 30.0
    confidence: ConfidenceLevel = "medium"
    explanation: str = ""


class MaterialAssignment(BaseModel):
    region_id: str
    material_id: str
    custom_hex: Optional[str] = None
    pillar_wrap_factor: float = 1.0


class RateOverride(BaseModel):
    material_rate: Optional[float] = None
    labor_rate: Optional[float] = None
    prep_rate: Optional[float] = None
    wastage_pct: Optional[float] = None


class AnalyzeResponse(BaseModel):
    image_id: str
    image_width: int
    image_height: int
    image_data_url: str
    validation: ValidationReport
    regions: list[DetectedRegion]
    calibration: CalibrationSpec
    depth_preview_url: Optional[str] = None
    segmentation_provider: str


class EstimateRequest(BaseModel):
    image_width: int
    image_height: int
    regions: list[DetectedRegion]
    calibration: CalibrationSpec
    assignments: list[MaterialAssignment]
    currency: CurrencyCode = "INR"
    rate_overrides: dict[str, RateOverride] = Field(default_factory=dict)


class LineItemEstimate(BaseModel):
    region_id: str
    region_name: str
    region_label: RegionLabel
    material_id: str
    material_name: str
    category: str
    category_label: str
    base_area_sqft: float
    base_linear_ft: float
    wastage_pct: float
    effective_quantity: float
    quantity_unit: str
    pack_breakdown: Optional[str] = None
    primer_liters: Optional[float] = None
    posts_count: Optional[int] = None
    material_rate: float
    labor_rate: float
    prep_rate: float
    rate_unit: str
    material_cost: float
    labor_cost: float
    prep_cost: float
    total_cost: float
    formula_steps: list[str]
    advisory_note: str
    durability_years: str
    maintenance_level: str
    confidence: ConfidenceLevel


class CategorySummary(BaseModel):
    category: str
    category_label: str
    material_cost: float
    labor_cost: float
    prep_cost: float
    total_cost: float


class EstimateResponse(BaseModel):
    currency: CurrencyCode
    currency_symbol: str
    calibration: CalibrationSpec
    updated_regions: list[DetectedRegion]
    items: list[LineItemEstimate]
    category_summaries: list[CategorySummary]
    total_material_cost: float
    total_labor_cost: float
    total_prep_cost: float
    grand_total: float
    limitations: list[str]
