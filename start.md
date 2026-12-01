# Quick Start Guide — ExteriorAI Renovation & Cost Estimation System

Follow these steps to run the prototype locally (Windows PowerShell) or deploy it to free cloud hosting.

---

## 1. Environment Setup (Optional for Local Run)

The app works **out-of-the-box locally with zero API keys** using the local CPU computer-vision stack (`Depth-Anything-V2-Small` + `SegFormer-B1` + `GroundingDINO-Tiny` + `SAM 2.1 Tiny` + Geometry-Locked Tier 1 Renderer).

To also enable **Gemini 3.8 Flash** architectural detection and **Cloudflare FLUX.2 Klein** photorealistic Tier 2 rendering:
1. Copy [.env.example](file:///a:/Coding/E2M%20Assesment/.env.example) to `.env` in the project root:
   ```powershell
   Copy-Item ".env.example" ".env"
   ```
2. Fill in your free API keys inside `.env`:
   - `GEMINI_API_KEY` (from Google AI Studio)
   - `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` (from Cloudflare Workers AI)
   - *(Optional)* `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` (for cloud project save/reload)

For the frontend, if deploying or changing the backend URL, create `frontend\.env.local`:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## 2. Start the Backend (Terminal 1 — FastAPI on Port 8000)

Open a PowerShell terminal in the workspace root (`A:\Coding\E2M Assesment`):

```powershell
cd "A:\Coding\E2M Assesment\backend"
$env:HF_HUB_DISABLE_XET = "1"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

> **Note:** `$env:HF_HUB_DISABLE_XET = "1"` prevents Windows Application Control from blocking the optional `hf_xet` DLL. Model weights cached earlier load locally without re-downloading.

Verify backend health in your browser or terminal:
- Health check: `http://127.0.0.1:8000/api/health`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

---

## 3. Start the Frontend (Terminal 2 — Next.js on Port 3000)

Open a second PowerShell terminal:

```powershell
cd "A:\Coding\E2M Assesment\frontend"
npm run dev
```

*(Or run production mode after building: `npm run build; npm run start`)*

Open the app in your browser:
- **App URL:** `http://localhost:3000`

---

## 4. Quick Demo Walkthrough

1. **Step 1 (Upload & Check):** Drag and drop any exterior house photo, or click **Modern 2-Story Villa** / **Classic 1-Story Bungalow** for a 1-click test.
2. **Step 2 (Map & Calibrate):** Review detected regions (`main_wall`, `parapet_wall`, `balcony`, `pillar`, `window`, `door`, `gate`, `roof_edge`). Drag vertices, relabel regions, use **Smart Click Add (SAM 2)**, or enter 1 known measurement under **Optional Scale Calibration** for `HIGH` scale confidence.
3. **Step 3 (Material Studio):** Select any exterior surface, apply finishes across all 7 categories (Paint, Stone Cladding, Tiles, Texture Finish, Glass Railing, Metal Railing, Panels), switch design combinations, inspect the **Before/After Slider**, or click **Generate AI Realistic Render**.
4. **Step 4 (Estimate & Report):** Adjust material rates, labor rates, or wastage `%` live, expand **Details** to inspect exact calculation math & durability advice, and click **Download Contractor PDF Report**.

---

## 5. Run Automated Tests

```powershell
cd "A:\Coding\E2M Assesment"
$env:PYTHONPATH = "A:\Coding\E2M Assesment\backend"
$env:HF_HUB_DISABLE_XET = "1"
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

```powershell
cd "A:\Coding\E2M Assesment\frontend"
npm run build
```

---

## 6. Live Zero-Cost Deployment & Reference Docs

- Cloud deployment steps (Hugging Face Spaces 16 GB CPU + Vercel Hobby + Free Keys): [DEPLOYMENT_GUIDE.md](file:///a:/Coding/E2M%20Assesment/docs/DEPLOYMENT_GUIDE.md)
- Estimation methodology & system limitations: [ESTIMATION_AND_LIMITATIONS.md](file:///a:/Coding/E2M%20Assesment/docs/ESTIMATION_AND_LIMITATIONS.md)
- Architecture & component research: [PLAN.md](file:///a:/Coding/E2M%20Assesment/PLAN.md) and [README.md](file:///a:/Coding/E2M%20Assesment/README.md)
