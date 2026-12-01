from __future__ import annotations

import threading
import uuid
from typing import Any

import cv2
import numpy as np
import torch
from PIL import Image

from app.models.schemas import DetectedRegion, Point2D, RegionLabel, ValidationReport
from app.services.gemini_service import analyze_with_gemini, box_to_polygon

_SEG_LOCK = threading.Lock()
_SAM2_PROC = None
_SAM2_MODEL = None
_SEGFORMER_PROC = None
_SEGFORMER_MODEL = None
_GDINO_PROC = None
_GDINO_MODEL = None


def _get_sam2():
    global _SAM2_PROC, _SAM2_MODEL
    if _SAM2_MODEL is not None:
        return _SAM2_PROC, _SAM2_MODEL
    with _SEG_LOCK:
        if _SAM2_MODEL is None:
            from transformers import Sam2Model, Sam2Processor

            model_id = "facebook/sam2.1-hiera-tiny"
            _SAM2_PROC = Sam2Processor.from_pretrained(model_id)
            _SAM2_MODEL = Sam2Model.from_pretrained(model_id)
            _SAM2_MODEL.eval()
    return _SAM2_PROC, _SAM2_MODEL


def _get_segformer():
    global _SEGFORMER_PROC, _SEGFORMER_MODEL
    if _SEGFORMER_MODEL is not None:
        return _SEGFORMER_PROC, _SEGFORMER_MODEL
    with _SEG_LOCK:
        if _SEGFORMER_MODEL is None:
            from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor

            model_id = "nvidia/segformer-b1-finetuned-ade-512-512"
            _SEGFORMER_PROC = SegformerImageProcessor.from_pretrained(model_id)
            _SEGFORMER_MODEL = SegformerForSemanticSegmentation.from_pretrained(model_id)
            _SEGFORMER_MODEL.eval()
    return _SEGFORMER_PROC, _SEGFORMER_MODEL


def _get_grounding_dino():
    global _GDINO_PROC, _GDINO_MODEL
    if _GDINO_MODEL is not None:
        return _GDINO_PROC, _GDINO_MODEL
    with _SEG_LOCK:
        if _GDINO_MODEL is None:
            from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

            model_id = "IDEA-Research/grounding-dino-tiny"
            _GDINO_PROC = AutoProcessor.from_pretrained(model_id)
            _GDINO_MODEL = AutoModelForZeroShotObjectDetection.from_pretrained(model_id)
            _GDINO_MODEL.eval()
    return _GDINO_PROC, _GDINO_MODEL


def _mask_to_polygon(
    mask_u8: np.ndarray, width: int, height: int, min_area_ratio: float = 0.002
) -> list[Point2D]:
    contours, _ = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []
    largest = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(largest)
    if area < (width * height * min_area_ratio):
        return []
    peri = cv2.arcLength(largest, True)
    approx = cv2.approxPolyDP(largest, 0.0045 * peri, True)
    if len(approx) < 3:
        x, y, bw, bh = cv2.boundingRect(largest)
        return [
            Point2D(x=round(x / width, 4), y=round(y / height, 4)),
            Point2D(x=round((x + bw) / width, 4), y=round(y / height, 4)),
            Point2D(x=round((x + bw) / width, 4), y=round((y + bh) / height, 4)),
            Point2D(x=round(x / width, 4), y=round((y + bh) / height, 4)),
        ]
    return [
        Point2D(
            x=round(max(0.0, min(1.0, float(pt[0]) / width)), 4),
            y=round(max(0.0, min(1.0, float(pt[1]) / height)), 4),
        )
        for pt in approx[:, 0, :]
    ]


