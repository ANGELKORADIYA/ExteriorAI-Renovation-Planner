"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronUp, Info, RotateCcw, ShieldCheck } from "lucide-react";
import type { CurrencyCode, EstimateResponse, RateOverride } from "@/types/renovation";

interface CostBreakdownPanelProps {
  estimate: EstimateResponse | null;
  currency: CurrencyCode;
  rateOverrides: Record<string, RateOverride>;
  onChangeCurrency: (c: CurrencyCode) => void;
  onUpdateRateOverride: (regionId: string, patch: RateOverride) => void;
  onResetRates: () => void;
  onExportCsv: () => void;
}

export default function CostBreakdownPanel({
  estimate,
  currency,
  rateOverrides,
  onChangeCurrency,
  onUpdateRateOverride,
  onResetRates,
  onExportCsv,
}: CostBreakdownPanelProps) {
  const [expandedRegionId, setExpandedRegionId] = useState<string | null>(null);

  if (!estimate || estimate.items.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-sm text-slate-500">
        Assign materials to one or more detected building regions in Step 3 to generate material quantities and an itemized cost estimate.
      </div>
    );
  }

  const sym = estimate.currency_symbol;
  const confStyle =
    estimate.calibration.confidence === "high"
      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
      : estimate.calibration.confidence === "medium"
        ? "bg-amber-50 text-amber-800 border-amber-200"
        : "bg-rose-50 text-rose-800 border-rose-200";

  return (
    <div className="space-y-5">
      {/* Calibration & Currency Header */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${confStyle}`}>
              <ShieldCheck className="h-3.5 w-3.5" />
              {estimate.calibration.confidence.toUpperCase()} SCALE CONFIDENCE
            </span>
            <span className="text-xs text-slate-500">
              {estimate.calibration.pixels_per_foot.toFixed(1)} px / ft
            </span>
          </div>
          <p className="text-xs text-slate-600">{estimate.calibration.explanation}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => onChangeCurrency("INR")}
              className={`rounded-md px-3 py-1.5 font-semibold transition ${
                currency === "INR" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"
              }`}
            >
              INR (₹)
            </button>
            <button
              type="button"
              onClick={() => onChangeCurrency("USD")}
              className={`rounded-md px-3 py-1.5 font-semibold transition ${
                currency === "USD" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"
              }`}
            >
              USD ($)
            </button>
          </div>
          {Object.keys(rateOverrides).length > 0 && (
            <button
              type="button"
              onClick={onResetRates}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Rates
            </button>
          )}
          <button
            type="button"
            onClick={onExportCsv}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Export CSV
          </button>
        </div>
      </div>

      {/* Totals Summary Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Materials Total</p>
          <p className="mt-1 text-xl font-bold text-slate-900">
            {sym}
            {estimate.total_material_cost.toLocaleString()}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Labor Installation</p>
          <p className="mt-1 text-xl font-bold text-slate-900">
            {sym}
            {estimate.total_labor_cost.toLocaleString()}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Prep & Scaffolding</p>
          <p className="mt-1 text-xl font-bold text-slate-900">
            {sym}
            {estimate.total_prep_cost.toLocaleString()}
          </p>
        </div>
        <div className="rounded-xl border border-orange-200 bg-gradient-to-br from-orange-50 to-amber-50 p-4">
          <p className="text-xs font-semibold text-orange-800">Estimated Grand Total</p>
          <p className="mt-1 text-2xl font-extrabold text-orange-700">
            {sym}
            {estimate.grand_total.toLocaleString()}
          </p>
        </div>
      </div>

      {/* Category Subtotals */}
      <div className="flex flex-wrap gap-2">
        {estimate.category_summaries.map((cat) => (
          <div
            key={cat.category}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
          >
            <span className="font-semibold text-slate-800">{cat.category_label}:</span>{" "}
            <span className="font-bold text-slate-900">
              {sym}
              {cat.total_cost.toLocaleString()}
            </span>
          </div>
        ))}
      </div>

      {/* Editable Itemized Cost Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-600">
            <tr>
              <th className="px-3 py-3">Region & Material</th>
              <th className="px-3 py-3">Measured Size</th>
              <th className="px-3 py-3">Qty Needed</th>
              <th className="px-3 py-3">Wastage %</th>
              <th className="px-3 py-3">Mat. Rate ({sym})</th>
              <th className="px-3 py-3">Labor Rate ({sym})</th>
              <th className="px-3 py-3">Total ({sym})</th>
              <th className="px-3 py-3 text-right">Math</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {estimate.items.map((item) => {
              const isExpanded = expandedRegionId === item.region_id;
              return (
                <React.Fragment key={item.region_id}>
                  <tr className="hover:bg-slate-50/70">
                    <td className="px-3 py-3">
                      <div className="font-semibold text-slate-900">{item.region_name}</div>
                      <div className="text-[11px] text-slate-500">{item.material_name}</div>
                    </td>
                    <td className="px-3 py-3 font-medium text-slate-700">
                      {item.rate_unit === "r.ft"
                        ? `${item.base_linear_ft.toFixed(1)} r.ft`
                        : `${item.base_area_sqft.toFixed(1)} sq.ft`}
                    </td>
                    <td className="px-3 py-3">
                      <div className="font-semibold text-slate-900">
                        {item.effective_quantity} {item.quantity_unit}
                      </div>
                      {item.pack_breakdown && (
                        <div className="text-[10px] text-slate-500">{item.pack_breakdown}</div>
                      )}
                      {item.primer_liters !== null && item.primer_liters !== undefined && (
                        <div className="text-[10px] text-slate-500">
                          + {item.primer_liters} L primer
                        </div>
                      )}
                      {item.posts_count !== null && item.posts_count !== undefined && (
                        <div className="text-[10px] text-slate-500">
                          + ~{item.posts_count} support posts
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="number"
                        min={0}
                        max={40}
                        step={1}
                        aria-label={`Wastage percentage for ${item.region_name}`}
                        value={item.wastage_pct}
                        onChange={(e) =>
                          onUpdateRateOverride(item.region_id, {
                            wastage_pct: Math.max(0, Number(e.target.value) || 0),
                          })
                        }
                        className="w-16 rounded border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-900 focus:border-orange-500 focus:outline-none"
                      />
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="number"
                        min={0}
                        step={currency === "INR" ? 5 : 0.25}
                        aria-label={`Material rate for ${item.region_name}`}
                        value={item.material_rate}
                        onChange={(e) =>
                          onUpdateRateOverride(item.region_id, {
                            material_rate: Math.max(0, Number(e.target.value) || 0),
                          })
                        }
                        className="w-20 rounded border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-900 focus:border-orange-500 focus:outline-none"
                      />
                      <span className="ml-1 text-[10px] font-medium text-slate-600">/{item.rate_unit}</span>
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="number"
                        min={0}
                        step={currency === "INR" ? 5 : 0.25}
                        aria-label={`Labor rate for ${item.region_name}`}
                        value={item.labor_rate}
                        onChange={(e) =>
                          onUpdateRateOverride(item.region_id, {
                            labor_rate: Math.max(0, Number(e.target.value) || 0),
                          })
                        }
                        className="w-20 rounded border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-900 focus:border-orange-500 focus:outline-none"
                      />
                      <span className="ml-1 text-[10px] font-medium text-slate-600">/{item.rate_unit}</span>
                    </td>
                    <td className="px-3 py-3 font-bold text-slate-900">
                      {sym}
                      {item.total_cost.toLocaleString()}
                    </td>
                    <td className="px-3 py-3 text-right">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedRegionId(isExpanded ? null : item.region_id)
                        }
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        Details
                        {isExpanded ? (
                          <ChevronUp className="h-3 w-3" />
                        ) : (
                          <ChevronDown className="h-3 w-3" />
                        )}
                      </button>
                    </td>
                  </tr>

                  {isExpanded && (
                    <tr className="bg-slate-50/90">
                      <td colSpan={8} className="px-4 py-3">
                        <div className="grid gap-3 md:grid-cols-2">
                          <div>
                            <p className="text-[11px] font-bold uppercase tracking-wide text-slate-600">
                              Calculation Breakdown
                            </p>
                            <ul className="mt-1.5 space-y-1 text-xs text-slate-700">
                              {item.formula_steps.map((s, idx) => (
                                <li key={idx} className="flex items-start gap-1.5">
                                  <span className="font-mono text-orange-600">{idx + 1}.</span>
                                  <span>{s}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                          <div className="rounded-lg border border-slate-200 bg-white p-3">
                            <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-slate-600">
                              <Info className="h-3.5 w-3.5 text-sky-600" />
                              Durability & Material Advisory
                            </div>
                            <p className="mt-1 text-xs text-slate-700">{item.advisory_note}</p>
                            <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-600">
                              <span className="rounded bg-slate-100 px-2 py-0.5">
                                Expected Life: <strong>{item.durability_years}</strong>
                              </span>
                              <span className="rounded bg-slate-100 px-2 py-0.5">
                                Maintenance: <strong>{item.maintenance_level}</strong>
                              </span>
                            </div>
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
