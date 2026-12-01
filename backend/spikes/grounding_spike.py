import os
import time
from pathlib import Path

import cv2
import torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

os.environ["HF_HUB_DISABLE_XET"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

img_path = Path(__file__).resolve().parent.parent.parent / "frontend" / "public" / "samples" / "sample_villa.jpg"
img = Image.open(img_path).convert("RGB")

t0 = time.perf_counter()
model_id = "IDEA-Research/grounding-dino-tiny"
proc = AutoProcessor.from_pretrained(model_id)
model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id).eval()
t_load = time.perf_counter() - t0

t1 = time.perf_counter()
text_queries = [["house wall", "window", "wooden door", "balcony", "pillar", "parapet wall", "metal gate", "roof overhang"]]
inputs = proc(images=img, text=text_queries, return_tensors="pt")
with torch.no_grad():
    out = model(**inputs)

res = proc.post_process_grounded_object_detection(
    out,
    inputs.input_ids,
    threshold=0.20,
    text_threshold=0.20,
    target_sizes=[img.size[::-1]],
)[0]
t_inf = time.perf_counter() - t1

print(f"GroundingDINO-Tiny load={t_load:.2f}s infer={t_inf:.2f}s detections={len(res['boxes'])}")
vis = cv2.imread(str(img_path))
for sc, lbl, bx in zip(res["scores"], res["text_labels"], res["boxes"]):
    x1, y1, x2, y2 = [int(round(float(v))) for v in bx]
    print(f" - {lbl} ({float(sc):.2f}) -> [{x1}, {y1}, {x2}, {y2}]")
    cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 165, 255), 2)
    cv2.putText(vis, f"{lbl} {float(sc):.2f}", (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 165, 255), 2)

out_path = Path(__file__).resolve().parent / "out" / "spike_grounding_dino.jpg"
cv2.imwrite(str(out_path), vis)
print("Saved", out_path)
