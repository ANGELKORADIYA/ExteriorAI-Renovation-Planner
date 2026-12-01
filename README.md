# AI-Based Exterior House Renovation & Cost Estimation System — Research & Architecture Plan

> **Status:** Planning Complete — Ready for Execution  
> **Chosen Execution Plan:** See [PLAN.md](file:///a:/Coding/E2M%20Assesment/PLAN.md) for the locked-in **$0/month (Zero-Cost Hosting) "Best-of-Best" Architecture**, fallback chains, API contracts, and 48-hour execution schedule.  
> **Purpose of This File:** Documents our end-goal breakdown and all component-by-component technical options evaluated before selecting the zero-cost stack.

---

## Source Context & Constraints

This exploration is based on the two assessment brief files in this workspace:
- [AI-Based Exterior House Renovation & Cost Estimation System.docx](file:///a:/Coding/E2M%20Assesment/AI-Based%20Exterior%20House%20Renovation%20&%20Cost%20Estimation%20System.docx) — Problem statement, functional/non-functional requirements, assumptions, constraints, and expected deliverables.
- [Next Step_ Assessment Task for the role of Associate AI Engineer at E2M.eml](file:///a:/Coding/E2M%20Assesment/Next%20Step_%20Assessment%20Task%20for%20the%20role%20of%20Associate%20AI%20Engineer%20at%20E2M.eml) — Assessment instructions for the Associate AI Engineer role.

### Hard Constraints to Keep in Mind While Evaluating Options
1. **48-Hour Delivery Window:** Must yield a working, live-hosted prototype within 48 hours of receiving the task.
2. **Public Live Link:** Must be hosted online and usable on standard internet connections by non-technical users.
3. **Visual Input Only:** No CAD/architectural drawings, LiDAR hardware, or specialized measuring tools can be required.
4. **Low-Rise Residential Exterior Focus:** Independent houses, bungalows, or small apartments; exterior only (no interior or structural engineering).
5. **Advisory Transparency:** Cost estimates are advisory, not legally binding, and deliverables explicitly require documentation explaining **how estimation works** and **system limitations**.

---

## 1. Understanding the End Goal

Homeowners planning exterior renovations currently get stuck on three connected gaps:
1. **Visualization Gap:** They cannot realistically preview materials (stone cladding, texture paint, tiles, glass/metal railings, panels) on *their actual house* rather than generic brochures.
2. **Material Selection Confusion:** They do not know which material fits which structural zone, or how materials differ in maintenance and durability.
3. **Cost Uncertainty:** Contractor quotes rely on opaque area approximations, arbitrary wastage, and unclear labor pricing.

### What the End System Must Accomplish
Act as an interactive **pre-construction planning assistant** that takes a user from a raw house photo to a contractor-ready renovation brief:

```
Exterior Photo Upload
   └─▶ Quality & Usability Gatekeeper (reject/guide unusable photos)
         └─▶ Exterior Structure Mapping (walls, windows, balconies, pillars, parapets, gate, roof edges)
               └─▶ User Region Review & Adjustment (correct/add/relabel masks)
                     ├─▶ Material Assignment & Photorealistic Redesign (preserve geometry + switch designs)
                     └─▶ Approximate Surface Area & Dimension Estimation (sq.ft / linear ft)
                           └─▶ Material Quantity + Wastage Calculation
                                 └─▶ Itemized Material + Labor Cost Breakdown (with live editable rates)
                                       └─▶ Downloadable Contractor Discussion Report + Project Save/Re-Edit
```

### The Core Engineering Tension
No single AI model solves this end-to-end reliably:
- **Generative AI alone** can repaint or re-clad a house, but it cannot accurately measure square footage or compute deterministic wastage/labor math, and naive prompts often warp windows or rooflines.
- **Computer Vision & Geometry alone** can segment regions and estimate approximate dimensions, while **Deterministic Engineering Formulas** guarantee transparent, auditable quantities and costs.
- **Key Architectural Insight:** We must cleanly separate **Visual Intelligence** (validation, segmentation, material rendering, depth/scale clues) from **Deterministic Calculation** (net area math, coverage/wastage formulas, unit rate tables) and provide a **Human-in-the-Loop UI** where users can adjust detected masks, optionally calibrate scale, and tweak material rates.

---

## 2. Rough Problem-Solving Roadmap (Phased Approach)

Rather than jumping straight into code, we break the project into 5 sequential phases:

```mermaid
flowchart LR
    S1["Step 1 (Current): Component Research & Options Matrix"] --> S2["Step 2: Quick Spikes & Stack Selection"]
    S2 --> S3["Step 3: Core AI/CV & Cost Engine Prototype"]
    S3 --> S4["Step 4: Interactive UI & Report Workflow"]
    S4 --> S5["Step 5: Live Deployment & Limitations Docs"]
```

- **Step 1 — Research & Option Discovery *(Current Phase)*:**  
  Decompose the system into all functional and infrastructure parts. For each part, identify multiple solution approaches, examine how each option handles edge cases, and evaluate build speed, accuracy, cost, and reliability.
- **Step 2 — Technical Spikes & Decision Lock:**  
  Test the top 2–3 shortlisted segmentation, material rendering, and area-estimation options against 3–5 real residential house photos (front view, angled 3/4 view, multi-story, shadowed/occluded facade) to benchmark real quality and latency before building the app.
- **Step 3 — Core Pipeline & Deterministic Engine:**  
  Implement the chosen validation, segmentation, material rendering, scale/area math, wastage formulas, and cost calculator as clean, testable modules.
- **Step 4 — Interactive Web Workflow:**  
  Build the non-technical user interface: guided upload, interactive mask review/correction canvas, multi-design preview & before/after comparison, editable rate breakdown, save/re-edit state, and PDF report export.
- **Step 5 — Hosting, Hardening & Documentation:**  
  Deploy publicly, ensure async handling of AI latency, verify concurrency, and write clear documentation detailing estimation assumptions and system limits.

---

## 3. Step 1 Research: Component-by-Component Solution Options

Below is the breakdown of every required system component, the real-world edge cases it faces, and the candidate options for handling each one.

---

### Component 1: Media Upload & Image Usability Validation (Req 5.1)

**What needs to be solved:**  
Accept exterior house images, verify the image contains a usable exterior view, reject extremely low-quality or invalid inputs (blurry, pitch-dark, blown-out exposure, non-house images, heavily blocked view), and provide clear, actionable guidance to help a non-technical user retake/upload a better photo.

#### Options Examined

| Option | How It Works & How to Handle Edge Cases | Pros | Cons | 48h Prototype Fit |
| :--- | :--- | :--- | :--- | :--- |
| **1A. Classical CV Pixel Heuristics** | Run deterministic checks with OpenCV/Pillow: minimum resolution (e.g., `>= 800x600`), blur via **Laplacian variance**, brightness/clipping via **luminance histograms**, and basic aspect ratio checks. | Ultra-fast (<100ms), zero API cost, deterministic thresholds, works offline/client-side. | Cannot tell if the crisp, well-lit photo is actually a *car*, *living room*, or *brick wall close-up* instead of a house exterior. | Good as **Stage 1 pre-filter**, weak alone. |
| **1B. Multimodal VLM Gatekeeper** | Send resized thumbnail to a fast Vision-Language Model (e.g., Gemini Flash / GPT-4o-mini) with a strict JSON schema: `{ is_exterior_building, view_angle, occlusion_level, blur_or_lighting_issue, usable, user_guidance }`. | Understands semantics ("this is an interior kitchen", "a tree blocks 70% of the facade", "angle is too steep — step back and shoot straight-on"). | Adds ~1–2s latency and small API cost per upload; needs strict JSON output parsing and fallback if API stalls. | **High** — gives non-technical users genuinely helpful guidance. |
| **1C. Two-Stage Hybrid (CV Pre-Check + VLM Semantic Check)** | **Stage 1 (instant):** Validate file type, size, min resolution, extreme blur/darkness locally before calling paid APIs. **Stage 2:** VLM verifies exterior building visibility, framing, and generates friendly retake instructions (plus extracts metadata like story count & view angle for downstream area estimation!). | Best UX and cost control: rejects garbage immediately, uses VLM once to both validate *and* pre-extract architectural context for Component 4. | Slightly more orchestration than a single check. | **Strongest candidate** for speed + UX quality. |

**How to handle edge cases across options:**
- Downscale oversized smartphone images (e.g., 12MP+) to a standard working resolution (e.g., max 1536px or 2048px long edge) on upload while keeping aspect ratio, avoiding slow uploads on standard internet.
- If a user uploads a partially occluded or angled photo (moderate tree branch or oblique view), **warn rather than hard-block**, noting that area estimates will have lower confidence.

---

### Component 2: Exterior Structure Identification & Editable Region Mapping (Req 5.2)

**What needs to be solved:**  
Identify major building components — specifically **main walls, windows, balconies, pillars/columns, parapet walls, gate areas, and roof edges** — convert them into a mapped representation, and allow the user to **review and adjust/correct regions**.

> **Key Domain Challenge:** Standard pretrained semantic segmentation datasets (like ADE20K or Cityscapes) distinguish generic `building`, `wall`, `window`, `door`, and `roof`, but usually **fail to separate** architectural sub-parts critical for renovation costing — such as *main wall vs. parapet wall vs. pillar vs. balcony* or *compound gate area*.

#### Options Examined

| Option | How It Works & How to Handle Edge Cases | Pros | Cons | 48h Prototype Fit |
| :--- | :--- | :--- | :--- | :--- |
| **2A. Pretrained Semantic Segmentation (`SegFormer` / `Mask2Former` on ADE20K)** | Run a fixed-class model (e.g., SegFormer-B5 ADE20K) to get pixel masks for `wall`, `windowpane`, `door`, `roof`, `fence`, `column`, then apply geometric heuristics (e.g., top wall strip near roof = parapet) to infer missing labels. | Fast, predictable per-class masks without bounding box overlap issues; easy via HuggingFace Transformers. | Does not natively distinguish *balcony*, *parapet wall*, *gate area*, or *texture zones*; heuristics break on asymmetrical modern homes. | Medium — needs heavy heuristic patching. |
| **2B. Open-Vocabulary Detection + Segmentation (`Grounded SAM 2` / `Florence-2` + `SAM 2` or `SAM 3`)** | **Pipeline:** Prompt an open-vocabulary detector (`Florence-2` / `Grounding DINO`) with custom architectural phrases (`"exterior wall"`, `"window"`, `"balcony"`, `"pillar"`, `"parapet wall"`, `"front gate"`, `"roof edge"`) to get boxes, then feed boxes to `SAM 2` for crisp pixel masks — **or** use **SAM 3** (Promptable Concept Segmentation) directly with text prompts + visual exemplars. Can be hosted via Roboflow / Fal.ai / Replicate / Modal. | Handles exact target classes (`parapet wall`, `gate`, `balcony`) zero-shot; SAM masks hug window edges and columns cleanly; SAM 2/3 can also support click-to-add/remove points in the UI! | Multi-stage chaining (`Grounding -> SAM`) can miss tiny/overlapping elements or produce overlapping masks (e.g., window overlapping wall mask); needs mask subtraction post-processing (`wall_net = wall - windows - doors - pillars`). | **Very High** — best balance of architectural vocabulary and crisp edges. |
| **2C. Multimodal VLM Detection (`Gemini` Spatial Detection / Polygon Masks) + Optional SAM** | Query Gemini with structured Pydantic output requesting normalized `[ymin, xmin, ymax, xmax]` boxes or polygon segmentation coordinates for each of the 7 target categories. Optionally pass Gemini's bounding boxes into SAM 2 for pixel-tight boundaries. | Strong architectural reasoning (a VLM understands what a *parapet wall* or *balcony* is in Indian/global residential homes far better than generic detectors); single API call if using boxes/polygons directly. | VLM-only polygons can be coarser around intricate edges/railings than SAM pixel masks; pairing VLM boxes -> SAM 2 fixes edge precision at the cost of a second call. | **High** — especially strong as the semantic labeler feeding SAM. |
| **2D. Interactive Human-in-the-Loop Canvas *(Mandatory Companion Layer)*** | Render AI-detected masks as **editable vector polygons or mask layers** on an interactive HTML5 canvas (`Konva.js` / `Fabric.js`) or click-prompted SAM editor: users can click a region to **relabel** it (e.g., wall → parapet), **drag vertices / brush** to adjust borders, **delete** false detections, or **draw/click-to-segment** missed regions. | Directly satisfies Req 5.2 (*"review the detected regions; adjust or correct areas if necessary"*); acts as a safety net whenever auto-detection isn't 100% accurate. | Adds frontend UI complexity (polygon/brush state management, undo/redo, sync with area calculator). | **Essential** — even simple box/polygon editing massively improves reliability. |

**How to handle overlapping masks & post-processing (critical regardless of option):**
- Enforce a **layer hierarchy**: `Main Wall` is a base surface; `Windows`, `Doors`, `Pillars`, `Balconies`, and `Gates` subtract from or sit above `Main Wall` so area math never double-counts a window as paintable wall!
- Convert pixel masks into lightweight **simplified vector polygons** (e.g., Douglas-Peucker simplification via OpenCV `approxPolyDP`) so the browser can render and edit them smoothly without shipping giant raw bitmasks on every interaction.

---

### Component 3: Material Catalog & Renovation Visualization (Req 5.3 & 5.4)

**What needs to be solved:**  
Provide a catalog of materials (**Paint, Stone Cladding, Tiles, Texture Finish, Glass Railing, Metal Railing, Panels**), allow applying different materials to different parts of the house, preview multiple combinations, switch between designs, and generate a realistic redesigned house image that **preserves the original building structure** with realistic lighting/shadows and before/after comparison.

#### Options Examined

| Option | How It Works & How to Handle Edge Cases | Pros | Cons | 48h Prototype Fit |
| :--- | :--- | :--- | :--- | :--- |
| **3A. Instruction-Based Structural Image Editing APIs (`FLUX.2` / `Flux Kontext` / `Gemini Image Editing` / `Nano Banana` via API)** | Pass the original house image (optionally overlaid with color-coded region guides or cropped/annotated instructions) + a structured prompt compiled from the user's region-material selections (e.g., *"Replace only the main exterior walls with warm beige travertine stone cladding, change the balcony railing to frameless tempered glass with brushed steel handrail; preserve exact window frames, roofline, pillars, sky, and surroundings."*). | State-of-the-art photorealism, natural global sun lighting/shadows, handles structural replacements (like turning concrete parapet/bars into **glass/metal railings**) cleanly, zero GPU hosting needed. | Without strict region masks or careful prompting, models can occasionally drift minor window Mullions or apply a material to an unintended adjacent wall; API latency is ~5–15s per render (cannot do 60fps real-time slider dragging). | **Very High** for 48h photorealistic generation. |
| **3B. Mask-Guided Diffusion Inpainting + ControlNet (`FLUX.1-Fill` / `SDXL Inpaint` + `ControlNet Depth/Canny` + `IP-Adapter`)** | Feed the exact binary mask from Component 2 (merged per selected material zone) into an inpainting pipeline conditioned on Canny/Depth edges of the original house + an IP-Adapter texture swatch of the chosen stone/tile/panel. | Strict pixel-level confinement: unmasked regions (sky, driveway, windows, neighbor trees) remain 100% untouched; texture swatches ground the visual appearance to the real catalog item. | Complex multi-model ComfyUI/Diffusers orchestration; tiling/scale of stone/tiles can look stretched across masks if depth isn't calibrated; requires multi-pass calls if applying 4 different materials simultaneously or a composite pass; needs GPU inference (`Fal.ai` / `Replicate` / `Modal`). | **Medium-High** — very controllable, slightly heavier engineering for 48h. |
| **3C. Deterministic Homography Texture Overlay + Relighting (OpenCV / WebGL Shader)** | Extract perspective homography from wall polygons, warp seamless PBR/material tile textures (`stone`, `tiles`, `panels`) onto each zone, extract original shading/luminance map from the photo, and composite using multiply/luminance-preserving blend modes (plus HSV/Lab color transfer for **paint**). | **Instant (<200ms)**, 100% geometry preservation, 0% hallucination, true-to-scale tile/stone repeat, zero per-render AI cost! | Looks flat/synthetic on curved objects or 3D replacements like **glass/metal railings**; hard to handle perspective depth discontinuities and occlusions cleanly without manual 4-corner plane definition. | **High for instant Paint/Color preview**, weak alone for Railings/3D Cladding. |
| **3D. Two-Tier Hybrid Rendering *(Recommended Exploration)*** | **Tier 1 (Instant Interactive Preview):** Use fast browser/Canvas/OpenCV luminance-preserving color & texture overlays as the user experiments with paint colors and region assignments in real time. **Tier 2 (Photorealistic AI Render):** When the user clicks *"Generate Realistic Visualization"*, run an AI editing/inpainting pass (`FLUX.2` / `Flux Kontext` / `Gemini Image Edit` / `FLUX-Fill`) locked by the user's verified region map so shadows, reflections on glass railings, and stone depth look realistic. | Combines instant responsiveness on standard internet with photorealistic AI quality for final comparison & contractor report; avoids wasting GPU credits on exploratory clicks. | Two rendering paths to maintain; need visual consistency between Tier 1 swatch colors and Tier 2 AI prompt/reference swatch. | **Strongest architectural pattern** — balances UX speed & realism. |

**How to handle multi-design switching & comparison:**
- Store each generated design variant (combination of `{region_id -> material_id}` + rendered output URL + timestamp) as a **Design Preset/Version** under the project, enabling instant side-by-side cards and an interactive **Before/After Drag Slider**.
- To avoid "double sun" and structural drift in AI renders: include **explicit preservation prompts**, **depth/edge conditioning or mask grounding**, and **material texture descriptions** (finish, pattern scale, color hex, grout/joint style).

---

### Component 4: Single-Image Surface Area & Dimension Estimation (Req 5.5)

**What needs to be solved:**  
Estimate approximate areas (**wall surface area, balcony surfaces, pillar surfaces, cladding area**) and linear lengths (**railing length**) from a single photo without architectural drawings or measuring hardware, accurate enough for advisory costing.

> **Key Geometry Reality:** A single 2D photo has **unknown focal length, camera distance, and lens scale**. Pixel counts alone are meaningless without a real-world scale anchor and some handling of perspective foreshortening.

#### Options Examined

| Option | How It Works & How to Handle Edge Cases | Pros | Cons | 48h Prototype Fit |
| :--- | :--- | :--- | :--- | :--- |
| **4A. Reference-Object Scale Calibration (Architectural Priors)** | Use standard residential dimensions detected in Component 2 as automatic scale anchors: e.g., **standard main door height = 7.0 ft** (width = 3.0 ft), **standard window height = 4.0 ft**, or **single residential floor height = 10.0 ft**. Compute `pixels_per_foot`, convert each net region mask (`pixel_area / px_per_ft²`), and let the user **optionally input one known dimension** (e.g., *"My main gate is 10 ft wide"* or *"Wall height is 11 ft"*) to snap all estimates to true scale. | Transparent, explainable math; zero heavy 3D failures; handles user override cleanly as mentioned in Req 5.5 (*"reference assumptions... user input (optional measurements)"*). | Assumes facade is roughly front-facing; underestimates areas of walls receding sharply at an angle (foreshortening); fails if no standard door/window is visible (fallback to VLM/user floor-height input). | **Very High** — simple, auditable, matches brief assumptions directly. |
| **4B. Monocular Depth + Perspective Plane Correction (`Depth Anything V2/V3` + Homography / Normals)** | Run `Depth Anything V2` (or `V3`) on the house photo to obtain a dense relative depth map; compute surface normals/depth gradients per segmented wall plane to estimate tilt angle $\theta$ relative to the camera, then adjust projected 2D area by $1 / \cos(\theta)$ (or rectify plane corners via planar homography), scaled using a reference anchor (Option 4A). | Handles 3/4 angled house photos much better than flat 2D pixel counting; visually cool to show depth/plane awareness; reduces severe foreshortening undercounts. | Monocular depth models output **relative** depth (still require a real-world scale anchor); noisy depth boundaries or sky/tree artifacts can distort surface normals unless heavily smoothed/ransac-fitted per wall plane. | **High** (as a correction layer on top of 4A, provided plane fitting is clamped safely e.g. $\cos(\theta) \ge 0.5$). |
| **4C. VLM Architectural Proportion Reasoning + Deterministic Polygon Math** | Ask a VLM (with visual annotations on the detected regions) to estimate structural context: `{ floor_count, facade_viewing_angle_deg, estimated_reference_object_dims, pillar_shape_rectangular_or_cylindrical }`, then feed those calibrated priors into deterministic Python geometry calculations (net polygon area minus openings, railing span along horizontal width, pillar wrap-around multiplier e.g. `2x` or `π` factor for visible vs hidden faces). | Works even when a standard front door is hidden behind a compound wall or gate; handles multi-face pillar assumptions (`front face` vs `3-side/4-side wrap`) intelligently. | VLM distance/dimension guesses are approximate heuristics unless anchored by user input; must clearly show assumptions to the user. | **High** — great fallback/enhancement when doors/windows aren't cleanly isolated. |

**Specific Calculation Rules to Handle Per Element:**
- **Net Paint / Cladding Wall Area:** $\text{Gross Wall Area} - \sum (\text{Windows} + \text{Doors/Gates overlapping that wall})$.
- **Pillars / Columns:** A 2D photo sees 1–2 faces of a column. Needs an explicit assumption toggle (e.g., *Front-facing cladding only* vs *Full 4-sided wrap `× 3.2`–`4.0` multiplier*), clearly documented!
- **Railings (Balcony / Parapet):** Measured primarily in **running linear feet (r.ft)** along the horizontal top/bottom bounding edge of the railing mask, plus standard height (default `3.0–3.5 ft`) if converted to `sq.ft` for glass panels.
- **Hidden/Side Walls:** Single front-elevation photos only measure visible surfaces — must explicitly flag *"Visible front elevation only; add side/rear wall area if applicable"* or allow uploading additional views / manual extra area entry.

---

### Component 5: Material Quantity Calculation Engine (Req 5.6)

**What needs to be solved:**  
Convert estimated surface areas/lengths into actionable construction quantities including **coverage rates, multiple coats, unit pack sizes, and wastage percentages** (e.g., paint liters, tile count, stone cladding sq.ft, railing running feet).

#### Options Examined

| Option | How It Works & How to Handle Edge Cases | Pros | Cons | 48h Prototype Fit |
| :--- | :--- | :--- | :--- | :--- |
| **5A. Deterministic Parametric Formula Engine (Catalog JSON/DB)** | Each material defines strict parameters: `unit` (`L`, `sq.ft`, `pieces`, `r.ft`), `coverage_per_unit`, `coats` (e.g., 1 primer + 2 finish coats for exterior paint), `wastage_pct` (e.g., 5% paint, 10% tiles/stone cutting), and `pack_size` (e.g., 20L bucket, box of 6 tiles). Formulas run deterministically in code and output step-by-step math strings. | **100% accurate arithmetic**, reproducible, auditable ("explain how estimation works"), zero LLM math hallucinations. | Requires curating realistic domain constants (exterior emulsion ~55–65 sq.ft/L for 2 coats, tile dimensions `2x1 ft` / `2x2 ft`, stone wastage ~10–15%). | **Mandatory core** — never let an LLM do raw BOQ arithmetic. |
| **5B. Pure LLM Quantity Calculation** | Prompt an LLM with detected areas and selected materials and ask it to output quantities. | Flexible for unusual material descriptions. | Prone to inconsistent formulas, unit mix-ups (`sq.m` vs `sq.ft`), and silent math errors across runs. | **Reject for calculation** (too unreliable). |
| **5C. Deterministic Math Engine + AI Material Advisory Layer** | **Engine (5A)** computes all numbers deterministically. **AI Layer** (grounded on the catalog & house context) addresses **Core Problem 2B** (*Material Selection Confusion*): explains *why* a material fits a zone (e.g., weatherproofing, UV resistance, dust/rain maintenance, durability lifespan). | Solves both accurate BOQ math *and* homeowner confusion over maintenance/durability/suitability without risking calculation bugs. | Slight extra prompt/catalog curation needed for advisory blurbs. | **Best overall approach**. |

---

### Component 6: Cost Estimation & Interactive Rate Management (Req 5.7)

**What needs to be solved:**  
Calculate **material cost, labor cost, total cost per category, and grand total** using predefined rates, and allow users to **modify material rates** (and ideally labor/wastage) and see recalculated totals immediately.

#### Options Examined

| Option | How It Works & How to Handle Edge Cases | Pros | Cons | 48h Prototype Fit |
| :--- | :--- | :--- | :--- | :--- |
| **6A. Parametric Rate Matrix + Reactive Recalculation** | Store baseline material unit rate, labor rate (per `sq.ft` or `r.ft`), and optional surface-prep/scaffolding rate per category in a structured pricing table. Expose editable inputs in the UI; changing any rate recalculates category subtotals and grand total instantly client-side (synced to backend project state). | Instant UI feedback (0ms latency), fully transparent line items (`Material + Labor + Prep`), directly satisfies user rate modification requirement. | Baseline prices vary widely by city/country (must clearly label currency & baseline region, e.g., INR/sq.ft or USD/sq.ft, and encourage rate customization). | **Essential** — clean, fast, transparent. |
| **6B. Quality Tier Presets (Economy / Standard / Premium) + Custom Override** | Pair the editable table with one-click preset tiers (e.g., Economy Weatherproof Paint vs Premium Elastomeric Paint; Ceramic vs Natural Slate Cladding) that auto-fill realistic material + labor defaults while keeping every field editable. | Helps non-technical homeowners explore budget scenarios quickly without knowing market prices from scratch. | Requires curating 3 tiers of realistic rates per material. | **High value, low effort**. |
| **6C. Dynamic Web Scraping / Live Supplier Price APIs** | Query live e-commerce/contractor sites for current material prices. | Theoretically localized real-time pricing. | Fragile scrapers, missing regional labor rates, SKU mismatch, slow latency, high maintenance risk inside 48h. | **Avoid for prototype** (use configurable catalog instead). |

---

### Component 7: Report Generation, Multi-Design Switching & Persistence (Req 5.3, 5.8, 6)

**What needs to be solved:**  
Produce a downloadable contractor-discussion report (original image, redesigned image, selected materials, quantity calculations, cost breakdown), support switching/comparing multiple designs, and allow saving & re-editing projects for multiple concurrent users.

#### Options Examined — Report Generation

| Option | How It Works | Pros | Cons | 48h Fit |
| :--- | :--- | :--- | :--- | :--- |
| **7A. Server-Side HTML/CSS → PDF (`WeasyPrint` / `Playwright`)** | Render a clean print-styled HTML report template populated with project JSON + images and convert to PDF on the backend. | Crisp vector tables, exact page breaks, consistent look across devices/browsers. | Playwright adds headless browser memory overhead on small free-tier containers; WeasyPrint needs GTK/Pango OS libs on Windows/Linux Docker images. | Medium (Watch container size/dependencies). |
| **7B. Pure Python PDF (`ReportLab` / `FPDF2`)** | Programmatically construct PDF layout, tables, and embedded images in Python. | Lightweight, zero browser binary, runs cleanly in any Python container. | Layout styling (headers, flex grids, nice image side-by-side cards) is slower to code than HTML/CSS. | Good if backend is Python. |
| **7C. Client-Side PDF (`@react-pdf/renderer` / `jsPDF` + `autoTable` / Print-to-PDF view)** | Generate PDF directly in the user's browser from current project state + redesigned image URLs, plus provide a dedicated `/report` printable view and JSON/CSV BOQ download. | **Zero backend CPU/memory load**, instant download even with multiple users, works offline once state is loaded, reflects live rate edits immediately! | Need to handle CORS headers properly on remote AI images so browser canvas/PDF can embed them cleanly (proxy/base64 solve this). | **Very High** for 48h scalability & speed. |

#### Options Examined — Project Save, Re-Edit & Multi-User Persistence

| Option | How It Works | Pros | Cons | 48h Fit |
| :--- | :--- | :--- | :--- | :--- |
| **7D. Browser `localStorage` / `IndexedDB` + Shareable Project File** | Save projects, masks, design variants, and edited rates locally in browser storage, plus export/import `.json` project state. | Zero login friction for assessors/homeowners, zero DB ops, multi-user safe (isolated per user browser). | Saved projects don't roam across devices unless exported or backed by a URL ID. | **High** for frictionless demo access. |
| **7E. Lightweight Cloud DB + Object Storage (`Supabase` / `PostgreSQL` + `S3`/`R2` or `SQLite`)** | Assign a unique `project_id` UUID (shareable URL `/project/{id}` without mandatory login, or optional magic-link/demo login) storing images in object storage and masks/designs/rates in DB. | True cross-device save & re-edit, shareable live links with contractors, handles concurrent users cleanly. | Requires provisioning DB + bucket credentials and ensuring ephemeral containers (like Render free tier) don't wipe local SQLite/disk uploads! | **Very High** if paired with managed DB/storage (`Supabase` / `R2`), **risky** if relying on ephemeral container disk. |

---

### Component 8: System Architecture, AI Hosting & Live Deployment (Req 6 & `.eml`)

**What needs to be solved:**  
Serve non-technical users cleanly on standard internet, handle 5–20s AI inference calls without HTTP gateway timeouts, handle concurrent users, and deploy reliably as a **live prototype link** within 48 hours.

#### Options Examined

| Option | Stack & Infrastructure | Pros | Cons | 48h Risk & UX Rating |
| :--- | :--- | :--- | :--- | :--- |
| **8A. Python Rapid UI Monolith (`Streamlit` or `Gradio`)** | Single Python app handling upload, CV/API calls, tables, and report download; hosted on HuggingFace Spaces / Streamlit Community Cloud / Render. | Fastest possible backend-to-UI glue; pure Python ecosystem (OpenCV, NumPy, Pydantic). | **Major UX limitation:** Req 5.2 (*adjust/correct detected regions*) and Req 5.3/5.4 (*interactive material zoning + before/after slider + instant rate edits*) feel clunky in Streamlit (`streamlit-drawable-canvas` lags/reruns entire script on every click). | Fast to hack, **weak UX** for homeowner-grade interactivity. |
| **8B. Modern Web Frontend + Python AI API (`Next.js`/`React` + `Konva.js` on Vercel + `FastAPI` on Render/Railway/Modal)** | React/Next.js handles polished UX (step wizard, interactive Konva polygon mask editor, before/after comparison slider, instant client-side cost recalculation, client PDF export). FastAPI orchestrates CV post-processing (OpenCV polygon extraction, depth/homography math, deterministic BOQ) and calls external AI APIs. | Best-in-class non-technical UX; clean separation of CV/math from UI; Python handles OpenCV/NumPy cleanly; easy to deploy frontend on Vercel + API on Railway/Render/Modal. | Two deployments to wire together (CORS, env vars, async polling for long AI jobs if Render/Vercel timeouts apply). | **Very High** — ideal engineering showcase for an Associate AI Engineer role. |
| **8C. Unified Serverless Full-Stack (`Next.js` App Router + External AI APIs)** | Single Next.js deployment on Vercel calling external inference APIs (`Gemini`, `Fal.ai`, `Replicate`, `Roboflow`) with TypeScript math/geometry utilities and browser Canvas/WebGL. | Single repo, single deploy (`vercel deploy`), zero Python container cold-starts, great concurrency. | Serverless functions have timeout limits (10–60s on free/hobby tiers — requires webhook/polling jobs for image generation); loses Python's OpenCV/NumPy/Depth Anything ecosystem unless calling remote Python/Modal endpoints. | **High** if purely API-driven, weaker for custom CV/OpenCV geometry. |
| **8D. Inference Hosting Choice: Managed APIs (`Gemini`, `Fal.ai`, `Replicate`, `Roboflow`) vs Self-Hosted GPU (`Modal`, `RunPod`, `HF Spaces GPU`)** | Use managed serverless APIs for heavy vision/diffusion models (`SAM 2/3`, `FLUX.2`, `Depth Anything`, `Gemini`), or package open-source PyTorch pipelines onto serverless GPU (`Modal`). | **Managed APIs:** Zero GPU provisioning, fast setup, pay-per-use, handles concurrent bursts. **Modal:** Lets you run custom Python + `SAM 2` + `Depth Anything V2` + `OpenCV` in one fast GPU endpoint with scale-to-zero. | Managed APIs require external API keys/credits; free-tier HF Spaces or sleeping GPUs suffer 30–60s cold starts that frustrate users. | **Managed APIs (or Modal)** strongly beat raw GPU VM setup for a 48h window. |

**How to handle AI latency on standard internet:**
- Never block a synchronous HTTP request for >10s if hosting platforms enforce strict timeouts: use an **async job pattern** (`POST /render` returns `job_id` immediately -> frontend polls `GET /jobs/{id}` with clean progress stages: *"1/3 Mapping facade... 2/3 Applying materials... 3/3 Computing BOQ..."*).
- Compress uploaded images client-side before upload (e.g., max 1600px JPEG ~300–500KB) so standard mobile/home internet connections stay snappy.

---

### Component 9: Estimation Transparency, Confidence & Limitations (Req 7, 8, 9)

**What needs to be solved:**  
Deliverables explicitly require documentation explaining **how estimation works** and **limitations of the system**. Surfacing this inside the product *and* in documentation turns a potential weakness (2D single-photo approximation) into an engineering strength.

#### Options to Make Estimation Transparent in UX & Docs
- **Formula Drawer ("Show Calculation Math"):** Every cost row expands to show: `Detected Pixel Area -> Scale Factor (Source: Standard Door 7ft OR User Calibration) -> Net Area (Gross - Cutouts) -> Coverage & Wastage -> Quantity -> Material + Labor Cost`.
- **Confidence Badge per Measurement:**
  - *High Confidence:* Front-facing view + user-entered calibration dimension or clear door/window reference.
  - *Medium Confidence:* Slight perspective skew (compensated) or inferred floor-height reference.
  - *Low Confidence:* Severe angle, partial tree/vehicle occlusion, or hidden side surfaces (warn user to verify on-site).
- **Explicit Limitations Checklist:**
  1. Single-image visibility limit (hidden side/rear walls, roof tops, and interior reveals are not measured unless extra views or manual values are added).
  2. Monocular scale error (±10–25% typical variance without a user-provided reference measurement).
  3. Non-structural advisory disclaimer (does not evaluate load-bearing strength, waterproofing substrate condition, plaster defects, or local municipal permits).
  4. Lighting/color fidelity caveat (AI visualization approximates appearance under current photo daylight; real-world physical paint/stone samples should still be checked under site lighting).

---

## 4. Candidate End-to-End Architecture Bundles (To Choose From After Step 2 Spikes)

Once we test the individual options in Step 2, they naturally group into three candidate blueprints:

| Candidate Archetype | Core Pipeline | Strengths | Main Risks / Trade-offs |
| :--- | :--- | :--- | :--- |
| **Bundle 1: API-First Interactive Web App *(Speed + Polish)*** | **UI:** Next.js + Konva.js (editable polygons, slider, live rates, client PDF) <br>**Validation & Context:** CV pre-check + Gemini Flash <br>**Segmentation:** Grounded SAM 2 / SAM 3 API (or Gemini boxes + SAM 2) <br>**Visualization:** Two-tier (instant Canvas/HSV preview + `FLUX.2` / `Flux Kontext` / `Gemini Image Edit` API) <br>**Area:** Reference calibration + optional user anchor (+ optional Depth Anything V2 skew correction) | Highest UI polish for non-technical users, zero GPU server ops, fastest path to reliable live deployment within 48h. | Dependent on 2–3 external API keys & quotas; needs strong prompt/mask discipline to avoid subtle structural drift in AI renders. |
| **Bundle 2: Hybrid OpenCV + Serverless GPU CV Pipeline *(Maximum Control)*** | **UI:** React/Next.js + FastAPI <br>**AI Compute (Modal / Replicate):** `Florence-2 + SAM 2` + `Depth Anything V2` + `FLUX.1-Fill + ControlNet Depth` <br>**Visualization:** OpenCV Homography relighting for Paint/Tiles + ControlNet-locked Inpainting for Cladding/Railings | Pixel-strict mask adherence (`ControlNet + Mask Fill`), true perspective-aware depth scaling (`Depth Anything V2`), deeper CV engineering depth. | Higher integration complexity inside 48h (multi-pass inpainting latency, Modal/GPU cold starts, image blending seams). |
| **Bundle 3: Pure Python Prototype (`Gradio`/`Streamlit` + APIs) *(Minimal Frontend Effort)*** | **UI:** Gradio or Streamlit <br>**AI:** Same APIs as Bundle 1 <br>**Report:** ReportLab / WeasyPrint PDF | Single codebase, no JS/CSS work. | Weak interactive region editing (Req 5.2) and awkward multi-design switching / live rate table UX; risks looking like a dev script rather than a consumer planning assistant. |

---

## 5. Immediate Next Step (Step 2: Validation Spikes Before Building)

Before committing to a final architecture and starting implementation, run short, isolated validation checks on **3–5 diverse exterior house photos** (e.g., 1-story bungalow, 2-story modern house with glass balcony & parapet, angled street-view facade, slightly shadowed/tree-occluded house):

1. **Segmentation Spike (Component 2):** Compare `Gemini boxes -> SAM 2`, `Florence-2 + SAM 2`, and `SAM 3` specifically on tricky classes (`parapet wall`, `pillar`, `balcony`, `gate area`, `main wall`) and check how clean polygon simplification looks for canvas editing.
2. **Material Transfer Spike (Component 3):** Compare `FLUX.2 / Flux Kontext`, `Gemini Image Editing`, and `FLUX-Fill + ControlNet` on preserving exact window frames/rooflines while swapping paint -> stone cladding and concrete wall -> glass railing.
3. **Area Calibration Sanity Check (Component 4):** Pick a house with known/verifiable rough dimensions and measure error margin between *Door/Floor-Height Anchor Only* vs *Depth Anything V2 Perspective Correction + Reference Anchor*.
4. **Hosting & Timeout Check (Component 8):** Confirm available API keys/credits, free/low-cost deployment targets (e.g., Vercel + Render/Railway/Modal), and max request timeouts before writing the application scaffold.
