import type {
  AnalyzeResponse,
  CalibrationSpec,
  CurrencyCode,
  DetectedRegion,
  EstimateResponse,
  MaterialAssignment,
  MaterialItem,
  Point2D,
  RateOverride,
  SavedProjectPayload,
} from "@/types/renovation";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

function ngrokHeaders(): Record<string, string> {
  return API_BASE.includes("ngrok")
    ? { "ngrok-skip-browser-warning": "true" }
    : {};
}

async function jsonFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...ngrokHeaders(),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `API error ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchCatalog(): Promise<{
  currency_defaults: Record<CurrencyCode, { symbol: string; label: string }>;
  materials: MaterialItem[];
}> {
  return jsonFetch("/api/catalog");
}

export async function analyzeHouseImage(file: File): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    headers: ngrokHeaders(),
    body: form,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Analyze failed (${res.status})`);
  }
  return res.json() as Promise<AnalyzeResponse>;
}

export async function segmentPoint(params: {
  image_id?: string;
  image_data_url?: string;
  x_norm: number;
  y_norm: number;
}): Promise<{ polygon: Point2D[] }> {
  return jsonFetch("/api/segment-point", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function previewTier1(params: {
  image_id?: string;
  image_data_url?: string;
  regions: DetectedRegion[];
  assignments: MaterialAssignment[];
  pixels_per_foot: number;
}): Promise<{ image_data_url: string; provider: string }> {
  return jsonFetch("/api/preview-tier1", {
    method: "POST",
    body: JSON.stringify({ ...params, mode: "tier1" }),
  });
}

export interface RenderJobStatus {
  job_id: string;
  status: "queued" | "processing" | "completed" | "failed";
  stage: string;
  provider?: string;
  image_data_url?: string;
  fallback_used?: boolean;
}

export async function enqueueTier2Render(params: {
  image_id?: string;
  image_data_url?: string;
  regions: DetectedRegion[];
  assignments: MaterialAssignment[];
  pixels_per_foot: number;
}): Promise<{ job_id: string; status: string }> {
  return jsonFetch("/api/render", {
    method: "POST",
    body: JSON.stringify({ ...params, mode: "tier2" }),
  });
}

export async function getRenderJob(jobId: string): Promise<RenderJobStatus> {
  return jsonFetch(`/api/jobs/${jobId}`);
}

export async function computeEstimate(params: {
  image_width: number;
  image_height: number;
  regions: DetectedRegion[];
  calibration: CalibrationSpec;
  assignments: MaterialAssignment[];
  currency: CurrencyCode;
  rate_overrides: Record<string, RateOverride>;
}): Promise<EstimateResponse> {
  return jsonFetch("/api/estimate", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function saveProjectRemote(
  projectId: string | undefined,
  data: SavedProjectPayload
): Promise<{ id: string; updated_at: number; storage: string }> {
  return jsonFetch("/api/projects", {
    method: "POST",
    body: JSON.stringify({ project_id: projectId ?? null, data }),
  });
}

export async function loadProjectRemote(
  projectId: string
): Promise<{ id: string; updated_at: number; data: SavedProjectPayload }> {
  return jsonFetch(`/api/projects/${projectId}`);
}
