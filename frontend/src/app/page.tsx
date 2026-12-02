"use client";

import dynamic from "next/dynamic";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  Calculator,
  CheckCircle2,
  Download,
  FileJson,
  FolderOpen,
  Layers,
  Loader2,
  MousePointer,
  Paintbrush,
  PenTool,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
} from "lucide-react";

import BeforeAfterSlider from "@/components/BeforeAfterSlider";
import CostBreakdownPanel from "@/components/CostBreakdownPanel";
import MethodologyModal from "@/components/MethodologyModal";
import type { EditorTool } from "@/components/RegionCanvasEditor";
import {
  analyzeHouseImage,
  computeEstimate,
  enqueueTier2Render,
  fetchCatalog,
  getRenderJob,
  loadProjectRemote,
  previewTier1,
  saveProjectRemote,
  segmentPoint,
} from "@/lib/api";
import { compressImageFile } from "@/lib/imageCompression";
import { exportContractorPdfReport } from "@/lib/pdfReport";
import {
  REGION_META,
  type CalibrationSpec,
  type CurrencyCode,
  type DesignVariant,
  type DetectedRegion,
  type EstimateResponse,
  type MaterialAssignment,
  type MaterialItem,
  type Point2D,
  type RateOverride,
  type RegionLabel,
  type SavedProjectPayload,
  type ValidationReport,
} from "@/types/renovation";

const RegionCanvasEditor = dynamic(
  () => import("@/components/RegionCanvasEditor"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-80 items-center justify-center rounded-xl border border-slate-200 bg-slate-100 text-xs text-slate-500">
        Loading interactive region canvas...
      </div>
    ),
  }
);

const STEP_LABELS = [
  { id: 1, title: "Upload & Check", icon: Upload },
  { id: 2, title: "Map & Calibrate", icon: Layers },
  { id: 3, title: "Material Studio", icon: Paintbrush },
  { id: 4, title: "Estimate & Report", icon: Calculator },
] as const;

const CATEGORY_TABS = [
  { id: "all", label: "All Materials" },
  { id: "paint", label: "Paint" },
  { id: "stone_cladding", label: "Stone" },
  { id: "tiles", label: "Tiles" },
  { id: "texture_finish", label: "Texture" },
  { id: "glass_railing", label: "Glass Railing" },
  { id: "metal_railing", label: "Metal Railing" },
  { id: "panels", label: "Panels" },
];

