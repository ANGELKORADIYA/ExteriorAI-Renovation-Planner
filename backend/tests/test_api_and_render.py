from __future__ import annotations

import io

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import DetectedRegion, MaterialAssignment, Point2D
from app.services.renderer_tier1 import render_tier1_preview


def _make_sample_house_bytes() -> bytes:
    synth = np.full((720, 1080, 3), (232, 204, 172), dtype=np.uint8)
    cv2.rectangle(synth, (0, 580), (1080, 720), (110, 120, 115), -1)
    cv2.rectangle(synth, (160, 210), (920, 580), (205, 198, 188), -1)
    cv2.rectangle(synth, (260, 245), (420, 355), (135, 155, 170), -1)
    cv2.rectangle(synth, (505, 420), (585, 580), (65, 45, 35), -1)
    # Add realistic texture noise so sharpness score passes Laplacian check
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 6.0, synth.shape).astype(np.int16)
    synth = np.clip(synth.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", synth)
    assert ok
    return buf.tobytes()


def test_health_and_catalog():
    client = TestClient(app)
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    cat = client.get("/api/catalog")
    assert cat.status_code == 200
    cats = {m["category"] for m in cat.json()["materials"]}
    assert {
        "paint",
        "stone_cladding",
        "tiles",
        "texture_finish",
        "glass_railing",
        "metal_railing",
        "panels",
    }.issubset(cats)


def test_rejects_tiny_blurry_image():
    client = TestClient(app)
    tiny = np.zeros((150, 150, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", tiny)
    assert ok
    resp = client.post(
        "/api/analyze",
        files={"file": ("tiny.jpg", io.BytesIO(buf.tobytes()), "image/jpeg")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["validation"]["usable"] is False
    assert body["validation"]["warning_level"] == "rejected"


def test_tier1_renderer_changes_only_target_regions():
    raw = _make_sample_house_bytes()
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    regions = [
        DetectedRegion(
            id="w1",
            label="main_wall",
            display_name="Wall",
            polygon=[
                Point2D(x=0.15, y=0.3),
                Point2D(x=0.85, y=0.3),
                Point2D(x=0.85, y=0.8),
                Point2D(x=0.15, y=0.8),
            ],
        ),
        DetectedRegion(
            id="win1",
            label="window",
            display_name="Window",
            polygon=[
                Point2D(x=0.24, y=0.34),
                Point2D(x=0.39, y=0.34),
                Point2D(x=0.39, y=0.49),
                Point2D(x=0.24, y=0.49),
            ],
        ),
    ]
    out = render_tier1_preview(
        img,
        regions,
        [MaterialAssignment(region_id="w1", material_id="stone_std_slate")],
        px_per_ft=30.0,
    )
    assert out.shape == img.shape
    # Sky region at top-left should remain pixel-identical
    assert np.array_equal(img[20:60, 20:60], out[20:60, 20:60])
    # Center of window should remain protected (not overwritten by slate stone)
    assert np.mean(np.abs(img[290:320, 310:360].astype(float) - out[290:320, 310:360].astype(float))) < 2.0
    # Wall region should show visible texture/color update
    assert np.mean(np.abs(img[400:460, 620:700].astype(float) - out[400:460, 620:700].astype(float))) > 20.0


def test_full_api_estimate_preview_and_project_roundtrip(tmp_path, monkeypatch):
    from app.services import project_store

    monkeypatch.setattr(project_store, "LOCAL_PROJECTS_DIR", tmp_path)
    client = TestClient(app)

    raw = _make_sample_house_bytes()
    import base64

    b64_url = f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"
    regions = [
        {
            "id": "wall_1",
            "label": "main_wall",
            "display_name": "Main Wall",
            "polygon": [
                {"x": 0.15, "y": 0.3},
                {"x": 0.85, "y": 0.3},
                {"x": 0.85, "y": 0.8},
                {"x": 0.15, "y": 0.8},
            ],
        }
    ]
    assignments = [{"region_id": "wall_1", "material_id": "paint_std_terracotta"}]

    prev = client.post(
        "/api/preview-tier1",
        json={
            "image_data_url": b64_url,
            "regions": regions,
            "assignments": assignments,
            "pixels_per_foot": 28.0,
            "mode": "tier1",
        },
    )
    assert prev.status_code == 200
    assert prev.json()["image_data_url"].startswith("data:image/jpeg;base64,")

    est = client.post(
        "/api/estimate",
        json={
            "image_width": 1080,
            "image_height": 720,
            "regions": regions,
            "calibration": {"mode": "floor_count", "pixels_per_foot": 28.0},
            "assignments": assignments,
            "currency": "INR",
        },
    )
    assert est.status_code == 200
    assert est.json()["grand_total"] > 0

    saved = client.post(
        "/api/projects",
        json={"data": {"title": "Test Villa", "grand_total": est.json()["grand_total"]}},
    )
    assert saved.status_code == 200
    pid = saved.json()["id"]
    loaded = client.get(f"/api/projects/{pid}")
    assert loaded.status_code == 200
    assert loaded.json()["data"]["title"] == "Test Villa"

