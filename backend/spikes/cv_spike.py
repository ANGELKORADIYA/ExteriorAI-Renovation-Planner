"""Phase 1 CV Spike: benchmark Depth Anything V2 Small, SegFormer ADE20K, and SAM 2 Tiny on CPU."""
from __future__ import annotations

import os
import time
from pathlib import Path

import cv2
import httpx
import numpy as np
import torch
from PIL import Image
from transformers import (
    AutoImageProcessor,
    AutoModelForDepthEstimation,
    SegformerForSemanticSegmentation,
    SegformerImageProcessor,
)

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"
OUT_DIR = Path(__file__).resolve().parent / "out"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)


def fetch_public_house_samples() -> list[Path]:
    """Fetch public-domain / CC residential house exterior photos if reachable, else synthesize."""
    existing = sorted(SAMPLES_DIR.glob("*.jpg"))
    if len(existing) >= 1:
        return existing

    # Try Wikimedia Commons REST / API safely; never crash on non-JSON
    headers = {"User-Agent": "Mozilla/5.0 (compatible; ExteriorRenovationSpike/1.0)"}
    saved: list[Path] = []
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True, headers=headers) as client:
            r = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": 6,
                    "gsrsearch": "suburban house exterior filetype:bitmap",
                    "gsrlimit": 5,
                    "prop": "imageinfo",
                    "iiprop": "url|mime",
                    "iiurlwidth": 1024,
                    "format": "json",
                },
            )
            if r.status_code == 200 and r.text.strip().startswith("{"):
                pages = r.json().get("query", {}).get("pages", {})
                for idx, page in enumerate(pages.values()):
                    info = (page.get("imageinfo") or [{}])[0]
                    thumb = info.get("thumburl") or info.get("url")
                    mime = info.get("mime", "")
                    if not thumb or "jpeg" not in mime:
                        continue
                    img_resp = client.get(thumb)
                    if img_resp.status_code == 200 and len(img_resp.content) > 30_000:
                        out_path = SAMPLES_DIR / f"house_{idx + 1}.jpg"
                        out_path.write_bytes(img_resp.content)
                        saved.append(out_path)
                        print(f"Downloaded {out_path.name} ({len(img_resp.content) // 1024} KB)")
                        if len(saved) >= 2:
                            break
            else:
                print(f"Wikimedia status={r.status_code}, len={len(r.text)}; using realistic synthetic facade.")
    except Exception as exc:
        print(f"Sample fetch skipped ({exc}); using realistic synthetic facade.")
    return saved


