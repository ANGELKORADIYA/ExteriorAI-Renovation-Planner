from __future__ import annotations

import json
import os
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.models.schemas import Point2D, RegionLabel


class GeminiRegionBox(BaseModel):
    label: RegionLabel
    display_name: str
    ymin: int = Field(ge=0, le=1000)
    xmin: int = Field(ge=0, le=1000)
    ymax: int = Field(ge=0, le=1000)
    xmax: int = Field(ge=0, le=1000)
    confidence: float = Field(ge=0.0, le=1.0, default=0.85)


class GeminiAnalysisPayload(BaseModel):
    is_building_exterior: bool
    usable: bool
    view_type: str = "front"
    occlusion_pct: int = Field(ge=0, le=100, default=0)
    warning_level: str = "none"
    user_guidance: str = ""
    estimated_floors: int = Field(ge=1, le=6, default=1)
    facade_angle_deg: float = Field(ge=-60.0, le=60.0, default=0.0)
    regions: list[GeminiRegionBox] = Field(default_factory=list)


ANALYSIS_PROMPT = """
You are an architectural computer-vision assistant analyzing a photo for an exterior house renovation and cost estimation app.

1. First evaluate image usability:
- Is this a genuine exterior view of a low-rise residential building (house, bungalow, villa, small apartment)? Set is_building_exterior=false for indoor rooms, close-up swatches, vehicles, landscapes without a clear building facade, or unrecognizable dark/blurry photos.
- Estimate occlusion_pct (0-100) from trees/cars/wires blocking the facade.
- Estimate number of visible residential stories (estimated_floors, 1-6) and approximate horizontal camera skew angle (facade_angle_deg, 0 = straight-on front elevation, 15-45 = oblique 3/4 view).
- Provide clear, friendly user_guidance if warning_level is "caution" or "rejected".

2. Detect and localize all major exterior architectural components using normalized [0..1000] coordinates (ymin, xmin, ymax, xmax) ONLY from these exact labels:
- "main_wall": primary exterior facade wall sections (can have multiple sections e.g. Ground Floor Main Wall, Upper Floor Facade Wall)
- "parapet_wall": roof/terrace parapet band or balcony low concrete edge wall
- "balcony": balcony deck, front parapet/railing zone, or recessed balcony bay
- "pillar": vertical structural columns/pillars supporting porch, portico, or overhang
- "window": exterior windows and glass frames
- "door": main entrance or balcony doors
- "gate": compound boundary wall gate or driveway entrance gate
- "roof_edge": visible roof fascia, eave, sloped roof edge, or pergola slab

Be thorough and avoid overlapping duplicate boxes of the exact same region. Return JSON matching the schema.
""".strip()


def analyze_with_gemini(image_bytes: bytes, mime_type: str = "image/jpeg") -> tuple[GeminiAnalysisPayload | None, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, "disabled_no_key"

    primary_model = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.8-flash").strip()
    fallback_model = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()

    client = genai.Client(api_key=api_key)
    image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

    for model_name in [primary_model, fallback_model]:
        if not model_name:
            continue
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[image_part, ANALYSIS_PROMPT],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=GeminiAnalysisPayload,
                    temperature=0.1,
                ),
            )
            raw_text = response.text or ""
            data = json.loads(raw_text)
            payload = GeminiAnalysisPayload.model_validate(data)
            return payload, model_name
        except Exception as exc:
            last_err = f"{model_name}: {exc}"
            continue

    return None, f"error:{last_err if 'last_err' in locals() else 'unknown'}"


def box_to_polygon(box: GeminiRegionBox) -> list[Point2D]:
    x1 = max(0.0, min(1.0, box.xmin / 1000.0))
    y1 = max(0.0, min(1.0, box.ymin / 1000.0))
    x2 = max(0.0, min(1.0, box.xmax / 1000.0))
    y2 = max(0.0, min(1.0, box.ymax / 1000.0))
    return [
        Point2D(x=round(x1, 4), y=round(y1, 4)),
        Point2D(x=round(x2, 4), y=round(y1, 4)),
        Point2D(x=round(x2, 4), y=round(y2, 4)),
        Point2D(x=round(x1, 4), y=round(y2, 4)),
    ]
