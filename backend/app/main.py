from __future__ import annotations

import asyncio
import base64
import os
import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.models.schemas import (
    AnalyzeResponse,
    EstimateRequest,
    EstimateResponse,
    MaterialAssignment,
    DetectedRegion,
)
from app.services.area_estimator import compute_region_measurements, derive_calibration
from app.services.catalog_service import load_catalog
from app.services.cf_render_service import render_with_cloudflare_flux
from app.services.cost_calculator import build_estimate
from app.services.depth_service import encode_depth_colormap_data_url, estimate_depth_and_tilt
from app.services.project_store import load_project, save_project
from app.services.renderer_tier1 import render_tier1_preview
from app.services.validator import run_cv_quality_checks
from app.services.vision_service import detect_and_segment_exterior, segment_point_to_polygon

# Load root or backend .env if present
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
if os.name == "nt":
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

app = FastAPI(
    title="AI Exterior House Renovation & Cost Estimation API",
    version="1.0.0",
)

cors_origins = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins if "*" not in cors_origins else ["*"],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOADS_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# In-memory job store for async Tier 2 rendering
RENDER_JOBS: dict[str, dict[str, Any]] = {}


def _encode_bgr_data_url(image_bgr: np.ndarray, quality: int = 88) -> str:
    ok, buf = cv2.imencode(".jpg", image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise ValueError("Failed to encode image")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _decode_data_url_or_file(image_id: str | None, image_data_url: str | None) -> np.ndarray:
    if image_id:
        p = UPLOADS_DIR / f"{image_id}.jpg"
        if p.exists():
            img = cv2.imread(str(p), cv2.IMREAD_COLOR)
            if img is not None:
                return img
    if image_data_url and "," in image_data_url:
        _, b64 = image_data_url.split(",", 1)
        arr = np.frombuffer(base64.b64decode(b64), dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is not None:
            return img
    raise HTTPException(status_code=404, detail="Source house image not found; please re-upload.")


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "providers": {
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "cloudflare_flux_configured": bool(
                os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
                and os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
            ),
            "supabase_configured": bool(
                os.getenv("NEXT_PUBLIC_SUPABASE_URL", "").strip()
                and os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "").strip()
            ),
            "cpu_depth_and_seg": "Depth-Anything-V2-Small + SAM2.1-Tiny/SegFormer",
        },
    }


