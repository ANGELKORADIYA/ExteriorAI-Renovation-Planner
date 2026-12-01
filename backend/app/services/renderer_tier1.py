from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import DetectedRegion, MaterialAssignment
from app.services.catalog_service import get_material_by_id


def _hex_to_bgr(hex_str: str) -> tuple[int, int, int]:
    cleaned = hex_str.lstrip("#")
    if len(cleaned) != 6:
        return (180, 180, 180)
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    return (b, g, r)


def _generate_procedural_texture(
    pattern_type: str,
    base_bgr: tuple[int, int, int],
    tile_w: int = 256,
    tile_h: int = 256,
    px_per_ft: float = 30.0,
) -> np.ndarray:
    """Create a physically scaled seamless architectural texture tile in BGR."""
    rng = np.random.default_rng(42)
    b, g, r = base_bgr
    tex = np.full((tile_h, tile_w, 3), (b, g, r), dtype=np.float32)

    if pattern_type == "stone_strip":
        # Horizontal staggered natural stone courses (~4-6 inch strip height)
        row_h = max(10, int(round(px_per_ft * 0.42)))
        y = 0
        row_idx = 0
        while y < tile_h:
            rh = max(8, row_h + int(rng.integers(-2, 3)))
            y2 = min(tile_h, y + rh)
            x = -(row_idx % 2) * max(16, int(px_per_ft * 0.8))
            while x < tile_w:
                bw = max(22, int(px_per_ft * rng.uniform(0.9, 1.8)))
                x1, x2 = max(0, x), min(tile_w, x + bw)
                shade = rng.uniform(0.84, 1.15)
                warm = float(rng.uniform(-4.0, 4.0))
                block_col = np.clip(
                    np.array([b, g, r], dtype=np.float32) * shade + np.array([-warm * 0.4, 0.0, warm]),
                    0,
                    255,
                )
                if x2 > x1 and y2 > y:
                    tex[y:y2, x1:x2] = block_col
                    # Subtle monochromatic natural rock grain
                    grain = rng.normal(0, 4.0, (y2 - y, x2 - x1, 1))
                    tex[y:y2, x1:x2] = np.clip(tex[y:y2, x1:x2] + grain, 0, 255)
                    # Dark mortar shadow seam
                    tex[max(0, y2 - 2):y2, x1:x2] *= 0.60
                    if x1 > 0:
                        tex[y:y2, x1:min(tile_w, x1 + 2)] *= 0.64
                x += bw
            y = y2
            row_idx += 1

    elif pattern_type == "brick_tile":
        row_h = max(12, int(round(px_per_ft * 0.5)))
        brick_w = max(24, int(round(px_per_ft * 1.0)))
        mortar_col = np.clip(np.array([b, g, r]) * 0.65 + 45, 0, 255)
        for row_idx, y in enumerate(range(0, tile_h, row_h)):
            y2 = min(tile_h, y + row_h)
            offset = (row_idx % 2) * (brick_w // 2)
            for x in range(-offset, tile_w, brick_w):
                x1, x2 = max(0, x), min(tile_w, x + brick_w)
                if x2 <= x1:
                    continue
                shade = rng.uniform(0.88, 1.12)
                tex[y:y2, x1:x2] = np.clip(np.array([b, g, r]) * shade, 0, 255)
                tex[max(0, y2 - 2):y2, x1:x2] = mortar_col
                tex[y:y2, x1:min(tile_w, x1 + 2)] = mortar_col

    elif pattern_type == "wood_louver":
        slat_w = max(6, int(round(px_per_ft * 0.35)))
        for x in range(0, tile_w, slat_w):
            x2 = min(tile_w, x + slat_w)
            shade = rng.uniform(0.88, 1.10)
            tex[:, x:x2] = np.clip(np.array([b, g, r]) * shade, 0, 255)
            # Vertical wood grain streaks
            streak = rng.normal(0, 4.0, (1, x2 - x, 1))
            tex[:, x:x2] = np.clip(tex[:, x:x2] + streak, 0, 255)
            # Crisp dark shadow gap between louver flutes
            tex[:, max(0, x2 - max(2, slat_w // 5)):x2] *= 0.50

    elif pattern_type == "acp_panel":
        panel_h = max(28, int(round(px_per_ft * 2.0)))
        panel_w = max(48, int(round(px_per_ft * 4.0)))
        # Slight metallic sheen gradient
        grad = np.linspace(0.95, 1.06, tile_h, dtype=np.float32)[:, None, None]
        tex = np.clip(tex * grad, 0, 255)
        for y in range(0, tile_h, panel_h):
            tex[y:min(tile_h, y + 2), :] *= 0.55
        for x in range(0, tile_w, panel_w):
            tex[:, x:min(tile_w, x + 2)] *= 0.55

    elif pattern_type == "concrete_grain":
        noise = rng.normal(0, 7.5, (tile_h, tile_w, 1))
        blur_noise = cv2.GaussianBlur(rng.normal(0, 10.0, (tile_h, tile_w)), (15, 15), 0)[..., None]
        tex = np.clip(tex + noise + blur_noise, 0, 255)

    return np.clip(tex, 0, 255).astype(np.uint8)


def _polygon_mask(region: DetectedRegion, width: int, height: int) -> np.ndarray:
    mask = np.zeros((height, width), dtype=np.uint8)
    if len(region.polygon) < 3:
        return mask
    pts = np.array([[int(p.x * width), int(p.y * height)] for p in region.polygon], dtype=np.int32)
    cv2.fillPoly(mask, [pts], 255)
    return mask


def render_tier1_preview(
    image_bgr: np.ndarray,
    regions: list[DetectedRegion],
    assignments: list[MaterialAssignment],
    px_per_ft: float = 30.0,
) -> np.ndarray:
    """
    Fast, zero-GPU, 100% geometry-preserving exterior material renderer.
    Preserves original shadows/highlights via CIELAB luminance blending and
    overlays physically scaled architectural textures.
    """
    h, w = image_bgr.shape[:2]
    result = image_bgr.astype(np.float32).copy()
    region_map = {r.id: r for r in regions}

    # Build combined cutout mask (windows + doors) so paint/cladding stays crisp around frames
    opening_mask = np.zeros((h, w), dtype=np.uint8)
    for r in regions:
        if r.label in {"window", "door"}:
            opening_mask = cv2.bitwise_or(opening_mask, _polygon_mask(r, w, h))

    layer_order = {
        "main_wall": 0,
        "roof_edge": 1,
        "parapet_wall": 2,
        "balcony": 3,
        "pillar": 4,
        "gate": 5,
    }
    sorted_assignments = sorted(
        assignments,
        key=lambda a: layer_order.get(
            region_map[a.region_id].label if a.region_id in region_map else "main_wall",
            3,
        ),
    )

    for assign in sorted_assignments:
        region = region_map.get(assign.region_id)
        mat = get_material_by_id(assign.material_id)
        if not region or not mat:
            continue

        raw_mask = _polygon_mask(region, w, h)
        if region.label in {"main_wall", "balcony", "parapet_wall", "roof_edge"}:
            raw_mask = cv2.bitwise_and(raw_mask, cv2.bitwise_not(opening_mask))

        if int(np.count_nonzero(raw_mask)) < 16:
            continue

        # Feathered alpha mask for smooth architectural boundaries
        alpha = cv2.GaussianBlur(raw_mask.astype(np.float32) / 255.0, (5, 5), 0)[..., None]
        target_bgr = _hex_to_bgr(assign.custom_hex or mat["hex_color"])
        pattern_type = mat.get("pattern_type", "solid")

        if pattern_type == "glass_tint":
            # Translucent architectural glass tint + subtle diagonal specular highlight + top rail
            glass_layer = np.full_like(result, target_bgr, dtype=np.float32)
            yy, xx = np.mgrid[0:h, 0:w]
            sheen = (np.sin((xx + yy) * 0.02) * 0.5 + 0.5) * 28.0
            glass_layer = np.clip(glass_layer + sheen[..., None], 0, 255)
            blended = result * 0.42 + glass_layer * 0.58
            result = result * (1.0 - alpha) + blended * alpha

            # Draw sleek stainless top handrail along upper edge of polygon
            ys, xs = np.where(raw_mask > 0)
            if len(ys) > 0:
                pts = np.array([[int(p.x * w), int(p.y * h)] for p in region.polygon], dtype=np.int32)
                top_y = int(np.percentile(ys, 5))
                cv2.line(result, (int(xs.min()), top_y), (int(xs.max()), top_y), (210, 214, 220), max(2, int(px_per_ft * 0.08)))
            continue

        if pattern_type == "metal_bars":
            ys, xs = np.where(raw_mask > 0)
            if len(xs) > 0:
                bars = result.copy()
                spacing = max(6, int(px_per_ft * 0.4))
                bar_w = max(2, int(px_per_ft * 0.06))
                for x in range(int(xs.min()), int(xs.max()), spacing):
                    bars[:, x:min(w, x + bar_w)] = target_bgr
                # Top & bottom horizontal rails
                top_y, bot_y = int(np.percentile(ys, 6)), int(np.percentile(ys, 92))
                bars[max(0, top_y - bar_w):top_y + bar_w, :] = target_bgr
                bars[max(0, bot_y - bar_w):bot_y + bar_w, :] = target_bgr
                result = result * (1.0 - alpha) + bars * alpha
            continue

        # Convert target color to CIELAB for realistic luminance-preserving transfer
        target_patch = np.uint8([[list(target_bgr)]])
        target_lab = cv2.cvtColor(target_patch, cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)

        orig_lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        region_pixels = raw_mask > 0
        orig_L_mean = float(np.mean(orig_lab[:, :, 0][region_pixels])) + 1e-5

        if pattern_type == "solid":
            # Keep local shadows & wall texture while shifting chroma & gentle brightness toward target paint
            new_lab = orig_lab.copy()
            L_ratio = orig_lab[:, :, 0] / orig_L_mean
            target_L = float(target_lab[0])
            new_L = np.clip(orig_lab[:, :, 0] * 0.55 + (target_L * L_ratio) * 0.45, 18, 248)
            new_lab[:, :, 0] = new_L
            new_lab[:, :, 1] = target_lab[1] * 0.85 + orig_lab[:, :, 1] * 0.15
            new_lab[:, :, 2] = target_lab[2] * 0.85 + orig_lab[:, :, 2] * 0.15
            colored_bgr = cv2.cvtColor(np.clip(new_lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR).astype(np.float32)
            result = result * (1.0 - alpha) + colored_bgr * alpha
        else:
            # Tile seamless procedural material texture scaled to house pixels_per_foot
            tile = _generate_procedural_texture(pattern_type, target_bgr, tile_w=256, tile_h=256, px_per_ft=px_per_ft)
            reps_y = (h // 256) + 1
            reps_x = (w // 256) + 1
            tiled = np.tile(tile, (reps_y, reps_x, 1))[:h, :w].astype(np.float32)

            # Transfer original facade sun/eave shading onto the tiled texture
            shading = np.clip(orig_lab[:, :, 0] / orig_L_mean, 0.55, 1.35)[..., None]
            relit = np.clip(tiled * (0.35 + 0.65 * shading), 0, 255)
            result = result * (1.0 - alpha) + relit * alpha

    return np.clip(result, 0, 255).astype(np.uint8)