export default function HomePage() {
  const [step, setStep] = useState<number>(1);
  const [catalog, setCatalog] = useState<MaterialItem[]>([]);
  const [showDocs, setShowDocs] = useState(false);

  // Project State
  const [projectId, setProjectId] = useState<string | undefined>(undefined);
  const [projectTitle, setProjectTitle] = useState("My Exterior Renovation");
  const [imageId, setImageId] = useState<string>("");
  const [imageWidth, setImageWidth] = useState<number>(0);
  const [imageHeight, setImageHeight] = useState<number>(0);
  const [originalUrl, setOriginalUrl] = useState<string>("");
  const [depthPreviewUrl, setDepthPreviewUrl] = useState<string | null>(null);
  const [showDepthOverlay, setShowDepthOverlay] = useState(false);
  const [validation, setValidation] = useState<ValidationReport | null>(null);
  const [segProvider, setSegProvider] = useState<string>("");
  const [regions, setRegions] = useState<DetectedRegion[]>([]);
  const [calibration, setCalibration] = useState<CalibrationSpec>({
    mode: "auto_opening",
    reference_dimension_type: "height",
    reference_real_ft: 7,
    pixels_per_foot: 30,
    confidence: "medium",
    explanation: "",
  });

  // Design Variants
  const [variants, setVariants] = useState<DesignVariant[]>([
    {
      id: "var_1",
      name: "Modern Terracotta & Glass",
      assignments: [],
      preview_url: null,
      render_mode: "tier1",
    },
  ]);
  const [activeVariantId, setActiveVariantId] = useState<string>("var_1");

  // Cost & Rates
  const [currency, setCurrency] = useState<CurrencyCode>("INR");
  const [rateOverrides, setRateOverrides] = useState<Record<string, RateOverride>>({});
  const [estimate, setEstimate] = useState<EstimateResponse | null>(null);

  // UI Helpers & Async States
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isSegmentingPoint, setIsSegmentingPoint] = useState(false);
  const [isRenderingTier1, setIsRenderingTier1] = useState(false);
  const [tier2JobStatus, setTier2JobStatus] = useState<string | null>(null);
  const [statusBanner, setStatusBanner] = useState<{ type: "ok" | "err"; msg: string } | null>(
    null
  );

  // Step 2 Editor Tools
  const [editorTool, setEditorTool] = useState<EditorTool>("select");
  const [selectedRegionId, setSelectedRegionId] = useState<string | null>(null);
  const [calRegionId, setCalRegionId] = useState<string>("");
  const [calDimType, setCalDimType] = useState<"height" | "width">("width");
  const [calRealFt, setCalRealFt] = useState<string>("10");

  // Step 3 Material Filters
  const [activeMatCategory, setActiveMatCategory] = useState<string>("all");
  const [activeMatTier, setActiveMatTier] = useState<string>("all");
  const [customPaintHex, setCustomPaintHex] = useState<string>("#C26A4A");

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const jsonImportRef = useRef<HTMLInputElement | null>(null);

  const activeVariant = useMemo(
    () => variants.find((v) => v.id === activeVariantId) || variants[0],
    [variants, activeVariantId]
  );

  // Load Material Catalog on mount
  useEffect(() => {
    fetchCatalog()
      .then((res) => setCatalog(res.materials))
      .catch(() => {
        setStatusBanner({
          type: "err",
          msg: "Backend API unreachable. Start FastAPI on port 8000 or check NEXT_PUBLIC_API_URL.",
        });
      });
  }, []);

  // Load saved project if ?project=ID in URL
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const pid = params.get("project");
    if (!pid) return;

    const hydrate = (data: SavedProjectPayload, id: string) => {
      setProjectId(id);
      setProjectTitle(data.title);
      setImageId(data.image_id);
      setImageWidth(data.image_width);
      setImageHeight(data.image_height);
      setOriginalUrl(data.image_data_url);
      setValidation(data.validation);
      setRegions(data.regions);
      setCalibration(data.calibration);
      setDepthPreviewUrl(data.depth_preview_url || null);
      setVariants(data.variants);
      setActiveVariantId(data.active_variant_id);
      setCurrency(data.currency);
      setRateOverrides(data.rate_overrides || {});
      setStep(3);
    };

    loadProjectRemote(pid)
      .then((res) => hydrate(res.data, res.id))
      .catch(() => {
        const localRaw = localStorage.getItem(`reno_project_${pid}`);
        if (localRaw) {
          hydrate(JSON.parse(localRaw), pid);
        }
      });
  }, []);

  // Recalculate deterministic estimate whenever regions, calibration, assignments, currency, or rates change
  const recalculateEstimate = useCallback(
    async (
      nextRegions: DetectedRegion[],
      nextCal: CalibrationSpec,
      nextAssignments: MaterialAssignment[],
      nextCurrency: CurrencyCode,
      nextOverrides: Record<string, RateOverride>
    ) => {
      if (!imageWidth || !imageHeight || nextRegions.length === 0) return;
      try {
        const res = await computeEstimate({
          image_width: imageWidth,
          image_height: imageHeight,
          regions: nextRegions,
          calibration: nextCal,
          assignments: nextAssignments,
          currency: nextCurrency,
          rate_overrides: nextOverrides,
        });
        setEstimate(res);
        setCalibration(res.calibration);
      } catch (err) {
        console.error("Estimate error:", err);
      }
    },
    [imageWidth, imageHeight]
  );

  useEffect(() => {
    if (regions.length > 0 && activeVariant) {
      recalculateEstimate(
        regions,
        calibration,
        activeVariant.assignments,
        currency,
        rateOverrides
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeVariantId, currency, rateOverrides, regions.length]);

  const handleUploadFile = async (rawFile: File) => {
    setIsAnalyzing(true);
    setStatusBanner(null);
    try {
      const compressed = await compressImageFile(rawFile);
      const data = await analyzeHouseImage(compressed);
      setImageId(data.image_id);
      setImageWidth(data.image_width);
      setImageHeight(data.image_height);
      setOriginalUrl(data.image_data_url);
      setValidation(data.validation);
      setSegProvider(data.segmentation_provider);
      setDepthPreviewUrl(data.depth_preview_url || null);
      setRegions(data.regions);
      setCalibration(data.calibration);

      if (data.validation.usable && data.regions.length > 0) {
        const firstRenovatable =
          data.regions.find((r) => REGION_META[r.label]?.renoReady) || data.regions[0];
        setSelectedRegionId(firstRenovatable.id);
        setCalRegionId(firstRenovatable.id);

        // Pre-populate sensible starter assignments on Design 1
        const starterAssignments: MaterialAssignment[] = [];
        for (const r of data.regions) {
          if (r.label === "main_wall") {
            starterAssignments.push({
              region_id: r.id,
              material_id: "paint_std_terracotta",
              pillar_wrap_factor: 1.0,
            });
          } else if (r.label === "balcony") {
            starterAssignments.push({
              region_id: r.id,
              material_id: "glass_std_clear",
              pillar_wrap_factor: 1.0,
            });
          } else if (r.label === "pillar") {
            starterAssignments.push({
              region_id: r.id,
              material_id: "stone_std_slate",
              pillar_wrap_factor: 2.5,
            });
          }
        }
        setVariants([
          {
            id: "var_1",
            name: "Design A (Starter)",
            assignments: starterAssignments,
            preview_url: null,
            render_mode: "tier1",
          },
        ]);
        setActiveVariantId("var_1");
        setStep(2);
      }
    } catch (err) {
      setStatusBanner({
        type: "err",
        msg: err instanceof Error ? err.message : "Failed to analyze image.",
      });
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleLoadSampleHouse = async (samplePath: string, title: string) => {
    try {
      setIsAnalyzing(true);
      const resp = await fetch(samplePath);
      const blob = await resp.blob();
      const file = new File([blob], `${title}.jpg`, { type: "image/jpeg" });
      setProjectTitle(title);
      await handleUploadFile(file);
    } catch {
      setIsAnalyzing(false);
      setStatusBanner({ type: "err", msg: "Could not load sample image." });
    }
  };

  const triggerTier1Preview = async (
    nextRegions: DetectedRegion[],
    nextAssignments: MaterialAssignment[],
    variantId: string,
    ppf: number
  ) => {
    if (!originalUrl) return;
    setIsRenderingTier1(true);
    try {
      const res = await previewTier1({
        image_id: imageId,
        image_data_url: originalUrl,
        regions: nextRegions,
        assignments: nextAssignments,
        pixels_per_foot: ppf,
      });
      setVariants((prev) =>
        prev.map((v) =>
          v.id === variantId
            ? {
                ...v,
                assignments: nextAssignments,
                preview_url: res.image_data_url,
                render_mode: "tier1",
                render_provider: res.provider,
              }
            : v
        )
      );
    } catch (err) {
      console.error("Tier1 preview error:", err);
    } finally {
      setIsRenderingTier1(false);
    }
  };

  const handleAssignMaterial = async (material: MaterialItem, customHex?: string) => {
    if (!selectedRegionId || !activeVariant) return;
    const region = regions.find((r) => r.id === selectedRegionId);
    const existing = activeVariant.assignments.filter(
      (a) => a.region_id !== selectedRegionId
    );
    const nextAssignments: MaterialAssignment[] = [
      ...existing,
      {
        region_id: selectedRegionId,
        material_id: material.id,
        custom_hex: customHex || null,
        pillar_wrap_factor: region?.pillar_wrap_factor || 1.0,
      },
    ];
    setVariants((prev) =>
      prev.map((v) =>
        v.id === activeVariant.id ? { ...v, assignments: nextAssignments } : v
      )
    );
    await Promise.all([
      triggerTier1Preview(
        regions,
        nextAssignments,
        activeVariant.id,
        calibration.pixels_per_foot
      ),
      recalculateEstimate(regions, calibration, nextAssignments, currency, rateOverrides),
    ]);
  };

  const handleRunTier2Render = async () => {
    if (!activeVariant || !originalUrl) return;
    setTier2JobStatus("Submitting realistic AI render job...");
    try {
      const { job_id } = await enqueueTier2Render({
        image_id: imageId,
        image_data_url: originalUrl,
        regions,
        assignments: activeVariant.assignments,
        pixels_per_foot: calibration.pixels_per_foot,
      });

      const poll = async () => {
        const job = await getRenderJob(job_id);
        setTier2JobStatus(job.stage);
        if (job.status === "completed" && job.image_data_url) {
          setVariants((prev) =>
            prev.map((v) =>
              v.id === activeVariant.id
                ? {
                    ...v,
                    preview_url: job.image_data_url || v.preview_url,
                    render_mode: job.fallback_used ? "tier1" : "tier2",
                    render_provider: job.provider,
                  }
                : v
            )
          );
          setTier2JobStatus(null);
          setStatusBanner({
            type: "ok",
            msg: job.fallback_used
              ? `Render completed using geometry-locked relighting engine (${job.provider}).`
              : `Photorealistic AI render ready (${job.provider}).`,
          });
          return;
        }
        if (job.status === "failed") {
          setTier2JobStatus(null);
          setStatusBanner({ type: "err", msg: job.stage });
          return;
        }
        setTimeout(poll, 1400);
      };
      setTimeout(poll, 1000);
    } catch (err) {
      setTier2JobStatus(null);
      setStatusBanner({
        type: "err",
        msg: err instanceof Error ? err.message : "Failed to start AI render.",
      });
    }
  };

  // Auto-generate Tier 1 preview when entering Step 3 if none exists yet
  useEffect(() => {
    if (
      step === 3 &&
      activeVariant &&
      !activeVariant.preview_url &&
      activeVariant.assignments.length > 0 &&
      originalUrl
    ) {
      triggerTier1Preview(
        regions,
        activeVariant.assignments,
        activeVariant.id,
        calibration.pixels_per_foot
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, activeVariantId]);

  const handleSmartClickSegment = async (xNorm: number, yNorm: number) => {
    if (!originalUrl) return;
    setIsSegmentingPoint(true);
    try {
      const { polygon } = await segmentPoint({
        image_id: imageId,
        image_data_url: originalUrl,
        x_norm: xNorm,
        y_norm: yNorm,
      });
      const newRegion: DetectedRegion = {
        id: `custom_${Date.now().toString(36)}`,
        label: "main_wall",
        display_name: `Region #${regions.length + 1}`,
        polygon,
        confidence: 0.85,
        raw_pixel_area: 0,
        net_pixel_area: 0,
        estimated_sqft: 0,
        estimated_linear_ft: 0,
        tilt_factor: 1.0,
        pillar_wrap_factor: 1.0,
        measurement_confidence: calibration.confidence,
        notes: "Added via SAM 2.1 smart click",
      };
      const next = [...regions, newRegion];
      setRegions(next);
      setSelectedRegionId(newRegion.id);
      setEditorTool("select");
      await recalculateEstimate(
        next,
        calibration,
        activeVariant?.assignments || [],
        currency,
        rateOverrides
      );
    } catch (err) {
      setStatusBanner({
        type: "err",
        msg: err instanceof Error ? err.message : "Point segmentation failed.",
      });
    } finally {
      setIsSegmentingPoint(false);
    }
  };

  const handleFinishDrawnPolygon = async (polygon: Point2D[]) => {
    const newRegion: DetectedRegion = {
      id: `drawn_${Date.now().toString(36)}`,
      label: "main_wall",
      display_name: `Custom Zone #${regions.length + 1}`,
      polygon,
      confidence: 1.0,
      raw_pixel_area: 0,
      net_pixel_area: 0,
      estimated_sqft: 0,
      estimated_linear_ft: 0,
      tilt_factor: 1.0,
      pillar_wrap_factor: 1.0,
      measurement_confidence: calibration.confidence,
      notes: "Manually traced polygon",
    };
    const next = [...regions, newRegion];
    setRegions(next);
    setSelectedRegionId(newRegion.id);
    setEditorTool("select");
    await recalculateEstimate(
      next,
      calibration,
      activeVariant?.assignments || [],
      currency,
      rateOverrides
    );
  };

  const handleApplyCalibration = async () => {
    const val = Number(calRealFt);
    if (!calRegionId || !val || val <= 0) return;
    const nextCal: CalibrationSpec = {
      mode: "user_reference",
      reference_region_id: calRegionId,
      reference_dimension_type: calDimType,
      reference_real_ft: val,
      pixels_per_foot: calibration.pixels_per_foot,
      confidence: "high",
      explanation: "",
    };
    await recalculateEstimate(
      regions,
      nextCal,
      activeVariant?.assignments || [],
      currency,
      rateOverrides
    );
    setStatusBanner({ type: "ok", msg: "Scale calibrated to HIGH confidence!" });
  };

  const handleSaveProject = async () => {
    if (!validation || !originalUrl) return;
    const payload: SavedProjectPayload = {
      project_id: projectId,
      title: projectTitle,
      image_id: imageId,
      image_width: imageWidth,
      image_height: imageHeight,
      image_data_url: originalUrl,
      validation,
      regions,
      calibration,
      depth_preview_url: depthPreviewUrl,
      variants,
      active_variant_id: activeVariantId,
      currency,
      rate_overrides: rateOverrides,
    };
    try {
      const res = await saveProjectRemote(projectId, payload);
      setProjectId(res.id);
      localStorage.setItem(`reno_project_${res.id}`, JSON.stringify(payload));
      const url = new URL(window.location.href);
      url.searchParams.set("project", res.id);
      window.history.replaceState({}, "", url.toString());
      setStatusBanner({
        type: "ok",
        msg: `Project saved (${res.storage}). Reload or share URL ?project=${res.id} anytime.`,
      });
    } catch {
      const fallbackId = projectId || `local_${Date.now().toString(36)}`;
      setProjectId(fallbackId);
      localStorage.setItem(`reno_project_${fallbackId}`, JSON.stringify(payload));
      setStatusBanner({
        type: "ok",
        msg: "Saved to browser storage (offline fallback).",
      });
    }
  };

  const handleExportJson = () => {
    if (!validation) return;
    const payload: SavedProjectPayload = {
      project_id: projectId,
      title: projectTitle,
      image_id: imageId,
      image_width: imageWidth,
      image_height: imageHeight,
      image_data_url: originalUrl,
      validation,
      regions,
      calibration,
      depth_preview_url: depthPreviewUrl,
      variants,
      active_variant_id: activeVariantId,
      currency,
      rate_overrides: rateOverrides,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${projectTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.json`;
    a.click();
  };

  const handleImportJson = async (file: File) => {
    try {
      const text = await file.text();
      const data = JSON.parse(text) as SavedProjectPayload;
      setProjectId(data.project_id);
      setProjectTitle(data.title || "Imported Project");
      setImageId(data.image_id);
      setImageWidth(data.image_width);
      setImageHeight(data.image_height);
      setOriginalUrl(data.image_data_url);
      setValidation(data.validation);
      setRegions(data.regions);
      setCalibration(data.calibration);
      setDepthPreviewUrl(data.depth_preview_url || null);
      setVariants(data.variants);
      setActiveVariantId(data.active_variant_id);
      setCurrency(data.currency || "INR");
      setRateOverrides(data.rate_overrides || {});
      setStep(3);
      setStatusBanner({ type: "ok", msg: "Project imported successfully." });
    } catch {
      setStatusBanner({ type: "err", msg: "Invalid project JSON file." });
    }
  };

  const handleExportCsv = () => {
    if (!estimate) return;
    const rows = [
      [
        "Region",
        "Material",
        "Measured Area (sq.ft)",
        "Measured Span (r.ft)",
        "Wastage %",
        "Quantity",
        "Unit",
        "Material Cost",
        "Labor Cost",
        "Prep Cost",
        "Total Cost",
      ],
      ...estimate.items.map((i) => [
        i.region_name,
        i.material_name,
        i.base_area_sqft,
        i.base_linear_ft,
        i.wastage_pct,
        i.effective_quantity,
        i.quantity_unit,
        i.material_cost,
        i.labor_cost,
        i.prep_cost,
        i.total_cost,
      ]),
    ];
    const csv = rows.map((r) => r.map((c) => `"${c}"`).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${projectTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-boq.csv`;
    a.click();
  };

  const selectedRegion = regions.find((r) => r.id === selectedRegionId) || null;
  const activeAssignment = activeVariant?.assignments.find(
    (a) => a.region_id === selectedRegionId
  );
  const selectedMaterialObj = catalog.find((m) => m.id === activeAssignment?.material_id);

  const filteredCatalog = useMemo(() => {
    return catalog.filter((item) => {
      if (activeMatCategory !== "all" && item.category !== activeMatCategory) return false;
      if (activeMatTier !== "all" && item.tier !== activeMatTier) return false;
      return true;
    });
  }, [catalog, activeMatCategory, activeMatTier]);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Studio Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-xs">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-orange-600 text-white shadow-xs">
              <Paintbrush className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-slate-900 sm:text-base">
                ExteriorAI Renovation Planner
              </h1>
              <p className="text-[11px] text-slate-600">
                Visualize finishes, measure surfaces & estimate contractor BOQ
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={jsonImportRef}
              type="file"
              accept=".json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleImportJson(f);
              }}
            />
            <button
              type="button"
              onClick={() => jsonImportRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Import
            </button>
            {originalUrl && (
              <>
                <button
                  type="button"
                  onClick={handleExportJson}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <FileJson className="h-3.5 w-3.5" />
                  Export JSON
                </button>
                <button
                  type="button"
                  onClick={handleSaveProject}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <Save className="h-3.5 w-3.5" />
                  Save Project
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setShowDocs(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-orange-200 bg-orange-50 px-3 py-1.5 text-xs font-semibold text-orange-800 hover:bg-orange-100"
            >
              <BookOpen className="h-3.5 w-3.5" />
              How It Works & Limits
            </button>
          </div>
        </div>

        {/* 4-Step Wizard Bar */}
        <div className="border-t border-slate-100 bg-slate-50/80">
          <div className="mx-auto flex max-w-7xl items-center gap-2 overflow-x-auto px-4 py-2">
            {STEP_LABELS.map((s) => {
              const Icon = s.icon;
              const disabled = s.id > 1 && (!originalUrl || !validation?.usable);
              const active = step === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  disabled={disabled}
                  onClick={() => setStep(s.id)}
                  className={`flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-semibold whitespace-nowrap transition ${
                    active
                      ? "bg-orange-600 text-white shadow-xs"
                      : disabled
                        ? "cursor-not-allowed border border-slate-200 bg-slate-100 text-slate-500"
                        : "bg-white text-slate-800 border border-slate-200 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>
                    {s.id}. {s.title}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6">
        {statusBanner && (
          <div
            className={`mb-4 flex items-center justify-between rounded-xl border px-4 py-2.5 text-xs ${
              statusBanner.type === "ok"
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-rose-200 bg-rose-50 text-rose-900"
            }`}
          >
            <span>{statusBanner.msg}</span>
            <button
              type="button"
              onClick={() => setStatusBanner(null)}
              className="ml-4 font-bold underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* STEP 1: UPLOAD & QUALITY VALIDATION */}
        {step === 1 && (
          <div className="mx-auto max-w-4xl space-y-6">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">
                    Upload an Exterior Photo of Your House
                  </h2>
                  <p className="text-xs text-slate-500">
                    No architectural drawings required. Daylight straight-on or slight-angle views give the best measurements.
                  </p>
                </div>
                <input
                  type="text"
                  value={projectTitle}
                  onChange={(e) => setProjectTitle(e.target.value)}
                  placeholder="Project Name"
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-900 placeholder:text-slate-500 focus:border-orange-500 focus:outline-none"
                />
              </div>

              <div
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const f = e.dataTransfer.files?.[0];
                  if (f) handleUploadFile(f);
                }}
                className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-10 text-center transition hover:border-orange-400 hover:bg-orange-50/30"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleUploadFile(f);
                  }}
                />
                {isAnalyzing ? (
                  <>
                    <Loader2 className="h-10 w-10 animate-spin text-orange-600" />
                    <p className="mt-3 text-sm font-semibold text-slate-800">
                      Validating quality, detecting exterior regions & estimating depth...
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Typically completes in 3–8 seconds
                    </p>
                  </>
                ) : (
                  <>
                    <Upload className="h-10 w-10 text-orange-500" />
                    <p className="mt-3 text-sm font-semibold text-slate-800">
                      Click to choose or drag & drop a house photo
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Supports JPG, PNG, WebP — compressed automatically for fast upload
                    </p>
                  </>
                )}
              </div>

              {/* Validation Feedback Card */}
              {validation && (
                <div
                  className={`mt-5 rounded-xl border p-4 text-xs ${
                    validation.usable
                      ? validation.warning_level === "caution"
                        ? "border-amber-200 bg-amber-50 text-amber-950"
                        : "border-emerald-200 bg-emerald-50 text-emerald-950"
                      : "border-rose-200 bg-rose-50 text-rose-950"
                  }`}
                >
                  <div className="flex items-center justify-between font-bold">
                    <span className="flex items-center gap-1.5">
                      {validation.usable ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <AlertCircle className="h-4 w-4 text-rose-600" />
                      )}
                      {validation.usable
                        ? `Photo Accepted (Quality Score: ${validation.quality_score}/100)`
                        : `Photo Needs Improvement (Score: ${validation.quality_score}/100)`}
                    </span>
                    <span className="font-mono text-[11px] opacity-80">
                      {validation.width}×{validation.height}px | Blur {validation.blur_score}
                    </span>
                  </div>
                  <p className="mt-1.5">{validation.user_guidance}</p>
                  {validation.issues.length > 0 && (
                    <ul className="mt-2 list-disc pl-5">
                      {validation.issues.map((iss, i) => (
                        <li key={i}>{iss}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            {/* Instant Demo Houses */}
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-sm font-bold text-slate-900">
                Or Try an Instant Sample Residential House
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Test the full mapping, renovation rendering, and BOQ estimation pipeline in one click.
              </p>
              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <button
                  type="button"
                  disabled={isAnalyzing}
                  onClick={() =>
                    handleLoadSampleHouse("/samples/sample_villa.jpg", "Modern 2-Story Villa")
                  }
                  className="group overflow-hidden rounded-xl border border-slate-200 text-left transition hover:border-orange-400 hover:shadow-md disabled:opacity-50"
                >
                  <img
                    src="/samples/sample_villa.jpg"
                    alt="Modern 2-Story Villa"
                    className="h-44 w-full object-cover transition group-hover:scale-[1.02]"
                  />
                  <div className="p-3">
                    <div className="text-xs font-bold text-slate-900">
                      Modern 2-Story Villa
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Main walls, recessed balcony railing, porch pillars, parapet & gate
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={isAnalyzing}
                  onClick={() =>
                    handleLoadSampleHouse(
                      "/samples/sample_bungalow.jpg",
                      "Classic 1-Story Bungalow"
                    )
                  }
                  className="group overflow-hidden rounded-xl border border-slate-200 text-left transition hover:border-orange-400 hover:shadow-md disabled:opacity-50"
                >
                  <img
                    src="/samples/sample_bungalow.jpg"
                    alt="Classic 1-Story Bungalow"
                    className="h-44 w-full object-cover transition group-hover:scale-[1.02]"
                  />
                  <div className="p-3">
                    <div className="text-xs font-bold text-slate-900">
                      Classic 1-Story Bungalow (Angled View)
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Tests perspective depth compensation, front columns, parapet & boundary wall
                    </div>
                  </div>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* STEP 2: STRUCTURE MAPPING & CALIBRATION */}
        {step === 2 && originalUrl && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="space-y-3 lg:col-span-8">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setEditorTool("select")}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                      editorTool === "select"
                        ? "bg-slate-900 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    <MousePointer className="h-3.5 w-3.5" />
                    Select / Adjust Vertices
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditorTool("smart_click")}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                      editorTool === "smart_click"
                        ? "bg-sky-600 text-white"
                        : "bg-sky-50 text-sky-800 hover:bg-sky-100"
                    }`}
                  >
                    <Wand2 className="h-3.5 w-3.5" />
                    Smart Click Add (SAM 2)
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditorTool("draw")}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                      editorTool === "draw"
                        ? "bg-amber-600 text-white"
                        : "bg-amber-50 text-amber-800 hover:bg-amber-100"
                    }`}
                  >
                    <PenTool className="h-3.5 w-3.5" />
                    Draw Polygon
                  </button>
                </div>

                {depthPreviewUrl && (
                  <button
                    type="button"
                    onClick={() => setShowDepthOverlay((v) => !v)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    {showDepthOverlay ? "Hide Depth Map" : "Inspect Depth Map"}
                  </button>
                )}
              </div>

              {showDepthOverlay && depthPreviewUrl ? (
                <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
                  <div className="border-b border-slate-800 px-3 py-2 text-xs text-slate-200">
                    Depth Anything V2 Map (used for facade obliqueness & tilt compensation)
                  </div>
                  <img src={depthPreviewUrl} alt="Depth map" className="w-full" />
                </div>
              ) : (
                <RegionCanvasEditor
                  imageUrl={originalUrl}
                  imageWidth={imageWidth}
                  imageHeight={imageHeight}
                  regions={estimate?.updated_regions.length ? estimate.updated_regions : regions}
                  selectedRegionId={selectedRegionId}
                  activeTool={editorTool}
                  isSegmentingPoint={isSegmentingPoint}
                  onSelectRegion={(id) => setSelectedRegionId(id)}
                  onUpdateRegionPolygon={(id, poly) => {
                    const next = regions.map((r) => (r.id === id ? { ...r, polygon: poly } : r));
                    setRegions(next);
                    recalculateEstimate(
                      next,
                      calibration,
                      activeVariant?.assignments || [],
                      currency,
                      rateOverrides
                    );
                  }}
                  onSmartClickPoint={handleSmartClickSegment}
                  onFinishDrawnPolygon={handleFinishDrawnPolygon}
                />
              )}

              <div className="flex items-center justify-between text-[11px] text-slate-500">
                <span>Detection engine: {segProvider || "auto"}</span>
                <span>Drag white corner dots to adjust any boundary; openings auto-subtract from main walls.</span>
              </div>
            </div>

            {/* Right Sidebar: Region Properties + Scale Calibration */}
            <div className="space-y-4 lg:col-span-4">
              {/* Detected Regions List & Editor */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900">
                    Detected Regions ({regions.length})
                  </h3>
                  <button
                    type="button"
                    onClick={() => setStep(3)}
                    className="rounded-lg bg-orange-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-orange-700"
                  >
                    Next: Materials →
                  </button>
                </div>

                <div className="mt-3 max-h-56 space-y-1.5 overflow-y-auto pr-1">
                  {(estimate?.updated_regions.length ? estimate.updated_regions : regions).map(
                    (r) => {
                      const meta = REGION_META[r.label] || REGION_META.main_wall;
                      const isSel = r.id === selectedRegionId;
                      return (
                        <button
                          key={r.id}
                          type="button"
                          onClick={() => setSelectedRegionId(r.id)}
                          className={`flex w-full items-center justify-between rounded-lg border px-2.5 py-2 text-left text-xs transition ${
                            isSel
                              ? "border-slate-900 bg-slate-900 text-white"
                              : "border-slate-200 bg-slate-50 text-slate-800 hover:bg-slate-100"
                          }`}
                        >
                          <span className="flex items-center gap-2 font-medium">
                            <span
                              className="h-2.5 w-2.5 rounded-full"
                              style={{ backgroundColor: meta.color }}
                            />
                            {r.display_name}
                          </span>
                          <span className="text-[11px] opacity-80">
                            {r.estimated_sqft > 0 ? `${r.estimated_sqft} ft²` : "—"}
                          </span>
                        </button>
                      );
                    }
                  )}
                </div>

                {selectedRegion && (
                  <div className="mt-4 space-y-3 border-t border-slate-200 pt-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900">Edit Selected Region</span>
                      <button
                        type="button"
                        onClick={() => {
                          const next = regions.filter((r) => r.id !== selectedRegion.id);
                          setRegions(next);
                          setSelectedRegionId(next[0]?.id || null);
                          recalculateEstimate(
                            next,
                            calibration,
                            activeVariant?.assignments || [],
                            currency,
                            rateOverrides
                          );
                        }}
                        className="inline-flex items-center gap-1 rounded px-2 py-1 text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    </div>

                    <div>
                      <label className="block text-[11px] font-semibold text-slate-700">
                        Region Name
                      </label>
                      <input
                        type="text"
                        value={selectedRegion.display_name}
                        onChange={(e) => {
                          const next = regions.map((r) =>
                            r.id === selectedRegion.id
                              ? { ...r, display_name: e.target.value }
                              : r
                          );
                          setRegions(next);
                        }}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                      />
                    </div>

                    <div>
                      <label className="block text-[11px] font-semibold text-slate-700">
                        Structural Category
                      </label>
                      <select
                        value={selectedRegion.label}
                        onChange={(e) => {
                          const lbl = e.target.value as RegionLabel;
                          const next = regions.map((r) =>
                            r.id === selectedRegion.id ? { ...r, label: lbl } : r
                          );
                          setRegions(next);
                          recalculateEstimate(
                            next,
                            calibration,
                            activeVariant?.assignments || [],
                            currency,
                            rateOverrides
                          );
                        }}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                      >
                        {Object.entries(REGION_META).map(([k, v]) => (
                          <option key={k} value={k}>
                            {v.label}
                          </option>
                        ))}
                      </select>
                    </div>

                    {selectedRegion.label === "pillar" && (
                      <div>
                        <label className="block text-[11px] font-semibold text-slate-700">
                          Pillar Wrap Factor (hidden sides multiplier)
                        </label>
                        <select
                          value={selectedRegion.pillar_wrap_factor}
                          onChange={(e) => {
                            const val = Number(e.target.value);
                            const next = regions.map((r) =>
                              r.id === selectedRegion.id
                                ? { ...r, pillar_wrap_factor: val }
                                : r
                            );
                            setRegions(next);
                            recalculateEstimate(
                              next,
                              calibration,
                              activeVariant?.assignments || [],
                              currency,
                              rateOverrides
                            );
                          }}
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                        >
                          <option value={1.0}>1.0× (Front face only)</option>
                          <option value={2.5}>2.5× (Standard 3-face wrap)</option>
                          <option value={3.8}>3.8× (Full 4-side column cladding)</option>
                        </select>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Optional Scale Calibration Card */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs text-xs space-y-2.5">
                <div className="font-bold text-slate-900">
                  Optional Scale Calibration (Boost Accuracy)
                </div>
                <p className="text-[11px] text-slate-600">{calibration.explanation}</p>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={calRegionId}
                    onChange={(e) => setCalRegionId(e.target.value)}
                    className="col-span-2 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                  >
                    {regions.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.display_name}
                      </option>
                    ))}
                  </select>
                  <select
                    value={calDimType}
                    onChange={(e) => setCalDimType(e.target.value as "height" | "width")}
                    className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                  >
                    <option value="width">Known Width</option>
                    <option value="height">Known Height</option>
                  </select>
                  <div className="flex items-center gap-1">
                    <input
                      type="number"
                      min={1}
                      step={0.5}
                      value={calRealFt}
                      onChange={(e) => setCalRealFt(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                    />
                    <span className="font-medium text-slate-700">ft</span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleApplyCalibration}
                  className="w-full rounded-lg border border-slate-900 bg-slate-900 px-3 py-1.5 font-semibold text-white hover:bg-slate-800"
                >
                  Apply Reference Calibration
                </button>
              </div>
            </div>
          </div>
        )}

        {/* STEP 3: MATERIAL STUDIO & RENOVATION VISUALIZATION */}
        {step === 3 && originalUrl && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Left Visualization Stage */}
            <div className="space-y-3 lg:col-span-7">
              {/* Design Variant Switcher */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {variants.map((v) => (
                    <button
                      key={v.id}
                      type="button"
                      onClick={() => setActiveVariantId(v.id)}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        v.id === activeVariant?.id
                          ? "bg-slate-900 text-white"
                          : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      {v.name}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => {
                      const newId = `var_${variants.length + 1}`;
                      const copy: DesignVariant = {
                        id: newId,
                        name: `Design ${String.fromCharCode(65 + variants.length)}`,
                        assignments: [...(activeVariant?.assignments || [])],
                        preview_url: activeVariant?.preview_url || null,
                        render_mode: "tier1",
                      };
                      setVariants((prev) => [...prev, copy]);
                      setActiveVariantId(newId);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-dashed border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:border-orange-400 hover:text-orange-700"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add Combination
                  </button>
                </div>

                <button
                  type="button"
                  disabled={Boolean(tier2JobStatus)}
                  onClick={handleRunTier2Render}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-orange-600 to-amber-600 px-3 py-1.5 text-xs font-semibold text-white shadow-xs hover:from-orange-700 hover:to-amber-700 disabled:opacity-60"
                >
                  {tier2JobStatus ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" />
                  )}
                  {tier2JobStatus ? "Rendering..." : "Generate AI Realistic Render"}
                </button>
              </div>

              {tier2JobStatus && (
                <div className="rounded-xl border border-orange-200 bg-orange-50 px-4 py-2 text-xs font-medium text-orange-900">
                  {tier2JobStatus}
                </div>
              )}

              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
                {isRenderingTier1 && (
                  <div className="mb-2 flex items-center gap-1.5 text-xs text-slate-500">
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-orange-600" />
                    Updating instant preview...
                  </div>
                )}
                <BeforeAfterSlider
                  originalUrl={originalUrl}
                  redesignedUrl={activeVariant?.preview_url || originalUrl}
                  redesignedLabel={`${activeVariant?.name || "Preview"} (${
                    activeVariant?.render_mode === "tier2"
                      ? "AI Photorealistic"
                      : "Geometry-Locked Instant"
                  })`}
                />
              </div>

              <div className="flex items-center justify-between">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  ← Back to Region Map
                </button>
                <button
                  type="button"
                  onClick={() => setStep(4)}
                  className="rounded-lg bg-orange-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-orange-700"
                >
                  View Quantities & Cost Breakdown →
                </button>
              </div>
            </div>

            {/* Right Material Selector */}
            <div className="space-y-4 lg:col-span-5">
              {/* Target Region Picker */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <label className="block text-xs font-bold text-slate-900">
                  1. Select House Part to Customize
                </label>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {regions
                    .filter((r) => REGION_META[r.label]?.renoReady)
                    .map((r) => {
                      const assigned = activeVariant?.assignments.find(
                        (a) => a.region_id === r.id
                      );
                      const isSel = r.id === selectedRegionId;
                      return (
                        <button
                          key={r.id}
                          type="button"
                          onClick={() => setSelectedRegionId(r.id)}
                          className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                            isSel
                              ? "border-orange-600 bg-orange-600 text-white"
                              : assigned
                                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                                : "border-slate-200 bg-slate-50 text-slate-700"
                          }`}
                        >
                          {r.display_name}
                        </button>
                      );
                    })}
                </div>
              </div>

              {/* Material Catalog Picker */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-900">
                    2. Choose Finish for{" "}
                    <span className="text-orange-600">
                      {selectedRegion?.display_name || "Region"}
                    </span>
                  </span>
                  <select
                    value={activeMatTier}
                    onChange={(e) => setActiveMatTier(e.target.value)}
                    className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-900"
                  >
                    <option value="all">All Tiers</option>
                    <option value="economy">Economy</option>
                    <option value="standard">Standard</option>
                    <option value="premium">Premium</option>
                  </select>
                </div>

                {/* Category Tabs */}
                <div className="mt-2.5 flex flex-wrap gap-1">
                  {CATEGORY_TABS.map((cat) => (
                    <button
                      key={cat.id}
                      type="button"
                      onClick={() => setActiveMatCategory(cat.id)}
                      className={`rounded-md px-2 py-1 text-[11px] font-medium ${
                        activeMatCategory === cat.id
                          ? "bg-slate-900 text-white"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                    >
                      {cat.label}
                    </button>
                  ))}
                </div>

                {/* Custom Paint Hex Swatch */}
                {(activeMatCategory === "all" || activeMatCategory === "paint") && (
                  <div className="mt-3 flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                    <span className="font-medium text-slate-700">Custom Paint Shade:</span>
                    <div className="flex items-center gap-2">
                      <input
                        type="color"
                        value={customPaintHex}
                        onChange={(e) => setCustomPaintHex(e.target.value)}
                        className="h-6 w-8 cursor-pointer rounded border-0 bg-transparent"
                      />
                      <button
                        type="button"
                        onClick={() => {
                          const basePaint =
                            catalog.find((c) => c.id === "paint_std_terracotta") || catalog[0];
                          if (basePaint) handleAssignMaterial(basePaint, customPaintHex);
                        }}
                        className="rounded bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-slate-800"
                      >
                        Apply Custom Color
                      </button>
                    </div>
                  </div>
                )}

                {/* Material Cards */}
                <div className="mt-3 max-h-80 space-y-2 overflow-y-auto pr-1">
                  {filteredCatalog.map((mat) => {
                    const isApplied = activeAssignment?.material_id === mat.id;
                    const sym = currency === "INR" ? "₹" : "$";
                    const baseRate =
                      currency === "INR" ? mat.material_rate_inr : mat.material_rate_usd;
                    return (
                      <button
                        key={mat.id}
                        type="button"
                        onClick={() => handleAssignMaterial(mat)}
                        className={`flex w-full items-start gap-3 rounded-xl border p-3 text-left transition ${
                          isApplied
                            ? "border-orange-500 bg-orange-50/50 ring-1 ring-orange-500"
                            : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                        }`}
                      >
                        <div
                          className="mt-0.5 h-9 w-9 shrink-0 rounded-lg border border-slate-300 shadow-inner"
                          style={{ backgroundColor: mat.hex_color }}
                        />
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate text-xs font-bold text-slate-900">
                              {mat.name}
                            </span>
                            <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                              {mat.tier}
                            </span>
                          </div>
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            {mat.category_label} • ~{sym}
                            {baseRate}/{mat.rate_unit} • Life: {mat.durability_years}
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>

                {selectedMaterialObj && (
                  <div className="mt-3 rounded-xl border border-sky-200 bg-sky-50/70 p-3 text-xs text-sky-950">
                    <div className="font-bold">
                      Material Suitability & Maintenance Tip ({selectedMaterialObj.maintenance_level} upkeep):
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed">
                      {selectedMaterialObj.advisory_note}
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* STEP 4: COST BREAKDOWN & REPORT */}
        {step === 4 && originalUrl && (
          <div className="space-y-5">
            <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Quantity & Cost Breakdown — {activeVariant?.name}
                </h2>
                <p className="text-xs text-slate-500">
                  Edit any material rate, labor rate, or wastage % directly in the table; totals update live.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setStep(3)}
                  className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  ← Back to Materials
                </button>
                <button
                  type="button"
                  disabled={!estimate}
                  onClick={() => {
                    if (!estimate || !activeVariant) return;
                    exportContractorPdfReport({
                      projectTitle,
                      originalImageUrl: originalUrl,
                      activeVariant,
                      estimate,
                    });
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-orange-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-orange-700 disabled:opacity-50"
                >
                  <Download className="h-4 w-4" />
                  Download Contractor PDF Report
                </button>
              </div>
            </div>

            <CostBreakdownPanel
              estimate={estimate}
              currency={currency}
              rateOverrides={rateOverrides}
              onChangeCurrency={(c) => {
                setCurrency(c);
                setRateOverrides({});
              }}
              onUpdateRateOverride={(regionId, patch) => {
                setRateOverrides((prev) => ({
                  ...prev,
                  [regionId]: { ...(prev[regionId] || {}), ...patch },
                }));
              }}
              onResetRates={() => setRateOverrides({})}
              onExportCsv={handleExportCsv}
            />

            {/* Explicit Limitations Banner */}
            {estimate && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950">
                <div className="font-bold">Advisory Estimate & System Limitations</div>
                <ul className="mt-1.5 list-disc space-y-1 pl-5 text-[11px]">
                  {estimate.limitations.map((lim, i) => (
                    <li key={i}>{lim}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </main>

      <MethodologyModal open={showDocs} onClose={() => setShowDocs(false)} />
    </div>
  );
}