def _refine_boxes_with_sam2(
    image_rgb: np.ndarray,
    boxes_px: list[list[int]],
) -> list[np.ndarray]:
    if not boxes_px:
        return []
    proc, model = _get_sam2()
    pil_img = Image.fromarray(image_rgb)
    inputs = proc(images=pil_img, input_boxes=[boxes_px], return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
    post = proc.post_process_masks(outputs.pred_masks.cpu(), inputs["original_sizes"])
    iou_scores = outputs.iou_scores.cpu()
    masks_tensor = post[0]
    results: list[np.ndarray] = []
    for idx in range(masks_tensor.shape[0]):
        best_mask_idx = int(iou_scores[0, idx].argmax())
        m = (masks_tensor[idx, best_mask_idx].numpy() > 0.0).astype(np.uint8) * 255
        results.append(m)
    return results


def segment_point_to_polygon(
    image_bgr: np.ndarray,
    x_norm: float,
    y_norm: float,
) -> list[Point2D]:
    """Click-to-segment helper powered by SAM2.1 Tiny for interactive user region addition."""
    h, w = image_bgr.shape[:2]
    px = max(1, min(w - 2, int(round(x_norm * w))))
    py = max(1, min(h - 2, int(round(y_norm * h))))
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    try:
        proc, model = _get_sam2()
        pil_img = Image.fromarray(image_rgb)
        inputs = proc(
            images=pil_img,
            input_points=[[[[px, py]]]],
            input_labels=[[[1]]],
            return_tensors="pt",
        )
        with torch.no_grad():
            outputs = model(**inputs)
        post = proc.post_process_masks(outputs.pred_masks.cpu(), inputs["original_sizes"])
        best_idx = int(outputs.iou_scores.cpu()[0, 0].argmax())
        mask = (post[0][0, best_idx].numpy() > 0.0).astype(np.uint8) * 255
        poly = _mask_to_polygon(mask, w, h, min_area_ratio=0.001)
        if len(poly) >= 3:
            return poly
    except Exception:
        pass

    dx, dy = 0.08, 0.08
    return [
        Point2D(x=round(max(0.0, x_norm - dx), 4), y=round(max(0.0, y_norm - dy), 4)),
        Point2D(x=round(min(1.0, x_norm + dx), 4), y=round(max(0.0, y_norm - dy), 4)),
        Point2D(x=round(min(1.0, x_norm + dx), 4), y=round(min(1.0, y_norm + dy), 4)),
        Point2D(x=round(max(0.0, x_norm - dx), 4), y=round(min(1.0, y_norm + dy), 4)),
    ]


def _box_iou(a: list[int], b: list[int]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / float(area_a + area_b - inter)


def _map_gdino_label(text_lbl: str) -> tuple[RegionLabel, str] | None:
    t = text_lbl.lower()
    if "door" in t:
        return "door", "Entrance Door"
    if "parapet" in t:
        return "parapet_wall", "Parapet Wall"
    if "window" in t:
        return "window", "Window"
    if "balcony" in t:
        return "balcony", "Balcony / Railing"
    if "pillar" in t:
        return "pillar", "Structural Pillar"
    if "gate" in t:
        return "gate", "Entrance Gate"
    if "roof" in t:
        return "roof_edge", "Roof Overhang / Edge"
    if "wall" in t:
        return "main_wall", "Main Wall"
    return None


def _local_grounded_sam2_regions(image_rgb: np.ndarray) -> list[DetectedRegion]:
    """
    Zero-API-key CPU Grounded-SAM-2 + SegFormer architectural fallback:
      - SegFormer-B1 isolates the primary building facade silhouette (`main_wall`)
      - GroundingDINO-Tiny localizes windows, doors, pillars, parapets, balconies, gates, roof edges
      - Per-class NMS deduplicates boxes and SAM2.1-Tiny snaps masks to pixel edges
    """
    h, w = image_rgb.shape[:2]
    pil_img = Image.fromarray(image_rgb)
    regions: list[DetectedRegion] = []

    # 1. SegFormer primary house footprint (isolate main house from side neighbors & subtract sky)
    house_bbox = [int(w * 0.08), int(h * 0.08), int(w * 0.92), int(h * 0.92)]
    sky_mask = np.zeros((h, w), dtype=np.uint8)
    try:
        sf_proc, sf_model = _get_segformer()
        sf_inputs = sf_proc(images=pil_img, return_tensors="pt")
        with torch.no_grad():
            logits = sf_model(**sf_inputs).logits
        seg_map = (
            torch.nn.functional.interpolate(logits, size=(h, w), mode="bilinear", align_corners=False)
            .argmax(dim=1)
            .squeeze()
            .cpu()
            .numpy()
        )
        id2label = sf_model.config.id2label
        sky_ids = [int(cid) for cid, name in id2label.items() if "sky" in name.lower()]
        if sky_ids:
            sky_mask = np.isin(seg_map, sky_ids).astype(np.uint8) * 255

        bldg_ids = [
            int(cid)
            for cid, name in id2label.items()
            if any(k in name.lower() for k in ("building", "house", "wall"))
        ]
        bldg_mask = np.isin(seg_map, bldg_ids).astype(np.uint8) * 255
        # Break compound-wall bridges connecting neighboring houses cleanly
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(29, int(w * 0.035)), max(29, int(h * 0.035))))
        separated = cv2.morphologyEx(bldg_mask, cv2.MORPH_OPEN, kernel)
        num_cc, labels_cc, stats, _ = cv2.connectedComponentsWithStats(separated)
        best_cc = None
        best_score = 0.0
        for cc_idx in range(1, num_cc):
            area = int(stats[cc_idx, cv2.CC_STAT_AREA])
            if area < (w * h * 0.05):
                continue
            cx = stats[cc_idx, cv2.CC_STAT_LEFT] + stats[cc_idx, cv2.CC_STAT_WIDTH] / 2.0
            center_bias = max(0.05, 1.0 - 2.2 * abs(cx / w - 0.5))
            score = area * center_bias
            if score > best_score:
                best_score = score
                best_cc = cc_idx
        if best_cc is not None:
            core_mask = (labels_cc == best_cc).astype(np.uint8) * 255
            # Restrict horizontal reach to the primary house core plus tight wall edge margin
            cx1 = int(stats[best_cc, cv2.CC_STAT_LEFT])
            cw = int(stats[best_cc, cv2.CC_STAT_WIDTH])
            dil_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(11, int(w * 0.015)), max(11, int(h * 0.015))))
            main_mask = cv2.bitwise_and(cv2.dilate(core_mask, dil_kernel), bldg_mask)
            # Clip horizontally so side neighbors separated by gaps never re-attach
            clip_x1 = max(0, cx1 - int(w * 0.03))
            clip_x2 = min(w, cx1 + cw + int(w * 0.03))
            clip_mask = np.zeros_like(main_mask)
            clip_mask[:, clip_x1:clip_x2] = 255
            main_mask = cv2.bitwise_and(main_mask, clip_mask)
            main_mask = cv2.bitwise_and(main_mask, cv2.bitwise_not(sky_mask))
            x, y, bw, bh = cv2.boundingRect(main_mask)
            pad_x, pad_y = int(w * 0.04), int(h * 0.04)
            house_bbox = [
                max(0, x - pad_x),
                max(0, y - pad_y),
                min(w, x + bw + pad_x),
                min(h, y + bh + pad_y),
            ]
            main_poly = _mask_to_polygon(main_mask, w, h, min_area_ratio=0.03)
            if len(main_poly) >= 3:
                regions.append(
                    DetectedRegion(
                        id=f"main_wall_1_{uuid.uuid4().hex[:4]}",
                        label="main_wall",
                        display_name="Main Facade Wall",
                        polygon=main_poly,
                        confidence=0.84,
                    )
                )
    except Exception:
        pass

    # 2. GroundingDINO-Tiny open-vocabulary component localization
    gd_proc, gd_model = _get_grounding_dino()
    text_queries = [[
        "window",
        "wooden door",
        "balcony",
        "pillar",
        "parapet wall",
        "metal gate",
        "roof overhang",
    ]]
    gd_inputs = gd_proc(images=pil_img, text=text_queries, return_tensors="pt")
    with torch.no_grad():
        gd_out = gd_model(**gd_inputs)
    gd_res = gd_proc.post_process_grounded_object_detection(
        gd_out,
        gd_inputs.input_ids,
        threshold=0.22,
        text_threshold=0.22,
        target_sizes=[(h, w)],
    )[0]

    candidates: list[tuple[float, RegionLabel, str, list[int]]] = []
    for sc, lbl, bx in zip(gd_res["scores"], gd_res["text_labels"], gd_res["boxes"]):
        mapped = _map_gdino_label(lbl)
        if not mapped:
            continue
        arch_label, base_name = mapped
        x1, y1, x2, y2 = [int(round(float(v))) for v in bx]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if (x2 - x1) < 16 or (y2 - y1) < 16:
            continue
        # Filter out neighbor-house fragments completely outside primary house footprint (except gates)
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        if arch_label != "gate" and not (
            house_bbox[0] <= cx <= house_bbox[2] and house_bbox[1] <= cy <= house_bbox[3]
        ):
            continue
        # Keep roof_edge tight to the upper overhang band rather than covering entire facade
        if arch_label == "roof_edge" and (y2 - y1) > h * 0.28:
            y2 = y1 + int(h * 0.14)
        # Prevent giant bogus balcony/parapet boxes from swallowing an entire facade
        box_area = (x2 - x1) * (y2 - y1)
        if arch_label in {"balcony", "parapet_wall"} and (
            box_area > (w * h * 0.24) or (arch_label == "balcony" and float(sc) < 0.26)
        ):
            continue
        candidates.append((float(sc), arch_label, base_name, [x1, y1, x2, y2]))

    # Deduplicate same-class overlaps AND suppress balcony false positives overlapping windows
    candidates.sort(key=lambda item: item[0], reverse=True)
    kept: list[tuple[float, RegionLabel, str, list[int]]] = []
    for cand in candidates:
        same_class_dup = any(
            k[1] == cand[1] and _box_iou(k[3], cand[3]) > 0.42
            for k in kept
        )
        window_balcony_conflict = cand[1] == "balcony" and any(
            k[1] == "window" and _box_iou(k[3], cand[3]) > 0.42
            for k in kept
        )
        if same_class_dup or window_balcony_conflict:
            continue
        kept.append(cand)
        if len(kept) >= 16:
            break

    # 3. Refine kept boxes with SAM 2.1 Tiny
    boxes_px = [k[3] for k in kept]
    try:
        sam_masks = _refine_boxes_with_sam2(image_rgb, boxes_px)
    except Exception:
        sam_masks = []

    counts: dict[str, int] = {}
    for idx, (sc, arch_label, base_name, bx) in enumerate(kept):
        counts[arch_label] = counts.get(arch_label, 0) + 1
        poly: list[Point2D] = []
        if idx < len(sam_masks):
            refined_mask = cv2.bitwise_and(sam_masks[idx], cv2.bitwise_not(sky_mask))
            poly = _mask_to_polygon(refined_mask, w, h, min_area_ratio=0.001)
        if len(poly) < 3:
            poly = [
                Point2D(x=round(bx[0] / w, 4), y=round(bx[1] / h, 4)),
                Point2D(x=round(bx[2] / w, 4), y=round(bx[1] / h, 4)),
                Point2D(x=round(bx[2] / w, 4), y=round(bx[3] / h, 4)),
                Point2D(x=round(bx[0] / w, 4), y=round(bx[3] / h, 4)),
            ]
        regions.append(
            DetectedRegion(
                id=f"{arch_label}_{counts[arch_label]}_{uuid.uuid4().hex[:4]}",
                label=arch_label,
                display_name=f"{base_name} #{counts[arch_label]}",
                polygon=poly,
                confidence=round(min(0.95, sc + 0.35), 2),
            )
        )

    if not any(r.label == "main_wall" for r in regions):
        regions.insert(
            0,
            DetectedRegion(
                id=f"main_wall_1_{uuid.uuid4().hex[:4]}",
                label="main_wall",
                display_name="Main Facade Wall",
                polygon=[
                    Point2D(x=0.15, y=0.2),
                    Point2D(x=0.85, y=0.2),
                    Point2D(x=0.85, y=0.82),
                    Point2D(x=0.15, y=0.82),
                ],
                confidence=0.5,
            ),
        )
    return regions


