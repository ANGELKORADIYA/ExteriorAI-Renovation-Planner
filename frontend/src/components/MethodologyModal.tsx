"use client";

import React from "react";
import { X, AlertTriangle, Calculator, Layers } from "lucide-react";

interface MethodologyModalProps {
  open: boolean;
  onClose: () => void;
}

export default function MethodologyModal({ open, onClose }: MethodologyModalProps) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
      <div className="max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              How Estimation Works & System Limitations
            </h2>
            <p className="text-xs text-slate-500">
              Transparent pre-construction planning methodology (advisory estimates)
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-5 space-y-5 text-xs leading-relaxed text-slate-700">
          <section className="space-y-2">
            <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Layers className="h-4 w-4 text-orange-600" />
              1. AI Structure Mapping & Visual Redesign
            </h3>
            <p>
              Uploaded photos pass deterministic sharpness/exposure validation plus semantic exterior checks. Architectural elements (main walls, windows, doors, balconies, pillars, parapet walls, gates, and roof edges) are localized and refined into editable vector polygons. Every opening (windows, doors, gates, pillars) is automatically subtracted from main wall surfaces using geometric polygon clipping so openings are never double-counted.
            </p>
            <p>
              Visualization uses two tiers: an instant geometry-locked CIELAB/perspective texture preview for rapid exploration, and an on-demand AI rendering pass composited strictly inside your verified masks so windows and rooflines stay intact.
            </p>
          </section>

          <section className="space-y-2">
            <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Calculator className="h-4 w-4 text-sky-600" />
              2. Scale Calibration, Area & Cost Math
            </h3>
            <ul className="list-disc space-y-1 pl-5">
              <li>
                <strong>Scale Calibration:</strong> Prioritizes your optional reference measurement (High Confidence), then standard door (7 ft) / window (4 ft) height priors (Medium Confidence), then estimated story height × 10 ft (Low Confidence).
              </li>
              <li>
                <strong>Perspective Tilt Compensation:</strong> Monocular depth estimation (Depth Anything V2) measures facade depth slope to gently adjust foreshortened angled walls.
              </li>
              <li>
                <strong>Deterministic BOQ Formulas:</strong> Paint calculates coverage across finish coats + primer + wastage packed into 20L/10L/4L/1L tins; tiles/panels round up by piece area + cutting wastage; railings compute running feet + ~4 ft post spacing.
              </li>
            </ul>
          </section>

          <section className="rounded-xl border border-amber-200 bg-amber-50 p-4">
            <h3 className="flex items-center gap-1.5 text-sm font-bold text-amber-900">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              3. Known Limitations & Advisory Disclaimer
            </h3>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-amber-950">
              <li>
                <strong>Single-Photo Visibility:</strong> Side, rear, and occluded walls not visible in the photo are not included.
              </li>
              <li>
                <strong>Uncalibrated Variance:</strong> Without a user-entered reference measurement, single-image areas carry roughly ±10–25% tolerance.
              </li>
              <li>
                <strong>No Structural Assessment:</strong> Estimates exclude plaster repair, damp waterproofing diagnostics, structural reinforcement, and taxes.
              </li>
              <li>
                <strong>Material & Lighting Accuracy:</strong> Digital renders approximate daylight appearance; inspect physical swatches on site before ordering.
              </li>
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