def benchmark_depth_anything(img_pil: Image.Image) -> np.ndarray:
    t0 = time.perf_counter()
    model_id = "depth-anything/Depth-Anything-V2-Small-hf"
    processor = AutoImageProcessor.from_pretrained(model_id)
    model = AutoModelForDepthEstimation.from_pretrained(model_id)
    model.eval()
    t_load = time.perf_counter() - t0

    t1 = time.perf_counter()
    inputs = processor(images=img_pil, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
        pred_depth = outputs.predicted_depth
    depth_up = torch.nn.functional.interpolate(
        pred_depth.unsqueeze(1),
        size=img_pil.size[::-1],
        mode="bicubic",
        align_corners=False,
    ).squeeze().cpu().numpy()
    t_inf = time.perf_counter() - t1
    print(f"[Depth Anything V2 Small] load={t_load:.2f}s, cpu_infer={t_inf:.2f}s, shape={depth_up.shape}")
    return depth_up


def benchmark_segformer(img_pil: Image.Image) -> np.ndarray:
    t0 = time.perf_counter()
    model_id = "nvidia/segformer-b1-finetuned-ade-512-512"
    processor = SegformerImageProcessor.from_pretrained(model_id)
    model = SegformerForSemanticSegmentation.from_pretrained(model_id)
    model.eval()
    t_load = time.perf_counter() - t0

    t1 = time.perf_counter()
    inputs = processor(images=img_pil, return_tensors="pt")
    with torch.no_grad():
        logits = model(**inputs).logits
    upsampled = torch.nn.functional.interpolate(
        logits,
        size=img_pil.size[::-1],
        mode="bilinear",
        align_corners=False,
    )
    seg_map = upsampled.argmax(dim=1).squeeze().cpu().numpy()
    t_inf = time.perf_counter() - t1

    unique_ids = np.unique(seg_map)
    id2label = model.config.id2label
    found = [id2label[int(i)] for i in unique_ids if int(i) in id2label]
    print(f"[SegFormer-B1 ADE20K] load={t_load:.2f}s, cpu_infer={t_inf:.2f}s, classes={found[:15]}")
    return seg_map


def benchmark_sam2_tiny(img_pil: Image.Image) -> None:
    try:
        from transformers import Sam2Model, Sam2Processor
    except Exception as exc:
        print(f"[SAM2] import failed: {exc}")
        return

    t0 = time.perf_counter()
    model_id = "facebook/sam2.1-hiera-tiny"
    processor = Sam2Processor.from_pretrained(model_id)
    model = Sam2Model.from_pretrained(model_id)
    model.eval()
    t_load = time.perf_counter() - t0

    w, h = img_pil.size
    boxes = [[[int(w * 0.2), int(h * 0.25), int(w * 0.8), int(h * 0.85)]]]
    t1 = time.perf_counter()
    inputs = processor(images=img_pil, input_boxes=boxes, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
    masks = processor.post_process_masks(
        outputs.pred_masks.cpu(),
        inputs["original_sizes"],
    )
    t_inf = time.perf_counter() - t1
    print(f"[SAM2.1-Hiera-Tiny] load={t_load:.2f}s, cpu_infer={t_inf:.2f}s, mask_shape={masks[0].shape}")


def main() -> None:
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    samples = fetch_public_house_samples()
    if not samples:
        print("Creating rich multi-zone synthetic exterior house facade for benchmark.")
        synth = np.full((720, 1080, 3), (232, 204, 172), dtype=np.uint8)  # sky blue BGR
        # Ground & driveway
        cv2.rectangle(synth, (0, 580), (1080, 720), (110, 120, 115), -1)
        # Main lower & upper facade walls
        cv2.rectangle(synth, (160, 210), (920, 580), (205, 198, 188), -1)
        # Roof overhang / fascia
        cv2.rectangle(synth, (130, 175), (950, 215), (70, 65, 62), -1)
        # Parapet wall on roof left
        cv2.rectangle(synth, (160, 140), (540, 180), (190, 184, 175), -1)
        # Balcony recessed area + railing
        cv2.rectangle(synth, (520, 250), (880, 385), (145, 140, 134), -1)
        cv2.rectangle(synth, (520, 335), (880, 385), (95, 110, 120), -1)
        # Two vertical front pillars
        cv2.rectangle(synth, (190, 385), (235, 580), (185, 178, 168), -1)
        cv2.rectangle(synth, (845, 385), (890, 580), (185, 178, 168), -1)
        # Windows
        cv2.rectangle(synth, (260, 245), (420, 355), (135, 155, 170), -1)
        cv2.rectangle(synth, (280, 420), (410, 520), (135, 155, 170), -1)
        cv2.rectangle(synth, (690, 420), (810, 520), (135, 155, 170), -1)
        # Main entrance door
        cv2.rectangle(synth, (505, 420), (585, 580), (65, 45, 35), -1)
        # Front gate on left
        cv2.rectangle(synth, (45, 470), (160, 580), (55, 60, 65), -1)
        p = SAMPLES_DIR / "synthetic_house.jpg"
        cv2.imwrite(str(p), synth)
        samples = [p]

    img_pil = Image.open(samples[0]).convert("RGB")
    print(f"Benchmarking on {samples[0].name} ({img_pil.size})")
    depth = benchmark_depth_anything(img_pil)
    seg = benchmark_segformer(img_pil)
    benchmark_sam2_tiny(img_pil)

    # Save visual diagnostics
    d_norm = cv2.normalize(depth, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    d_color = cv2.applyColorMap(d_norm, cv2.COLORMAP_INFERNO)
    cv2.imwrite(str(OUT_DIR / "spike_depth.jpg"), d_color)

    seg_vis = ((seg * 37) % 255).astype(np.uint8)
    seg_color = cv2.applyColorMap(seg_vis, cv2.COLORMAP_TURBO)
    cv2.imwrite(str(OUT_DIR / "spike_segformer.jpg"), seg_color)
    print("Saved spike outputs to", OUT_DIR)


if __name__ == "__main__":
    main()
