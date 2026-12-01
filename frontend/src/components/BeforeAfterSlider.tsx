"use client";

import React, { useState } from "react";

interface BeforeAfterSliderProps {
  originalUrl: string;
  redesignedUrl: string;
  redesignedLabel?: string;
}

export default function BeforeAfterSlider({
  originalUrl,
  redesignedUrl,
  redesignedLabel = "Redesigned",
}: BeforeAfterSliderProps) {
  const [splitPct, setSplitPct] = useState(52);
  const [viewMode, setViewMode] = useState<"slider" | "side_by_side">("slider");

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1">
            Left: Original
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-orange-50 px-2.5 py-1 text-orange-700">
            Right: {redesignedLabel}
          </span>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setViewMode("slider")}
            className={`rounded-md px-2.5 py-1 font-medium transition ${
              viewMode === "slider"
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Swipe Slider
          </button>
          <button
            type="button"
            onClick={() => setViewMode("side_by_side")}
            className={`rounded-md px-2.5 py-1 font-medium transition ${
              viewMode === "side_by_side"
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Side-by-Side
          </button>
        </div>
      </div>

      {viewMode === "slider" ? (
        <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-950 shadow-sm">
          {/* Base Layer: Redesigned Full Image */}
          <img
            src={redesignedUrl}
            alt="Redesigned house exterior"
            className="block h-auto w-full select-none object-contain"
          />

          {/* Clipped Overlay: Original Image */}
          <div
            className="pointer-events-none absolute inset-0 overflow-hidden"
            style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
          >
            <img
              src={originalUrl}
              alt="Original house exterior"
              className="block h-full w-full select-none object-cover"
            />
          </div>

          {/* Vertical Divider Line + Handle */}
          <div
            className="pointer-events-none absolute inset-y-0 w-0.5 bg-white shadow-[0_0_8px_rgba(0,0,0,0.6)]"
            style={{ left: `${splitPct}%` }}
          >
            <div className="absolute top-1/2 left-1/2 flex h-8 w-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white bg-slate-900/90 text-xs font-bold text-white shadow">
              ↔
            </div>
          </div>

          {/* Invisible Full-Area Range Input for Smooth Touch + Mouse Drag */}
          <input
            type="range"
            min={0}
            max={100}
            value={splitPct}
            aria-label="Comparison split percentage"
            onChange={(e) => setSplitPct(Number(e.target.value))}
            className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0"
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
            <div className="border-b border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600">
              Original Exterior
            </div>
            <img src={originalUrl} alt="Original exterior" className="block w-full object-contain" />
          </div>
          <div className="overflow-hidden rounded-xl border border-orange-200 bg-orange-50/30">
            <div className="border-b border-orange-200 px-3 py-1.5 text-xs font-semibold text-orange-800">
              {redesignedLabel}
            </div>
            <img src={redesignedUrl} alt="Redesigned exterior" className="block w-full object-contain" />
          </div>
        </div>
      )}
    </div>
  );
}
