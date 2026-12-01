from __future__ import annotations

import os
from typing import Optional

import cv2
import httpx
import numpy as np

from app.models.schemas import DetectedRegion, MaterialAssignment
from app.services.catalog_service import get_material_by_id
from app.services.renderer_tier1 import _polygon_mask


def _build_renovation_prompt(
    regions: list[DetectedRegion],
    assignments: list[MaterialAssignment],
) -> str:
    region_map = {r.id: r for r in regions}
    edits: list[str] = []
    for assign in assignments:
        region = region_map.get(assign.region_id)
        mat = get_material_by_id(assign.material_id)
        if not region or not mat:
            continue
        color_hint = assign.custom_hex or mat["hex_color"]
        edits.append(
            f"remodel the {region.display_name} ({region.label.replace('_', ' ')}) "
            f"with {mat['name']} ({mat['category_label']}, finish {mat['finish']}, color {color_hint})"
        )

    edit_summary = "; ".join(edits) if edits else "modernize exterior facade paint and cladding"
    return (
        "Photorealistic architectural exterior renovation photograph of the exact same residential house. "
        f"Apply these specific updates: {edit_summary}. "
        "Strictly preserve the exact building geometry, camera angle, window positions and sizes, door frames, "
        "roofline, sky, trees, driveway, and natural daylight sun shadows. Realistic construction material joints and lighting."
    )


def _composite_inside_masks(
    original_bgr: np.ndarray,
    ai_bgr: np.ndarray,
    regions: list[DetectedRegion],
    assignments: list[MaterialAssignment],
) -> np.ndarray:
    """
    Lock unedited structure (windows, doors, sky, roofline, surroundings) to the original pixels
    and blend the AI-generated textures strictly inside the assigned renovation polygons.
    """
    h, w = original_bgr.shape[:2]
    if ai_bgr.shape[:2] != (h, w):
        ai_bgr = cv2.resize(ai_bgr, (w, h), interpolation=cv2.INTER_LANCZOS4)

    region_map = {r.id: r for r in regions}
    edit_mask = np.zeros((h, w), dtype=np.uint8)
    opening_mask = np.zeros((h, w), dtype=np.uint8)

    for r in regions:
        if r.label in {"window", "door"}:
            opening_mask = cv2.bitwise_or(opening_mask, _polygon_mask(r, w, h))

    for assign in assignments:
        region = region_map.get(assign.region_id)
        if not region:
            continue
        m = _polygon_mask(region, w, h)
        if region.label == "main_wall":
            m = cv2.bitwise_and(m, cv2.bitwise_not(opening_mask))
        edit_mask = cv2.bitwise_or(edit_mask, m)

    if int(np.count_nonzero(edit_mask)) < 16:
        return ai_bgr

    alpha = cv2.GaussianBlur(edit_mask.astype(np.float32) / 255.0, (9, 9), 0)[..., None]
    blended = original_bgr.astype(np.float32) * (1.0 - alpha) + ai_bgr.astype(np.float32) * alpha
    return np.clip(blended, 0, 255).astype(np.uint8)


async def render_with_cloudflare_flux(
    image_bgr: np.ndarray,
    regions: list[DetectedRegion],
    assignments: list[MaterialAssignment],
) -> tuple[Optional[np.ndarray], str]:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    model_id = os.getenv("CF_IMAGE_EDIT_MODEL", "@cf/black-forest-labs/flux-2-klein-4b").strip()

    if not account_id or not api_token:
        return None, "cf_unconfigured"

    h, w = image_bgr.shape[:2]
    # Keep target size a clean multiple of 64 up to 1024px for flux-2-klein neuron efficiency
    scale = min(1024.0 / max(w, h), 1.0)
    target_w = max(512, int(round((w * scale) / 64.0)) * 64)
    target_h = max(512, int(round((h * scale) / 64.0)) * 64)
    resized = cv2.resize(image_bgr, (target_w, target_h), interpolation=cv2.INTER_AREA)

    ok, buf = cv2.imencode(".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        return None, "cf_encode_failed"

    prompt = _build_renovation_prompt(regions, assignments)
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            files = {
                "input_image_0": ("house.jpg", buf.tobytes(), "image/jpeg"),
            }
            data = {
                "prompt": prompt,
                "width": str(target_w),
                "height": str(target_h),
            }
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_token}"},
                data=data,
                files=files,
            )
            if resp.status_code != 200:
                return None, f"cf_http_{resp.status_code}: {resp.text[:200]}"

            content_type = resp.headers.get("content-type", "")
            if "application/json" in content_type:
                payload = resp.json()
                b64_img = payload.get("result", {}).get("image")
                if not b64_img:
                    return None, "cf_empty_json_image"
                import base64

                img_bytes = base64.b64decode(b64_img)
            else:
                img_bytes = resp.content

            arr = np.frombuffer(img_bytes, dtype=np.uint8)
            ai_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if ai_bgr is None:
                return None, "cf_decode_failed"

            locked = _composite_inside_masks(image_bgr, ai_bgr, regions, assignments)
            return locked, f"cloudflare:{model_id}"
    except Exception as exc:
        return None, f"cf_error:{exc}"
