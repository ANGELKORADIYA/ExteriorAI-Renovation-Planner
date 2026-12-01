import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";
import type { DesignVariant, EstimateResponse } from "@/types/renovation";

async function loadImageDimensions(dataUrl: string): Promise<{ w: number; h: number }> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve({ w: img.width || 4, h: img.height || 3 });
    img.onerror = () => resolve({ w: 4, h: 3 });
    img.src = dataUrl;
  });
}

export async function exportContractorPdfReport(params: {
  projectTitle: string;
  originalImageUrl: string;
  activeVariant: DesignVariant;
  estimate: EstimateResponse;
}) {
  const { projectTitle, originalImageUrl, activeVariant, estimate } = params;
  const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const pageW = doc.internal.pageSize.getWidth();
  const margin = 14;

  // Header Banner
  doc.setFillColor(15, 23, 42);
  doc.rect(0, 0, pageW, 28, "F");
  doc.setTextColor(255, 255, 255);
  doc.setFontSize(16);
  doc.setFont("helvetica", "bold");
  doc.text("Exterior Renovation & Cost Estimate Report", margin, 13);
  doc.setFontSize(9.5);
  doc.setFont("helvetica", "normal");
  doc.text(
    `Project: ${projectTitle || "Untitled House"}   |   Design: ${activeVariant.name}   |   Generated: ${new Date().toLocaleDateString()}`,
    margin,
    21
  );

  // Visual Comparison Section
  let cursorY = 36;
  doc.setTextColor(15, 23, 42);
  doc.setFontSize(12);
  doc.setFont("helvetica", "bold");
  doc.text("1. Visual Comparison (Original vs. Redesigned)", margin, cursorY);
  cursorY += 4;

  const boxW = (pageW - margin * 2 - 6) / 2;
  const dims = await loadImageDimensions(originalImageUrl);
  const boxH = Math.min(58, Math.max(36, boxW * (dims.h / dims.w)));

  try {
    doc.addImage(originalImageUrl, "JPEG", margin, cursorY, boxW, boxH);
    doc.setFontSize(8.5);
    doc.setFont("helvetica", "normal");
    doc.text("Original Exterior", margin, cursorY + boxH + 4.5);

    const redesignedUrl = activeVariant.preview_url || originalImageUrl;
    doc.addImage(redesignedUrl, "JPEG", margin + boxW + 6, cursorY, boxW, boxH);
    doc.text(
      `Redesigned (${activeVariant.name})`,
      margin + boxW + 6,
      cursorY + boxH + 4.5
    );
  } catch {
    doc.setFontSize(9);
    doc.text("Visual previews omitted due to image format restrictions.", margin, cursorY + 10);
  }

  cursorY += boxH + 12;

  // Scale & Calibration Summary
  doc.setFontSize(12);
  doc.setFont("helvetica", "bold");
  doc.text("2. Measurement Calibration & Basis", margin, cursorY);
  cursorY += 5;
  doc.setFontSize(9);
  doc.setFont("helvetica", "normal");
  const calLines = doc.splitTextToSize(
    `Confidence: ${estimate.calibration.confidence.toUpperCase()} — ${estimate.calibration.explanation}`,
    pageW - margin * 2
  );
  doc.text(calLines, margin, cursorY);
  cursorY += calLines.length * 4.5 + 4;

  // Material Quantities & Cost Table
  doc.setFontSize(12);
  doc.setFont("helvetica", "bold");
  doc.text("3. Material Quantities & Cost Breakdown", margin, cursorY);
  cursorY += 3;

  const sym = estimate.currency === "INR" ? "INR " : "$";

  autoTable(doc, {
    startY: cursorY,
    head: [
      [
        "Region",
        "Selected Material",
        "Net Size",
        "Wastage",
        "Qty Required",
        "Material Cost",
        "Labor + Prep",
        "Line Total",
      ],
    ],
    body: estimate.items.map((item) => [
      item.region_name,
      item.material_name,
      item.rate_unit === "r.ft"
        ? `${item.base_linear_ft.toFixed(1)} r.ft`
        : `${item.base_area_sqft.toFixed(1)} sq.ft`,
      `${item.wastage_pct.toFixed(0)}%`,
      `${item.effective_quantity} ${item.quantity_unit}${item.pack_breakdown ? ` (${item.pack_breakdown})` : ""}`,
      `${sym}${item.material_cost.toLocaleString()}`,
      `${sym}${(item.labor_cost + item.prep_cost).toLocaleString()}`,
      `${sym}${item.total_cost.toLocaleString()}`,
    ]),
    styles: { fontSize: 8, cellPadding: 2.2 },
    headStyles: { fillColor: [30, 41, 59], textColor: 255 },
    margin: { left: margin, right: margin },
  });

  const tableEndY =
    (doc as unknown as { lastAutoTable?: { finalY: number } }).lastAutoTable?.finalY ||
    cursorY + 40;
  cursorY = tableEndY + 8;

  if (cursorY > 245) {
    doc.addPage();
    cursorY = 18;
  }

  // Grand Totals Summary Box
  doc.setFillColor(248, 250, 252);
  doc.setDrawColor(203, 213, 225);
  doc.roundedRect(margin, cursorY, pageW - margin * 2, 22, 2, 2, "FD");
  doc.setFontSize(10);
  doc.setFont("helvetica", "bold");
  doc.text(
    `Material Total: ${sym}${estimate.total_material_cost.toLocaleString()}   |   Labor: ${sym}${estimate.total_labor_cost.toLocaleString()}   |   Surface Prep: ${sym}${estimate.total_prep_cost.toLocaleString()}`,
    margin + 4,
    cursorY + 8
  );
  doc.setFontSize(12);
  doc.setTextColor(194, 65, 12);
  doc.text(
    `Estimated Grand Total: ${sym}${estimate.grand_total.toLocaleString()}`,
    margin + 4,
    cursorY + 17
  );

  cursorY += 30;
  if (cursorY > 245) {
    doc.addPage();
    cursorY = 18;
  }

  // Calculation Formulas & Limitations
  doc.setTextColor(15, 23, 42);
  doc.setFontSize(11);
  doc.setFont("helvetica", "bold");
  doc.text("4. Advisory Notes & Known System Limitations", margin, cursorY);
  cursorY += 5;
  doc.setFontSize(8.2);
  doc.setFont("helvetica", "normal");

  for (const lim of estimate.limitations) {
    const wrapped = doc.splitTextToSize(`• ${lim}`, pageW - margin * 2);
    if (cursorY + wrapped.length * 4 > 282) {
      doc.addPage();
      cursorY = 18;
    }
    doc.text(wrapped, margin, cursorY);
    cursorY += wrapped.length * 3.9 + 1.5;
  }

  const safeTitle = (projectTitle || "renovation-estimate")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-");
  doc.save(`${safeTitle}-contractor-report.pdf`);
}
