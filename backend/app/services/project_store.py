from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

LOCAL_PROJECTS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "projects"
LOCAL_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)


async def save_project(project_id: str | None, payload: dict[str, Any]) -> dict[str, Any]:
    pid = project_id or str(uuid.uuid4())[:8]
    record = {
        "id": pid,
        "updated_at": int(time.time()),
        "data": payload,
    }

    # Always write local fallback JSON cache
    local_file = LOCAL_PROJECTS_DIR / f"{pid}.json"
    local_file.write_text(json.dumps(record), encoding="utf-8")

    # Optional Supabase Free Tier Postgres REST upsert (table: renovation_projects)
    sb_url = os.getenv("NEXT_PUBLIC_SUPABASE_URL", "").strip().rstrip("/")
    sb_key = os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "").strip()
    storage_backend = "local"
    if sb_url and sb_key:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    f"{sb_url}/rest/v1/renovation_projects",
                    headers={
                        "apikey": sb_key,
                        "Authorization": f"Bearer {sb_key}",
                        "Content-Type": "application/json",
                        "Prefer": "resolution=merge-duplicates",
                    },
                    json=record,
                )
                if resp.status_code in (200, 201, 204):
                    storage_backend = "supabase+local"
        except Exception:
            pass

    return {"id": pid, "updated_at": record["updated_at"], "storage": storage_backend}


async def load_project(project_id: str) -> dict[str, Any] | None:
    # Try Supabase first if configured
    sb_url = os.getenv("NEXT_PUBLIC_SUPABASE_URL", "").strip().rstrip("/")
    sb_key = os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "").strip()
    if sb_url and sb_key:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{sb_url}/rest/v1/renovation_projects",
                    headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                    params={"id": f"eq.{project_id}", "select": "*"},
                )
                if resp.status_code == 200:
                    rows = resp.json()
                    if rows:
                        return rows[0]
        except Exception:
            pass

    local_file = LOCAL_PROJECTS_DIR / f"{project_id}.json"
    if local_file.exists():
        return json.loads(local_file.read_text(encoding="utf-8"))
    return None