@app.get("/api/catalog")
async def get_catalog():
    return load_catalog()


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_image(file: UploadFile = File(...)):
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file uploaded.")

    arr = np.frombuffer(raw, dtype=np.uint8)
    image_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise HTTPException(status_code=400, detail="Unsupported or corrupted image file.")

    # Normalize working size (max 1400px long edge) for responsive CPU CV & fast frontend transfer
    h, w = image_bgr.shape[:2]
    max_side = max(w, h)
    if max_side > 1400:
        scale = 1400.0 / max_side
        image_bgr = cv2.resize(
            image_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )
        h, w = image_bgr.shape[:2]

    ok, norm_buf = cv2.imencode(".jpg", image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    norm_bytes = norm_buf.tobytes() if ok else raw

    base_validation = run_cv_quality_checks(image_bgr)
    image_id = uuid.uuid4().hex[:12]
    (UPLOADS_DIR / f"{image_id}.jpg").write_bytes(norm_bytes)
    image_data_url = f"data:image/jpeg;base64,{base64.b64encode(norm_bytes).decode('ascii')}"

    if not base_validation.usable:
        return AnalyzeResponse(
            image_id=image_id,
            image_width=w,
            image_height=h,
            image_data_url=image_data_url,
            validation=base_validation,
            regions=[],
            calibration=derive_calibration([], w, h),
            depth_preview_url=None,
            segmentation_provider="skipped_low_quality",
        )

    validation, regions, seg_provider = await asyncio.to_thread(
        detect_and_segment_exterior, image_bgr, norm_bytes, base_validation
    )
    if not validation.usable:
        return AnalyzeResponse(
            image_id=image_id,
            image_width=w,
            image_height=h,
            image_data_url=image_data_url,
            validation=validation,
            regions=[],
            calibration=derive_calibration([], w, h),
            depth_preview_url=None,
            segmentation_provider=seg_provider,
        )

    depth_norm, regions_with_tilt = await asyncio.to_thread(
        estimate_depth_and_tilt, image_bgr, regions
    )
    calibration = derive_calibration(
        regions=regions_with_tilt,
        width=w,
        height=h,
        estimated_floors=validation.estimated_floors,
    )
    measured_regions = compute_region_measurements(
        regions=regions_with_tilt,
        width=w,
        height=h,
        calibration=calibration,
        facade_angle_deg=validation.facade_angle_deg,
    )
    depth_url = encode_depth_colormap_data_url(depth_norm) if depth_norm is not None else None

    return AnalyzeResponse(
        image_id=image_id,
        image_width=w,
        image_height=h,
        image_data_url=image_data_url,
        validation=validation,
        regions=measured_regions,
        calibration=calibration,
        depth_preview_url=depth_url,
        segmentation_provider=seg_provider,
    )


class PreviewRequest(BaseModel):
    image_id: str | None = None
    image_data_url: str | None = None
    regions: list[DetectedRegion]
    assignments: list[MaterialAssignment]
    pixels_per_foot: float = 30.0
    mode: str = Field(default="tier1", pattern="^(tier1|tier2)$")


class SegmentPointRequest(BaseModel):
    image_id: str | None = None
    image_data_url: str | None = None
    x_norm: float = Field(ge=0.0, le=1.0)
    y_norm: float = Field(ge=0.0, le=1.0)


@app.post("/api/segment-point")
async def segment_point(req: SegmentPointRequest):
    img = _decode_data_url_or_file(req.image_id, req.image_data_url)
    poly = await asyncio.to_thread(segment_point_to_polygon, img, req.x_norm, req.y_norm)
    return {"polygon": [p.model_dump() for p in poly]}


@app.post("/api/preview-tier1")
async def preview_tier1(req: PreviewRequest):
    img = _decode_data_url_or_file(req.image_id, req.image_data_url)
    rendered = await asyncio.to_thread(
        render_tier1_preview, img, req.regions, req.assignments, req.pixels_per_foot
    )
    return {
        "image_data_url": _encode_bgr_data_url(rendered),
        "provider": "opencv_tier1_relit",
    }


async def _run_render_job(job_id: str, req: PreviewRequest) -> None:
    RENDER_JOBS[job_id]["status"] = "processing"
    RENDER_JOBS[job_id]["stage"] = "Preparing structural masks & prompt..."
    try:
        img = _decode_data_url_or_file(req.image_id, req.image_data_url)
        # Always compute crisp Tier 1 baseline first
        tier1_img = await asyncio.to_thread(
            render_tier1_preview, img, req.regions, req.assignments, req.pixels_per_foot
        )

        RENDER_JOBS[job_id]["stage"] = "Running photorealistic AI material transfer..."
        ai_img, provider_info = await render_with_cloudflare_flux(
            img, req.regions, req.assignments
        )

        if ai_img is not None:
            out_url = _encode_bgr_data_url(ai_img, quality=90)
            RENDER_JOBS[job_id].update(
                {
                    "status": "completed",
                    "stage": "Photorealistic AI render ready",
                    "provider": provider_info,
                    "image_data_url": out_url,
                    "fallback_used": False,
                }
            )
        else:
            out_url = _encode_bgr_data_url(tier1_img, quality=90)
            RENDER_JOBS[job_id].update(
                {
                    "status": "completed",
                    "stage": "Completed with geometry-locked relighting engine",
                    "provider": f"tier1_fallback ({provider_info})",
                    "image_data_url": out_url,
                    "fallback_used": True,
                }
            )
    except Exception as exc:
        RENDER_JOBS[job_id].update(
            {
                "status": "failed",
                "stage": f"Error: {exc}",
            }
        )


@app.post("/api/render")
async def enqueue_render(req: PreviewRequest):
    job_id = uuid.uuid4().hex[:12]
    RENDER_JOBS[job_id] = {
        "job_id": job_id,
        "status": "queued",
        "stage": "Queued for rendering...",
        "created_at": int(time.time()),
        "image_data_url": None,
        "provider": None,
        "fallback_used": False,
    }
    asyncio.create_task(_run_render_job(job_id, req))
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str):
    job = RENDER_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found.")
    return job


@app.post("/api/estimate", response_model=EstimateResponse)
async def estimate_costs(req: EstimateRequest):
    return build_estimate(
        image_width=req.image_width,
        image_height=req.image_height,
        regions=req.regions,
        calibration=req.calibration,
        assignments=req.assignments,
        currency=req.currency,
        rate_overrides=req.rate_overrides,
    )


class SaveProjectPayload(BaseModel):
    project_id: str | None = None
    data: dict[str, Any]


@app.post("/api/projects")
async def create_or_update_project(body: SaveProjectPayload):
    return await save_project(body.project_id, body.data)


@app.get("/api/projects/{project_id}")
async def fetch_project(project_id: str):
    doc = await load_project(project_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Project not found.")
    return doc
