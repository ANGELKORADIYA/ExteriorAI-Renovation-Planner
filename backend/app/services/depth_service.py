from __future__ import annotations

import threading
from typing import Optional

import cv2
import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForDepthEstimation

from app.models.schemas import DetectedRegion
from app.services.renderer_tier1 import _polygon_mask

_DEPTH_LOCK = threading.Lock()
_DEPTH_PROCESSOR = None
_DEPTH_MODEL = None


def _get_depth_model():
    global _DEPTH_PROCESSOR, _DEPTH_MODEL
    if _DEPTH_MODEL is not None:
        return _DEPTH_PROCESSOR, _DEPTH_MODEL
    with _DEPTH_LOCK:
        if _DEPTH_MODEL is None:
            model_id = "depth-anything/Depth-Anything-V2-Small-hf"
            _DEPTH_PROCESSOR = AutoImageProcessor.from_pretrained(model_id)
            _DEPTH_MODEL = AutoModelForDepthEstimation.from_pretrained(model_id)
            _DEPTH_MODEL.eval()
    return _DEPTH_PROCESSOR, _DEPTH_MODEL


def estimate_depth_and_tilt(
    image_bgr: np.ndarray,
    regions: list[DetectedRegion],
) -> tuple[Optional[np.ndarray], list[DetectedRegion]]:
    """
    Run Depth Anything V2 Small on CPU to estimate relative depth and gently compensate
    perspective foreshortening per wall/balcony polygon.
    """
    h, w = image_bgr.shape[:2]
    updated = [r.model_copy(deep=True) for r in regions]

    try:
        processor, model = _get_depth_model()
        # Resize to max 640px for fast (<1.5s) CPU depth estimation
        scale = min(640.0 / max(w, h), 1.0)
        small_w, small_h = max(64, int(w * scale)), max(64, int(h * scale))
        small_rgb = cv2.cvtColor(
            cv2.resize(image_bgr, (small_w, small_h), interpolation=cv2.INTER_AREA),
            cv2.COLOR_BGR2RGB,
        )
        pil_img = Image.fromarray(small_rgb)
        inputs = processor(images=pil_img, return_tensors="pt")
        with torch.no_grad():
            pred = model(**inputs).predicted_depth

        depth_map = (
            torch.nn.functional.interpolate(
                pred.unsqueeze(1),
                size=(h, w),
                mode="bicubic",
                align_corners=False,
            )
            .squeeze()
            .cpu()
            .numpy()
        )
        d_min, d_max = float(depth_map.min()), float(depth_map.max())
        depth_norm = (depth_map - d_min) / (d_max - d_min + 1e-6)
    except Exception:
        return None, updated

    # Estimate horizontal plane obliqueness per wall/balcony region safely clamped to [1.0, 1.35]
    for r in updated:
        if r.label not in {"main_wall", "balcony", "parapet_wall"}:
            continue
        mask = _polygon_mask(r, w, h)
        ys, xs = np.where(mask > 0)
        if len(xs) < 100:
            continue
        x_span = max(1.0, float(xs.max() - xs.min()))
        # Linear fit depth vs normalized horizontal x across polygon
        x_norm = (xs - xs.min()) / x_span
        d_vals = depth_norm[ys, xs]
        if len(x_norm) > 2000:
            step = len(x_norm) // 2000
            x_norm = x_norm[::step]
            d_vals = d_vals[::step]
        slope = float(np.polyfit(x_norm, d_vals, 1)[0])
        # Convert mild horizontal depth gradient into bounded foreshortening factor
        tilt_factor = 1.0 + min(0.35, max(0.0, abs(slope) * 0.65))
        r.tilt_factor = round(tilt_factor, 2)

    return depth_norm, updated


def encode_depth_colormap_data_url(depth_norm: np.ndarray) -> str:
    import base64

    vis = np.clip(depth_norm * 255.0, 0, 255).astype(np.uint8)
    color = cv2.applyColorMap(vis, cv2.COLORMAP_INFERNO)
    ok, buf = cv2.imencode(".jpg", color, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if not ok:
        return ""
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"
