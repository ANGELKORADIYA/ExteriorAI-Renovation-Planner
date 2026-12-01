# How Estimation Works & System Limitations

> Companion documentation for the **AI-Based Exterior House Renovation & Cost Estimation System** prototype.

---

## 1. System Architecture & Pipeline Overview

1. **Image Validation (Stage 1 & 2):**
   - Uploaded exterior photos are compressed client-side to max `1600px` and validated deterministically with OpenCV (minimum resolution `>= 400px`, Laplacian blur variance, exposure/luminance range, contrast).
   - If `GEMINI_API_KEY` is configured, `gemini-3.8-flash` (with `gemini-3.5-flash-lite` fallback) performs semantic verification (`is_building_exterior`, occlusion estimate, story count, camera skew angle) and provides actionable retake guidance when photos are unusable.

2. **Exterior Structure Identification & Human-in-the-Loop Adjustment:**
   - **Primary Path:** Gemini Flash detects labeled bounding boxes across 8 standardized exterior classes (`main_wall`, `window`, `door`, `balcony`, `pillar`, `parapet_wall`, `gate`, `roof_edge`), and **SAM 2.1 Tiny** (`facebook/sam2.1-hiera-tiny`) refines each box into a pixel-accurate polygon on CPU (`~1s`).
   - **Offline / Quota Fallback:** `nvidia/segformer-b1-finetuned-ade-512-512` segments architectural regions locally on CPU (`~0.4s`).
   - **User Refinement:** Every detected polygon can be inspected, relabeled, vertex-adjusted, deleted, or augmented via **Smart Click-to-Segment** (`/api/segment-point`) or manual polygon drawing in the interactive canvas.

3. **Two-Tier Renovation Visualization:**
   - **Tier 1 (Instant Geometry-Locked Preview):** Uses CIELAB luminance-preserving color transfer for exterior paints and physically scaled seamless procedural architectural textures (`stone_strip`, `brick_tile`, `wood_louver`, `acp_panel`, `concrete_grain`, `glass_tint`, `metal_bars`) shaded by the original facade's daylight luminance map.
   - **Tier 2 (Photorealistic AI Visualization):** Uses **Cloudflare Workers AI** (`@cf/black-forest-labs/flux-2-klein-4b` / `9b`) via `multipart/form-data` REST API, then **composites AI textures strictly inside the user's verified region masks** with OpenCV so windows, doors, rooflines, and sky never drift. Automatically falls back to Tier 1 if external quotas are reached.

---

## 2. How Surface Area, Quantities, and Costs Are Calculated

### A. Single-Image Scale Calibration Priority Chain
Because a standard 2D photograph lacks absolute metric depth, the estimator establishes a `pixels_per_foot` ratio using three prioritized strategies:
1. **Priority 1 — User Calibration Anchor (`High Confidence`):** The user selects any region (e.g., front gate, door, or wall span) and enters one known real-world width or height in feet. All regions recalculate immediately.
2. **Priority 2 — Detected Architectural Opening Anchor (`Medium Confidence`):** Uses standard residential priors—`7.0 ft` height for detected entrance doors, or median `4.0 ft` height across detected windows.
3. **Priority 3 — Elevation Floor-Count Fallback (`Low Confidence`):** Divides vertical facade pixel span by `estimated_floors × 10.0 ft`.

### B. Perspective Compensation & Net Cutout Math
- **Monocular Depth Tilt Factor:** `Depth-Anything-V2-Small-hf` runs on CPU (`~0.6s`) to compute a relative depth gradient across each wall/balcony polygon, estimating a bounded foreshortening factor $k_{\text{tilt}} \in [1.0, 1.35]$ so angled walls are not severely undercounted.
- **Net Wall Area (Opening Subtraction):** Using `Shapely`, overlapping `window`, `door`, `gate`, and `pillar` polygons are subtracted from `main_wall` polygons:
  $$\text{Net Area} = \frac{\text{Area}_{\text{px}}(\text{Wall} \setminus \bigcup \text{Openings})}{\text{px\_per\_ft}^2} \times k_{\text{tilt}}$$
- **Pillars / Columns:** Visible front-face area is multiplied by an adjustable **Wrap Factor** (default `2.5×`, toggleable between `1.0×` front-only, `3.0×` 3-side cladding, and `3.8×` 4-side wrap).
- **Railings (Balcony / Parapet):** Measured in **running linear feet (`r.ft`)** along the horizontal span rather than square footage.

### C. Deterministic Material Quantity & Cost Formulas
All Bill of Quantities (BOQ) and cost math runs deterministically—never via LLM generation:
- **Paint:** $\text{Effective Area} = \text{Net Area} \times (1 + \text{Wastage\%})$; $\text{Liters} = \text{Effective Area} / \text{Coverage}_{\text{sq.ft/L}}$; auto-grouped into `20L / 10L / 4L / 1L` packs plus separate `1-coat` exterior primer liters.
- **Tiles & Exterior Panels:** $\text{Pieces} = \lceil \frac{\text{Net Area} \times (1 + \text{Wastage\%})}{\text{Piece Area}_{\text{sq.ft}}} \rceil$.
- **Stone Cladding & Texture Finish:** Computed in `sq.ft` (`12%` cutting wastage) or `kg` (`25 kg` bags, `8%` wastage).
- **Glass & Metal Railings:** Computed in `r.ft` (`5%` fabrication wastage) plus estimated vertical support posts (`ceil(span / 4 ft) + 1`).
- **Total Cost Per Item:** $(\text{Effective Basis} \times \text{Material Rate}) + (\text{Base Measure} \times \text{Labor Rate}) + (\text{Base Measure} \times \text{Surface Prep Rate})$. Every rate and wastage % is directly editable in the UI.

---

## 3. Known Limitations of the System

1. **Single-View Visibility Only:** A single front photo cannot observe side walls, rear elevations, roof terrace floors, or recessed soffits. Those areas must be estimated via additional views or manual additions.
2. **Monocular Scale Uncertainty (±10–25% Uncalibrated):** Without at least one user-entered calibration measurement, scale relies on assumed door/window/floor heights. Custom oversized doors or wide-angle lens distortion will skew uncalibrated areas.
3. **2D-to-3D Pillar & Balcony Simplification:** Cylindrical columns, deep cantilevered balconies, and stepped architectural cornices have hidden return faces approximated via configurable multipliers rather than full 3D mesh reconstruction.
4. **No Structural / Substrate Diagnostics:** The platform assumes sound plaster and masonry; it does not detect structural cracks, damp seepage, rebar corrosion, electrical shifting, or scaffolding complexity on multi-story plots.
5. **Advisory Pricing & Lighting Fidelity:** Default material and labor rates represent configurable regional baselines (INR / USD) excluding local taxes, delivery, and contractor overhead. AI-generated visuals approximate daylight appearance—always inspect physical shade cards and stone samples on site before ordering materials.
