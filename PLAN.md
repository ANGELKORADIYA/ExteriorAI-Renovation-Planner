# Implementation Plan: Zero-Cost "Best-of-Best" Exterior House Renovation & Cost Estimation System

> **Target:** Working, publicly hosted live prototype within **48 hours**  
> **Hosting & Inference Budget:** **$0/month** (Zero-cost hosting across frontend, backend, AI inference, database, and storage)  
> **Prerequisite Research:** See [README.md](file:///a:/Coding/E2M%20Assesment/README.md) for all component options evaluated before locking this plan.

---

## 1. Selected Zero-Cost "Best-of-Best" Architecture

Every layer below is chosen to maximize visual realism, interactive UX, and estimation accuracy while keeping recurring hosting and API costs at **$0**.

| Layer | Primary Choice ($0) | Key Free-Tier Limits & Safeguards (Verified Nov 30, 2026) | Built-In $0 Fallback |
| :--- | :--- | :--- | :--- |
| **Frontend UI & Interactive Canvas** | **Next.js (App Router) + TypeScript + Tailwind + `react-konva`** hosted on **Vercel Hobby** | $0, no card, 100 GB Fast Data Transfer/mo, 1M invocations/mo, 300s max serverless duration (120s proxied request limit), 4 CPU-hrs/mo, personal/non-commercial use only. | Cloudflare Pages (also $0, static/Next adapter). |
| **Backend API & CV/Geometry Engine** | **FastAPI + OpenCV + Shapely + `Depth Anything V2 Small` (CPU)** hosted on **Hugging Face Spaces (Docker SDK — Free CPU)** | **2 vCPU, 16 GB RAM, 50 GB disk, $0**, no card, sleeps after **48h** inactivity (beats Render's 512 MB RAM & 15m sleep!). | Render / Koyeb free container (without local heavy weights). |
| **Image Validation & Architectural Reasoning** | **Google Gemini API Free Tier (`gemini-3.8-flash` + `gemini-3.5-flash-lite`)** | $0 via Google AI Studio (no card; data may be used by Google on free tier). *Note: `gemini-2.5-flash` is deprecated and routes to `gemini-3.5-flash-lite`.* | OpenCV blur/brightness heuristics + open-source `SegFormer` labels. |
| **Structure Segmentation (Walls, Windows, Balconies, Pillars, Parapet, Gate, Roof)** | **Own HF ZeroGPU Gradio Space** (`SAM 2` prompted by Gemini / `Florence-2` boxes) **or 16 GB CPU Space** (`MobileSAM` / `SegFormer-B2`) | ZeroGPU gives **48 GB Blackwell VRAM** (`large` `1×` quota, ~5 min/day), **but requires HF account >30 days old + verified email**. Using `@spaces.GPU(duration=15)` preserves daily quota. | **16 GB CPU Space** running `MobileSAM` / `SegFormer-B2 (ADE20K)` + Gemini boxes + OpenCV GrabCut (unlimited runs, works on brand-new accounts!). |
| **Renovation Visualization (2-Tier Engine)** | **Tier 1 (Instant Preview):** OpenCV/Canvas CIELAB color shift + perspective texture overlay (<300ms, unlimited). <br>**Tier 2 (Photorealistic AI Render):** **Cloudflare Workers AI (`@cf/black-forest-labs/flux-2-klein-4b` / `9b`)** + **OpenCV Mask Compositing** (or **HF ZeroGPU `FLUX.1-Fill` / `SDXL-ControlNet`** if eligible). | **Cloudflare Workers AI** gives **10,000 neurons/day** ($0, no card, `multipart/form-data` REST API). `flux-2-klein-4b` costs ~126 neurons per 1024×1024 multi-reference edit (**~75+ free edits/day!**); `9b` costs ~1,545 neurons (**~6/day**). *Avoid `@cf/runwayml/stable-diffusion-v1-5-inpainting` — deprecated Nov 20, 2026 (`410 Gone`).* | **Tier 1 Luminance-Preserving OpenCV Relit Render** always succeeds in <300ms with 100% geometry lock! |
| **Optional Card-Verified GPU Upgrade ($0)** | **Modal Starter ($30/mo free credits)** | If you want faster dedicated GPU (`A10G/L4/T4`, up to 10 GPU concurrency) without HF's 30-day account age rule, Modal gives $30/mo free compute credits (requires card verification). | Primary stack (**Vercel + HF CPU + Gemini Free + Cloudflare Workers AI + Supabase**) requires **zero credit cards anywhere**. |
| **Database & Image Storage** | **Supabase Free Tier** (Postgres 500 MB + Storage 1 GB, no card) | Active up to 2 projects, 5 GB egress/mo; **pauses after 7 days of inactivity** (manual 1-click unpause or keep-alive ping during review week). | **Browser `localStorage` + Export/Import `.json` Project File** (zero external DB failure risk!). |
| **Contractor Report Export** | **Client-side PDF (`jsPDF` / `@react-pdf/renderer`) + Printable `/report/[id]` + CSV/JSON** | $0, zero backend memory overhead, reflects live rate edits instantaneously. | Browser Print-to-PDF styled route. |

### Verified Free-Tier Audit (Checked Nov 30, 2026)
- **Active & Cardless Free Tiers Verified:** Vercel Hobby, Hugging Face `cpu-basic` Docker Spaces (16 GB RAM), Google AI Studio (`gemini-3.8-flash` / `gemini-3.5-flash-lite`), Cloudflare Workers AI (10k neurons/day, `flux-2-klein-4b` / `9b`), and Supabase Free Tier.
- **Explicitly Excluded Expired / Paid / Deprecated Traps:**
  - `gemini-2.5-flash` (deprecated) and Gemini native image generation/editing (`gemini-2.5-flash-image` / Nano Banana — **paid-only**, blocked on free tier).
  - `@cf/runwayml/stable-diffusion-v1-5-inpainting` & `@cf/stabilityai/stable-diffusion-xl-base-1.0` on Cloudflare Workers AI (**deprecated Nov 20, 2026**, returns `410 Gone`).
  - Fal.ai, Replicate, and Hugging Face Inference Providers router (**no ongoing free API credits**).
  - Render Free Tier for ML backends (**512 MB RAM OOMs** with CV/PyTorch & **sleeps every 15 min**).

### System Architecture Flow

```mermaid
flowchart TD
    User["Homeowner / Reviewer Browser (Next.js + react-konva on Vercel - $0)"] -->|1. Compress & Upload Photo| API["FastAPI Orchestrator (HF Spaces Free CPU Docker: 16GB RAM - $0)"]
    API -->|2a. Blur / Brightness / Res Check| CV["OpenCV Local Pre-Check (<50ms)"]
    API -->|2b. Exterior Check + Semantic Labels + Boxes| Gemini["Gemini 3.8 Flash / 3.5 Flash-Lite (Free Tier - $0)"]
    API -->|3. Pixel Masks| Seg{"HF ZeroGPU SAM 2 (Account >30d?)"}
    Seg -->|Eligible| ZG_Seg["HF ZeroGPU SAM 2 (@spaces.GPU 15s)"]
    Seg -->|Fallback / New Account| CPU_Seg["CPU MobileSAM / SegFormer + GrabCut (16GB RAM)"]
    ZG_Seg --> Poly["Shapely Polygon Simplification & Cutout Subtraction"]
    CPU_Seg --> Poly
    API -->|4. Depth & Skew Map| Depth["Depth Anything V2 Small (CPU ONNX/Transformers)"]
    Poly --> User
    Depth --> User
    User -->|5. Review/Edit Masks & Pick Materials| Tier1["Tier 1: Instant Relit Texture & Paint Preview (Canvas/OpenCV)"]
    User -->|6. Click Generate Realistic Render| Job["Async Render Job Queue (/api/render -> /api/jobs/id)"]
    Job --> Render{"Tier 2 AI Renderer"}
    Render -->|Primary Cardless| CF["Cloudflare Workers AI flux-2-klein-4b/9b + OpenCV Mask Composite"]
    Render -->|If ZeroGPU Eligible| ZG_Ren["HF ZeroGPU FLUX.1-Fill / SDXL-ControlNet"]
    Render -->|Quota/Offline Fallback| Tier1Server["OpenCV Homography + Relighting Engine"]
    User -->|7. Calibrate Scale & Edit Rates| Calc["Deterministic Area, Quantity & Cost Engine"]
    Calc -->|8. Save / Re-edit / Export| DB["Supabase Free DB+Storage + localStorage Backup"]
    Calc --> PDF["Client-Side Contractor PDF Report"]
```

---

## 2. Detailed Module Specifications

### Module 1: Media Upload & Quality Gatekeeper (Req 5.1)
1. **Client Pre-Processing:** Resize uploads to max `1600px` long edge (JPEG quality `0.88`) before transmission so uploads stay ~250–450 KB on standard internet.
2. **Stage 1 — OpenCV Deterministic Checks (<50ms):**
   - Reject `< 400×400 px` (too low resolution for facade zoning).
   - Laplacian variance `< 45` → warn/reject as blurry.
   - Mean luminance `< 35` or `> 235` → warn as underexposed/night or overexposed.
3. **Stage 2 — Gemini Flash Semantic Validation:**
   - Prompt returns strict JSON: `{ is_building_exterior, view_type, occlusion_pct, usable, warning_level, user_guidance, estimated_floors, facade_angle_deg }`.
   - Reject non-buildings (interiors, selfies, cars, close-up single tiles) with friendly retake tips (*"Please upload an exterior photo showing the front or side facade of the building in daylight"*).
   - If moderately occluded (trees/parked vehicle) or angled, allow proceeding with a visible warning banner explaining lower area confidence.

### Module 2: Exterior Structure Mapping & Interactive Region Editor (Req 5.2)
1. **Target Labels (8 standardized classes):**
   `main_wall`, `window`, `door`, `balcony`, `pillar`, `parapet_wall`, `gate`, `roof_edge`.
2. **Detection + Segmentation Pipeline:**
   - Ask `gemini-3.8-flash` (with `gemini-3.5-flash-lite` fallback) for labeled `box_2d` detections across the 8 architectural classes (using architectural hints so parapet walls above roofs/balconies and front compound gates are explicitly distinguished from main walls).
   - Feed image + boxes to **SAM 2** (`ZeroGPU` if eligible, `MobileSAM/FastSAM` on the 16 GB CPU container otherwise) to produce crisp binary masks.
   - Convert masks to simplified editable polygons (`cv2.findContours` + `approxPolyDP`) and enforce **overlap subtraction**: `net_wall = main_wall - union(windows, doors, gates, pillars)` using `Shapely`.
3. **Interactive `react-konva` Editor (Mandatory Req 5.2 UX):**
   - Users see color-coded translucent polygons overlaid on their house photo.
   - Supported user actions: **Click to select**, **Change region label** (e.g., `main_wall` → `parapet_wall`), **Drag polygon vertices** to adjust bounds, **Draw new polygon** for missed areas, **Delete** false detections, and **Undo/Reset**.
   - Every mask edit triggers instant area/quantity/cost recalculation.

### Module 3: Material Catalog & Two-Tier Renovation Visualization (Req 5.3 & 5.4)
1. **Material Catalog (`catalog.json`) — 7 Families + Quality Tiers:**
   - **Paint:** Economy Acrylic, Weatherproof Exterior Emulsion, Premium Elastomeric Texture Paint (multiple curated color palettes + custom hex).
   - **Stone Cladding:** Natural Slate Strip, Stacked Quartzite, Sandstone Veneer.
   - **Tiles:** Exterior Elevation Ceramic (2×1 ft), Porcelain Wood-Look Plank, Vitrified Matte Stone Tile (2×2 ft).
   - **Texture Finish:** Rustic Sand Texture, Vertical Scratch Coat, Concrete Trowel Finish.
   - **Glass Railing:** 12mm Frameless Toughened Glass, SS Spigot + Tinted Toughened Glass.
   - **Metal Railing:** Powder-Coated MS Vertical/Horizontal, SS 304 Brushed Handrail, CNC Laser-Cut Privacy Screen.
   - **Panels:** ACP Exterior Cladding, WPC Timber Louvers, HPL Weather-Resistant Sheet.
   - Each catalog entry includes **Suitability Tags** (e.g., `main_wall`, `pillar`, `parapet_wall`, `balcony`), **Durability & Maintenance Advice** (solving Core Problem 2B), **Engineering Constants**, and **Economy / Standard / Premium** rate presets.
2. **Tier 1 — Instant Interactive Preview (<300ms):**
   - Runs immediately when a user assigns a material to a region so switching combinations feels snappy:
     - *Paint / Texture:* Converts region pixels to `CIELAB`, shifts `a*/b*` chroma to target material color while preserving original `L*` shadows/highlights/brick texture.
     - *Stone / Tiles / Panels:* Uses polygon bounding quad + Depth Anything slope to perspective-tile seamless material swatches (`assets/textures/*.jpg`), scaled by our pixel-to-foot ratio, and composites with original facade luminance (`multiply` + soft edge feathering).
     - *Glass / Metal Railings:* Overlays semi-transparent reflective glass tint or metallic rail pattern inside the railing polygon.
3. **Tier 2 — Photorealistic AI Visualization (Async Job):**
   - Triggered when user clicks **"Generate Realistic AI Preview"**:
   - Builds a composite mask of all modified zones + material texture reference swatch(es) + structural preservation prompt.
   - **Primary Cardless AI Path:** Calls **Cloudflare Workers AI** (`@cf/black-forest-labs/flux-2-klein-4b` for high daily volume ~75+/day, or `flux-2-klein-9b` for max fidelity) via `multipart/form-data` REST API passing the original house photo + selected material swatch image, then **composites the edited output strictly inside the user's verified region masks** (using soft Gaussian edge feathering + original window/roof/sky pixel lock in OpenCV so geometry never drifts!).
   - **ZeroGPU Path (if HF account >30 days old):** Runs `FLUX.1-Fill-dev` / `SDXL-Lightning Inpaint + ControlNet` (`@spaces.GPU(duration=25)`), automatically falling back to Cloudflare `flux-2-klein` or **Tier 1 OpenCV Relit Render** if quota is hit.
   - Stores multiple **Design Versions** (`Design A`, `Design B`, `Design C`) so users can switch between combinations and inspect an interactive **Before/After Comparison Slider**.

### Module 4: Single-Image Surface Area & Dimension Estimation (Req 5.5)
1. **Scale Calibration Priority Chain:**
   - **Priority 1 (User Anchor — Highest Accuracy):** User clicks any region/edge and inputs 1 known length (e.g., *"Gate width = 10 ft"* or *"Wall height = 11 ft"*).
   - **Priority 2 (Detected Standard Opening Anchor):** Average detected scale from `door` (assumed `7.0 ft` height) or `window` (assumed `4.0 ft` height), filtering outliers.
   - **Priority 3 (Floor-Count Fallback):** If openings are occluded, divide detected building facade height by Gemini-estimated `story_count × 10.0 ft`.
2. **Perspective & Geometry Rules:**
   - Run `Depth Anything V2 Small` on CPU to measure depth gradient across each wall/balcony polygon, estimating plane obliqueness factor $k_{\text{tilt}} = \frac{1}{\max(\cos\theta, 0.55)}$ to reduce underestimation on angled facades.
   - **Wall / Cladding Area:** Net polygon area (after subtracting overlapping windows/doors/gates) $\times k_{\text{tilt}}$.
   - **Pillar Surface Area:** Visible front face area $\times$ configurable **Wrap Factor** (`1.0×` front face only, `3.0×` 3-side cladding, `3.8×` full 4-side wrap).
   - **Railing Length:** Horizontal span of `balcony` / `parapet_wall` railing edge in `r.ft` (plus standard `3.25 ft` height when computing glass panel `sq.ft`).
   - Show an explicit **Confidence Badge** (`High` / `Medium` / `Low`) and calibration source next to every measurement.

### Module 5: Deterministic Material Quantity & Cost Engine (Req 5.6 & 5.7)
All arithmetic runs deterministically (no LLM math):
- **Paint:**
  - $\text{Effective Area} = \text{Net Area} \times (1 + \text{Wastage}_{5\%})$
  - $\text{Finish Paint (L)} = \lceil \frac{\text{Effective Area}}{\text{Coverage}_{\text{sq.ft/L}} / \text{Coats}} \rceil$ + **Primer (L)** calculation, grouped into practical pack sizes (`20L / 10L / 4L / 1L`).
- **Tiles / Panels:**
  - $\text{Gross Area} = \text{Net Area} \times (1 + \text{Wastage}_{10\%})$
  - $\text{Pieces} = \lceil \frac{\text{Gross Area}}{\text{Unit Piece Area}} \rceil$, plus adhesive/grout bag estimate.
- **Stone Cladding / Texture Finish:**
  - $\text{Required Quantity} = \text{Net Area} \times (1 + \text{Wastage}_{12\%\text{ stone} / 8\%\text{ texture}})$.
- **Railings:**
  - $\text{Running Feet} = \text{Linear Span} \times (1 + \text{Wastage}_{5\%})$, plus vertical post count ($\lceil \text{Span} / 4\text{ ft} \rceil + 1$).
- **Cost Breakdown & Live Editing:**
  - $\text{Line Cost} = (\text{Quantity} \times \text{Material Rate}) + (\text{Base Area/r.ft} \times \text{Labor Rate}) + \text{Prep/Scaffolding Allowance}$.
  - Currency & region toggleable (`INR ₹` default with realistic Indian residential rates + `USD $` preset toggle); **every material rate, labor rate, and wastage % is directly editable in the UI table** with instant subtotal and grand total updates.

### Module 6: Contractor Report & Persistence (Req 5.8 & 6)
- **Downloadable PDF Report:** Built client-side (`jsPDF` / `@react-pdf/renderer`) containing:
  1. Project summary header + Calibration method & Confidence note.
  2. Side-by-side **Original vs. Selected Redesigned Visual(s)**.
  3. Mapped Regions & Surface Area breakdown table (including assumptions).
  4. Material Quantity & Wastage formulas ("how estimation works").
  5. Itemized Material + Labor Cost Breakdown & Grand Total.
  6. Advisory & System Limitations notice.
- **Persistence & Multi-User Support:**
  - Anonymous UUID project links (`/project/[id]`) persisted in **Supabase Free Tier** (Postgres JSONB + compressed images in Storage) **and** mirrored in browser `localStorage` + `.json` export/import so projects can always be saved and re-edited even offline or if Supabase pauses.

---

## 3. Core API Contracts (FastAPI)

| Endpoint | Method | Purpose | Timeout Strategy |
| :--- | :--- | :--- | :--- |
| `/api/health` | `GET` | Health & active AI provider status (ZeroGPU / CPU / CF Workers) | Synchronous (<100ms) |
| `/api/analyze` | `POST` | Upload compressed image → OpenCV quality check → Gemini validation & boxes → SAM 2 / CPU polygons → Depth Anything V2 area scale → returns `AnalysisResult` JSON | Async job or fast (~3–8s) |
| `/api/render` | `POST` | Enqueues Tier 2 AI visualization job (`image_id`, `regions`, `material_assignments`) → returns `{ job_id }` immediately | Immediate (`<200ms`) |
| `/api/jobs/{job_id}` | `GET` | Poll render progress (`queued` / `processing` / `completed` / `fallback_tier1`) & output URL | Synchronous (<100ms) |
| `/api/estimate` | `POST` | Deterministic area → quantity → cost calculation from finalized/edited polygons + calibration + rates | Synchronous (<50ms) |
| `/api/projects` & `/{id}` | `POST`/`GET`/`PUT` | Save & reload project state (Supabase + JSON fallback) | Synchronous (<300ms) |

---

## 4. 48-Hour Execution Schedule

### Phase 0: Account, Quota & Environment Setup (Hours 0–2)
- [ ] Verify **Vercel**, **GitHub**, **Google AI Studio** (`GEMINI_API_KEY`), **Cloudflare** (Workers AI free API token), and **Supabase** free accounts.
- [ ] Verify **Hugging Face** account ZeroGPU eligibility (`2 ZeroGPU Spaces` limit + account age check). If ineligible and no card for Modal, lock the **HF CPU 16GB Docker + Cloudflare Workers AI + OpenCV** path immediately.
- [ ] Initialize monorepo: `/frontend` (Next.js + Tailwind + `react-konva`) and `/backend` (FastAPI + Docker), plus `/hf-spaces` (optional ZeroGPU Gradio worker).

### Phase 1: AI & CV Pipeline Spikes (Hours 2–8)
- [ ] Collect 4 diverse test exterior house photos (front bungalow, 2-story modern with balcony/glass/parapet, angled 3/4 view, partial tree occlusion).
- [ ] Benchmark `gemini-3.8-flash` / `gemini-3.5-flash-lite` `box_2d` + SAM 2 / MobileSAM polygon mapping and verify `Shapely` cutout subtraction.
- [ ] Benchmark `Depth Anything V2 Small` CPU inference latency (<3s) and verify reference-door scale calibration accuracy.
- [ ] Test Tier 1 OpenCV Lab/Homography rendering AND Tier 2 Cloudflare Workers AI (`flux-2-klein-4b`/`9b` + OpenCV mask compositing) / ZeroGPU prompt templates.

### Phase 2: Backend API, Catalog & Deterministic Engine (Hours 8–18)
- [ ] Build `catalog.json` (all 7 material categories, 3 quality tiers, realistic INR/USD rates, coverage/wastage constants, durability notes).
- [ ] Implement `area_estimator.py`, `quantity_calculator.py`, `cost_calculator.py` with unit tests verifying zero math bugs.
- [ ] Implement FastAPI endpoints (`/api/analyze`, `/api/render`, `/api/jobs/{id}`, `/api/estimate`, `/api/projects`) + async job store + CORS.
- [ ] Deploy ZeroGPU Space (if eligible) + Backend Docker Space to Hugging Face (`16 GB CPU`) and confirm live `/api/health`.

### Phase 3: Interactive Frontend Studio (Hours 18–34)
- [ ] **Step 1 Screen (Upload & Validation):** Drag-and-drop compression, live quality check feedback, retake guidance.
- [ ] **Step 2 Screen (Structure Mapping & Calibration):** `react-konva` editable polygon overlay (add/delete/drag vertices/relabel) + 1-click scale calibration tool + confidence indicator.
- [ ] **Step 3 Screen (Material Studio & Visualization):** Click any region → pick material & tier + read durability/maintenance tip → instant Tier 1 preview → *"Generate AI Render"* button → save multiple design variants + interactive **Before/After Slider**.
- [ ] **Step 4 Screen (Quantities & Cost Estimator):** Editable rate table (material rate, labor rate, wastage %), expandable *"Show Math"* formula drawer, category subtotals, grand total.

### Phase 4: Persistence, PDF Report & Polish (Hours 34–42)
- [ ] Wire Supabase persistence + `localStorage` fallback + `.json` export/import so projects save and reload reliably.
- [ ] Build Client-Side Contractor PDF Report generator + CSV export + Print stylesheet.
- [ ] Add loading progress states, mobile-friendly responsive layout, and graceful fallback banners if external AI quotas hit rate limits.

### Phase 5: End-to-End Verification & Documentation (Hours 42–48)
- [ ] Deploy final frontend to **Vercel Hobby** and run full E2E QA on live URLs (fresh incognito browser, slow-3G upload test, concurrent tab test, PDF export check).
- [ ] Write clear user-facing **Methodology & Limitations** modal + `DOCUMENTATION.md` covering:
  - How scale calibration, perspective compensation, cutout subtraction, and material quantities are calculated.
  - Explicit system limitations (single-image occlusion/hidden walls, ±10–25% monocular estimation variance, non-structural advisory nature, daylight color rendering differences).
- [ ] Prepare submission email to `career@e2msolutions.com` with live link, demo test photos, and documentation links.
