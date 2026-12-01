"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Stage, Layer, Image as KonvaImage, Line, Circle, Label, Tag, Text } from "react-konva";
import type Konva from "konva";
import { REGION_META, type DetectedRegion, type Point2D } from "@/types/renovation";

export type EditorTool = "select" | "smart_click" | "draw";

interface RegionCanvasEditorProps {
  imageUrl: string;
  imageWidth: number;
  imageHeight: number;
  regions: DetectedRegion[];
  selectedRegionId: string | null;
  activeTool: EditorTool;
  onSelectRegion: (id: string | null) => void;
  onUpdateRegionPolygon: (id: string, polygon: Point2D[]) => void;
  onSmartClickPoint: (xNorm: number, yNorm: number) => void;
  onFinishDrawnPolygon: (polygon: Point2D[]) => void;
  isSegmentingPoint?: boolean;
}

export default function RegionCanvasEditor({
  imageUrl,
  imageWidth,
  imageHeight,
  regions,
  selectedRegionId,
  activeTool,
  onSelectRegion,
  onUpdateRegionPolygon,
  onSmartClickPoint,
  onFinishDrawnPolygon,
  isSegmentingPoint = false,
}: RegionCanvasEditorProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [stageWidth, setStageWidth] = useState(760);
  const [loadedImage, setLoadedImage] = useState<HTMLImageElement | null>(null);
  const [draftPoints, setDraftPoints] = useState<Point2D[]>([]);

  useEffect(() => {
    const img = new window.Image();
    img.crossOrigin = "anonymous";
    img.onload = () => setLoadedImage(img);
    img.src = imageUrl;
  }, [imageUrl]);

  useEffect(() => {
    const updateWidth = () => {
      if (containerRef.current) {
        const w = Math.max(320, Math.min(920, containerRef.current.clientWidth));
        setStageWidth(w);
      }
    };
    updateWidth();
    window.addEventListener("resize", updateWidth);
    return () => window.removeEventListener("resize", updateWidth);
  }, []);

  useEffect(() => {
    if (activeTool !== "draw" && draftPoints.length > 0) {
      setDraftPoints([]);
    }
  }, [activeTool, draftPoints.length]);

  const aspect = imageHeight > 0 && imageWidth > 0 ? imageHeight / imageWidth : 0.6667;
  const stageHeight = Math.round(stageWidth * aspect);

  const handleStageClick = (e: Konva.KonvaEventObject<MouseEvent | TouchEvent>) => {
    const stage = e.target.getStage();
    if (!stage) return;
    const pos = stage.getPointerPosition();
    if (!pos) return;
    const xNorm = Math.max(0, Math.min(1, pos.x / stageWidth));
    const yNorm = Math.max(0, Math.min(1, pos.y / stageHeight));

    if (activeTool === "smart_click") {
      onSmartClickPoint(xNorm, yNorm);
      return;
    }

    if (activeTool === "draw") {
      setDraftPoints((prev) => [...prev, { x: Number(xNorm.toFixed(4)), y: Number(yNorm.toFixed(4)) }]);
      return;
    }

    // Clicked empty background in select mode
    if (e.target === stage || e.target.getClassName() === "Image") {
      onSelectRegion(null);
    }
  };

  const handleVertexDrag = (region: DetectedRegion, vertexIdx: number, nx: number, ny: number) => {
    const clampedX = Math.max(0, Math.min(1, nx / stageWidth));
    const clampedY = Math.max(0, Math.min(1, ny / stageHeight));
    const updated = region.polygon.map((p, idx) =>
      idx === vertexIdx
        ? { x: Number(clampedX.toFixed(4)), y: Number(clampedY.toFixed(4)) }
        : p
    );
    onUpdateRegionPolygon(region.id, updated);
  };

  const selectedRegion = useMemo(
    () => regions.find((r) => r.id === selectedRegionId) || null,
    [regions, selectedRegionId]
  );

  return (
    <div ref={containerRef} className="relative w-full select-none">
      {activeTool === "draw" && (
        <div className="mb-2 flex items-center justify-between rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <span>
            Click points around the area you want to add ({draftPoints.length} point
            {draftPoints.length === 1 ? "" : "s"} placed).
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setDraftPoints([])}
              className="rounded border border-amber-400 bg-white px-2.5 py-1 font-medium text-amber-800 hover:bg-amber-100"
            >
              Clear
            </button>
            <button
              type="button"
              disabled={draftPoints.length < 3}
              onClick={() => {
                onFinishDrawnPolygon(draftPoints);
                setDraftPoints([]);
              }}
              className="rounded bg-amber-600 px-2.5 py-1 font-medium text-white hover:bg-amber-700 disabled:opacity-40"
            >
              Finish Polygon
            </button>
          </div>
        </div>
      )}

      {activeTool === "smart_click" && (
        <div className="mb-2 flex items-center justify-between rounded-lg border border-sky-300 bg-sky-50 px-3 py-2 text-xs text-sky-900">
          <span>
            {isSegmentingPoint
              ? "Running SAM 2.1 segmentation around your clicked point..."
              : "Click directly on any wall, pillar, balcony, gate, or window to auto-detect its boundary."}
          </span>
        </div>
      )}

      <div
        className={`overflow-hidden rounded-xl border border-slate-200 bg-slate-900 shadow-sm ${
          activeTool === "select" ? "cursor-default" : "cursor-crosshair"
        }`}
      >
        <Stage width={stageWidth} height={stageHeight} onClick={handleStageClick} onTap={handleStageClick}>
          <Layer>
            {loadedImage && (
              <KonvaImage image={loadedImage} width={stageWidth} height={stageHeight} />
            )}

            {regions.map((region) => {
              const meta = REGION_META[region.label] || REGION_META.main_wall;
              const isSelected = region.id === selectedRegionId;
              const flatPts = region.polygon.flatMap((p) => [p.x * stageWidth, p.y * stageHeight]);
              if (flatPts.length < 6) return null;

              const cx =
                (region.polygon.reduce((acc, p) => acc + p.x, 0) / region.polygon.length) *
                stageWidth;
              const cy =
                (region.polygon.reduce((acc, p) => acc + p.y, 0) / region.polygon.length) *
                stageHeight;

              return (
                <React.Fragment key={region.id}>
                  <Line
                    points={flatPts}
                    closed
                    fill={isSelected ? `${meta.color}55` : `${meta.color}2b`}
                    stroke={isSelected ? "#ffffff" : meta.color}
                    strokeWidth={isSelected ? 2.5 : 1.5}
                    onClick={(e) => {
                      if (activeTool === "select") {
                        e.cancelBubble = true;
                        onSelectRegion(region.id);
                      }
                    }}
                    onTap={(e) => {
                      if (activeTool === "select") {
                        e.cancelBubble = true;
                        onSelectRegion(region.id);
                      }
                    }}
                  />

                  <Label x={Math.max(8, Math.min(stageWidth - 130, cx - 45))} y={Math.max(8, cy - 12)}>
                    <Tag
                      fill={isSelected ? "#0f172a" : "rgba(15,23,42,0.72)"}
                      cornerRadius={4}
                      stroke={meta.color}
                      strokeWidth={1}
                    />
                    <Text
                      text={`${region.display_name}${region.estimated_sqft > 0 ? ` (${region.estimated_sqft} ft²)` : ""}`}
                      fontSize={11}
                      padding={4}
                      fill="#ffffff"
                    />
                  </Label>
                </React.Fragment>
              );
            })}

            {selectedRegion &&
              activeTool === "select" &&
              selectedRegion.polygon.map((p, idx) => (
                <Circle
                  key={`${selectedRegion.id}_v_${idx}`}
                  x={p.x * stageWidth}
                  y={p.y * stageHeight}
                  radius={6}
                  fill="#ffffff"
                  stroke="#0f172a"
                  strokeWidth={2}
                  draggable
                  onDragMove={(e) =>
                    handleVertexDrag(selectedRegion, idx, e.target.x(), e.target.y())
                  }
                />
              ))}

            {draftPoints.length > 0 && (
              <>
                <Line
                  points={draftPoints.flatMap((p) => [p.x * stageWidth, p.y * stageHeight])}
                  stroke="#f59e0b"
                  strokeWidth={2.5}
                  dash={[6, 4]}
                />
                {draftPoints.map((p, i) => (
                  <Circle
                    key={`draft_${i}`}
                    x={p.x * stageWidth}
                    y={p.y * stageHeight}
                    radius={5}
                    fill="#f59e0b"
                    stroke="#ffffff"
                    strokeWidth={1.5}
                  />
                ))}
              </>
            )}
          </Layer>
        </Stage>
      </div>
    </div>
  );
}