def detect_and_segment_exterior(
    image_bgr: np.ndarray,
    image_bytes: bytes,
    base_validation: ValidationReport,
) -> tuple[ValidationReport, list[DetectedRegion], str]:
    """
    Hybrid detection pipeline:
      1) Primary: Gemini 3.8 Flash / 3.5 Flash-Lite semantic validation + 8-class boxes -> SAM 2.1 Tiny
      2) Offline / Zero-Key Fallback: Local SegFormer Building + GroundingDINO-Tiny + SAM 2.1 Tiny
    """
    h, w = image_bgr.shape[:2]
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    validation = base_validation.model_copy(deep=True)

    gemini_payload, gemini_status = analyze_with_gemini(image_bytes, mime_type="image/jpeg")
    if gemini_payload is not None:
        validation.is_building_exterior = gemini_payload.is_building_exterior
        validation.estimated_floors = gemini_payload.estimated_floors
        validation.facade_angle_deg = gemini_payload.facade_angle_deg
        validation.provider = f"opencv+{gemini_status}"

        if not gemini_payload.is_building_exterior:
            validation.usable = False
            validation.warning_level = "rejected"
            validation.quality_score = min(validation.quality_score, 25)
            validation.issues.append("Uploaded photo does not appear to show a residential building exterior.")
            validation.user_guidance = (
                gemini_payload.user_guidance
                or "Please upload a clear daylight exterior photo of your house facade."
            )
            return validation, [], gemini_status

        if gemini_payload.occlusion_pct > 55:
            validation.issues.append(
                f"Heavy foreground occlusion (~{gemini_payload.occlusion_pct}% blocked by trees/objects)."
            )
            validation.warning_level = "caution"
            validation.quality_score = min(validation.quality_score, 62)

        if gemini_payload.user_guidance and gemini_payload.warning_level != "none":
            validation.user_guidance = gemini_payload.user_guidance

        boxes_px: list[list[int]] = []
        valid_gemini_boxes = []
        for b in gemini_payload.regions:
            x1 = max(0, min(w - 2, int(b.xmin / 1000.0 * w)))
            y1 = max(0, min(h - 2, int(b.ymin / 1000.0 * h)))
            x2 = max(x1 + 4, min(w, int(b.xmax / 1000.0 * w)))
            y2 = max(y1 + 4, min(h, int(b.ymax / 1000.0 * h)))
            boxes_px.append([x1, y1, x2, y2])
            valid_gemini_boxes.append(b)

        sam_masks: list[np.ndarray] = []
        seg_provider = f"{gemini_status}_boxes"
        try:
            sam_masks = _refine_boxes_with_sam2(image_rgb, boxes_px)
            seg_provider = f"{gemini_status}+sam2.1-tiny"
        except Exception:
            sam_masks = []

        regions: list[DetectedRegion] = []
        for idx, b in enumerate(valid_gemini_boxes):
            poly = box_to_polygon(b)
            if idx < len(sam_masks):
                refined_poly = _mask_to_polygon(sam_masks[idx], w, h, min_area_ratio=0.001)
                if len(refined_poly) >= 3:
                    poly = refined_poly
            regions.append(
                DetectedRegion(
                    id=f"{b.label}_{idx + 1}_{uuid.uuid4().hex[:4]}",
                    label=b.label,
                    display_name=b.display_name,
                    polygon=poly,
                    confidence=b.confidence,
                )
            )
        return validation, regions, seg_provider

    # Local Grounded-SAM-2 Fallback (SegFormer + GroundingDINO-Tiny + SAM2.1-Tiny)
    try:
        regions = _local_grounded_sam2_regions(image_rgb)
        return validation, regions, "grounded-sam2-cpu"
    except Exception as exc:
        fallback = [
            DetectedRegion(
                id="main_wall_1",
                label="main_wall",
                display_name="Main Facade Wall (Adjust Polygon)",
                polygon=[
                    Point2D(x=0.15, y=0.22),
                    Point2D(x=0.85, y=0.22),
                    Point2D(x=0.85, y=0.82),
                    Point2D(x=0.15, y=0.82),
                ],
                confidence=0.4,
            )
        ]
        return validation, fallback, f"manual_fallback:{exc}"
