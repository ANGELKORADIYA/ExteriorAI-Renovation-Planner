from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    with CATALOG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_all_materials() -> list[dict[str, Any]]:
    return load_catalog()["materials"]


def get_material_by_id(material_id: str) -> dict[str, Any] | None:
    for item in get_all_materials():
        if item["id"] == material_id:
            return item
    return None
