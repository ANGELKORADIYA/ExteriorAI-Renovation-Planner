export type RegionLabel =
  | "main_wall"
  | "window"
  | "door"
  | "balcony"
  | "pillar"
  | "parapet_wall"
  | "gate"
  | "roof_edge";

export type ConfidenceLevel = "high" | "medium" | "low";
export type CurrencyCode = "INR" | "USD";

export interface Point2D {
  x: number;
  y: number;
}

export interface DetectedRegion {
  id: string;
  label: RegionLabel;
  display_name: string;
  polygon: Point2D[];
  confidence: number;
  raw_pixel_area: number;
  net_pixel_area: number;
  estimated_sqft: number;
  estimated_linear_ft: number;
  tilt_factor: number;
  pillar_wrap_factor: number;
  measurement_confidence: ConfidenceLevel;
  notes: string;
}

export interface ValidationReport {
  usable: boolean;
  quality_score: number;
  is_building_exterior: boolean;
  warning_level: "none" | "caution" | "rejected";
  issues: string[];
  user_guidance: string;
  blur_score: number;
  brightness_mean: number;
  width: number;
  height: number;
  estimated_floors: number;
  facade_angle_deg: number;
  provider: string;
}

export interface CalibrationSpec {
  mode: "auto_opening" | "user_reference" | "floor_count";
  reference_region_id?: string | null;
  reference_dimension_type: "height" | "width";
  reference_real_ft: number;
  pixels_per_foot: number;
  confidence: ConfidenceLevel;
  explanation: string;
}

export interface MaterialItem {
  id: string;
  category: string;
  category_label: string;
  name: string;
  tier: "economy" | "standard" | "premium";
  suitable_regions: RegionLabel[];
  hex_color: string;
  pattern_type: string;
  finish: string;
  unit: string;
  area_unit: string;
  coverage_sqft_per_unit: number;
  coats: number;
  primer_coverage_sqft_per_l?: number | null;
  wastage_pct: number;
  pack_sizes?: number[] | null;
  piece_area_sqft?: number | null;
  rate_unit: "sq.ft" | "r.ft";
  material_rate_inr: number;
  labor_rate_inr: number;
  prep_rate_inr: number;
  material_rate_usd: number;
  labor_rate_usd: number;
  prep_rate_usd: number;
  durability_years: string;
  maintenance_level: string;
  advisory_note: string;
}

export interface MaterialAssignment {
  region_id: string;
  material_id: string;
  custom_hex?: string | null;
  pillar_wrap_factor: number;
}

export interface RateOverride {
  material_rate?: number;
  labor_rate?: number;
  prep_rate?: number;
  wastage_pct?: number;
}

export interface AnalyzeResponse {
  image_id: string;
  image_width: number;
  image_height: number;
  image_data_url: string;
  validation: ValidationReport;
  regions: DetectedRegion[];
  calibration: CalibrationSpec;
  depth_preview_url?: string | null;
  segmentation_provider: string;
}

export interface LineItemEstimate {
  region_id: string;
  region_name: string;
  region_label: RegionLabel;
  material_id: string;
  material_name: string;
  category: string;
  category_label: string;
  base_area_sqft: number;
  base_linear_ft: number;
  wastage_pct: number;
  effective_quantity: number;
  quantity_unit: string;
  pack_breakdown?: string | null;
  primer_liters?: number | null;
  posts_count?: number | null;
  material_rate: number;
  labor_rate: number;
  prep_rate: number;
  rate_unit: string;
  material_cost: number;
  labor_cost: number;
  prep_cost: number;
  total_cost: number;
  formula_steps: string[];
  advisory_note: string;
  durability_years: string;
  maintenance_level: string;
  confidence: ConfidenceLevel;
}

export interface CategorySummary {
  category: string;
  category_label: string;
  material_cost: number;
  labor_cost: number;
  prep_cost: number;
  total_cost: number;
}

export interface EstimateResponse {
  currency: CurrencyCode;
  currency_symbol: string;
  calibration: CalibrationSpec;
  updated_regions: DetectedRegion[];
  items: LineItemEstimate[];
  category_summaries: CategorySummary[];
  total_material_cost: number;
  total_labor_cost: number;
  total_prep_cost: number;
  grand_total: number;
  limitations: string[];
}

export interface DesignVariant {
  id: string;
  name: string;
  assignments: MaterialAssignment[];
  preview_url: string | null;
  render_mode: "tier1" | "tier2";
  render_provider?: string;
}

export interface SavedProjectPayload {
  project_id?: string;
  title: string;
  image_id: string;
  image_width: number;
  image_height: number;
  image_data_url: string;
  validation: ValidationReport;
  regions: DetectedRegion[];
  calibration: CalibrationSpec;
  depth_preview_url?: string | null;
  variants: DesignVariant[];
  active_variant_id: string;
  currency: CurrencyCode;
  rate_overrides: Record<string, RateOverride>;
}

export const REGION_META: Record<
  RegionLabel,
  { label: string; color: string; renoReady: boolean }
> = {
  main_wall: { label: "Main Wall", color: "#f97316", renoReady: true },
  parapet_wall: { label: "Parapet Wall", color: "#eab308", renoReady: true },
  balcony: { label: "Balcony / Railing", color: "#06b6d4", renoReady: true },
  pillar: { label: "Pillar / Column", color: "#a855f7", renoReady: true },
  gate: { label: "Gate / Compound", color: "#10b981", renoReady: true },
  roof_edge: { label: "Roof Edge / Fascia", color: "#ec4899", renoReady: true },
  window: { label: "Window (Cutout)", color: "#3b82f6", renoReady: false },
  door: { label: "Door (Scale Anchor)", color: "#8b5cf6", renoReady: false },
};
