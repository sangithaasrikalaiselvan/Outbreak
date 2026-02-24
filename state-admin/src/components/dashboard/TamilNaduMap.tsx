import { DistrictData, RiskLevel } from "@/data/mockData";
import { useState } from "react";

type QuarterLabel = "Q1" | "Q2" | "Q3" | "Q4";

interface TamilNaduMapProps {
  districts: DistrictData[];
  selectedDistrict: string | null;
  onSelectDistrict: (id: string) => void;
  selectedQuarter?: QuarterLabel | null;
}

/** Additive tint color applied as a semi-transparent SVG overlay (opacity 0.15, purely visual) */
const QUARTER_TINT: Record<QuarterLabel, string> = {
  Q1: "hsl(220, 80%, 65%)",   // cooler blue bias — Dec–Feb
  Q2: "hsl(55,  85%, 60%)",   // yellow-green — Mar–Apr
  Q3: "hsl(35,  90%, 65%)",   // warmer orange/yellow bias — May–Aug
  Q4: "hsl(155, 60%, 55%)",   // neutral cool-green bias — Sep–Nov
};

const QUARTER_DISPLAY: Record<QuarterLabel, string> = {
  Q1: "Q1 (Dec\u2013Feb)",
  Q2: "Q2 (Mar\u2013Apr)",
  Q3: "Q3 (May\u2013Aug)",
  Q4: "Q4 (Sep\u2013Nov)",
};

const riskColors: Record<RiskLevel, string> = {
  normal: "hsl(142, 60%, 45%)",
  watch: "hsl(48, 90%, 55%)",
  warning: "hsl(28, 90%, 55%)",
  critical: "hsl(0, 80%, 55%)",
};

// Simplified Tamil Nadu district regions as SVG paths
const districtPaths: Record<string, string> = {
  chennai: "M 165 95 L 180 85 L 195 90 L 200 105 L 190 120 L 175 118 L 165 108 Z",
  thiruvallur: "M 140 70 L 165 60 L 180 85 L 165 95 L 165 108 L 145 105 L 135 85 Z",
  kanchipuram: "M 145 105 L 175 118 L 190 120 L 185 145 L 170 155 L 145 148 L 135 130 Z",
  chengalpattu: "M 135 130 L 145 148 L 170 155 L 165 175 L 145 185 L 125 170 L 120 148 Z",
  viluppuram: "M 120 148 L 125 170 L 145 185 L 155 210 L 140 230 L 110 220 L 100 190 L 105 165 Z",
};

export default function TamilNaduMap({ districts, selectedDistrict, onSelectDistrict, selectedQuarter = null }: TamilNaduMapProps) {
  const [hoveredDistrict, setHoveredDistrict] = useState<string | null>(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });

  const hoveredData = districts.find(d => d.id === hoveredDistrict);

  // Heatmap intensity: when a quarter is active, normalise against the
  // quarter-specific count; otherwise fall back to feverCases.
  // Both paths are purely read-only — no data or risk logic is changed.
  const intensityMax = selectedQuarter
    ? Math.max(1, ...districts.map(d => d.quarter_breakdown_v3?.[selectedQuarter] ?? 0))
    : Math.max(1, ...districts.map(d => d.feverCases));

  const districtIntensity = (d: DistrictData): number => {
    const count = selectedQuarter
      ? (d.quarter_breakdown_v3?.[selectedQuarter] ?? 0)
      : d.feverCases;
    // Scale 0.25 (zero cases, still visible) → 0.90 (max cases)
    return 0.25 + 0.65 * Math.min(count / intensityMax, 1);
  };

  return (
    <div className="glass-card p-4 flex-1 min-h-[400px] relative">
      {/* Title row */}
      <span className="section-title">Tamil Nadu District Heatmap</span>

      {/* Phase 3 — quarter data label (non-intrusive, shown only when a quarter is active) */}
      {selectedQuarter ? (
        <p className="text-xs text-muted-foreground mt-0.5 mb-1">
          Showing data for:{" "}
          <span className="font-semibold text-foreground/80">{QUARTER_DISPLAY[selectedQuarter]}</span>
        </p>
      ) : (
        <p className="text-xs text-muted-foreground mt-0.5 mb-1">
          Showing data for: <span className="font-semibold text-foreground/80">All quarters</span>
        </p>
      )}

      <svg
        viewBox="60 30 180 230"
        className="w-full h-full max-h-[420px] mt-2"
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          setTooltipPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
        }}
      >
        {/* TN Outline */}
        <path
          d="M 100 30 L 140 25 L 175 35 L 200 60 L 210 90 L 200 105 L 195 135 L 185 160 L 170 190 L 155 210 L 140 230 L 120 250 L 100 240 L 85 210 L 80 180 L 85 150 L 90 120 L 95 85 L 100 50 Z"
          fill="hsl(210, 30%, 14%)"
          stroke="hsl(200, 30%, 30%)"
          strokeWidth="1"
        />
        {districts.map(d => {
          const path = districtPaths[d.id];
          if (!path) return null;
          const isSelected = selectedDistrict === d.id;
          const isHovered = hoveredDistrict === d.id;
          return (
            <path
              key={d.id}
              d={path}
              fill={riskColors[d.riskLevel]}
              fillOpacity={isSelected ? Math.min(0.95, districtIntensity(d) + 0.15) : isHovered ? Math.min(0.90, districtIntensity(d) + 0.07) : districtIntensity(d)}
              stroke={isSelected ? "hsl(185, 80%, 70%)" : "hsl(210, 30%, 25%)"}
              strokeWidth={isSelected ? 2.5 : 1}
              className="cursor-pointer transition-all duration-200"
              onMouseEnter={() => setHoveredDistrict(d.id)}
              onMouseLeave={() => setHoveredDistrict(null)}
              onClick={() => onSelectDistrict(d.id)}
              style={{ filter: isSelected ? "drop-shadow(0 0 8px hsl(185, 72%, 48%))" : undefined }}
            />
          );
        })}
        {/* Phase 2 — quarter tint overlay (additive, opacity ≤ 0.20, purely visual, no data logic) */}
        {selectedQuarter && (
          <rect
            x={60} y={30} width={180} height={230}
            fill={QUARTER_TINT[selectedQuarter]}
            fillOpacity={0.15}
            style={{ pointerEvents: "none" }}
          />
        )}

        {/* District Labels */}
        {districts.map(d => {
          const centers: Record<string, [number, number]> = {
            chennai: [180, 102],
            thiruvallur: [155, 82],
            kanchipuram: [158, 135],
            chengalpattu: [140, 162],
            viluppuram: [125, 195],
          };
          const c = centers[d.id];
          if (!c) return null;
          return (
            <text
              key={`label-${d.id}`}
              x={c[0]}
              y={c[1]}
              textAnchor="middle"
              fontSize="5"
              fill="hsl(190, 80%, 92%)"
              fontFamily="Inter, sans-serif"
              fontWeight="600"
              className="pointer-events-none select-none"
            >
              {d.name}
            </text>
          );
        })}
      </svg>

      {/* Phase 3 — legend subtitle */}
      <p className="text-[10px] text-muted-foreground/60 mt-1 text-right leading-tight">
        {selectedQuarter
          ? "Values reflect selected quarter only"
          : "Values reflect all quarters"}
      </p>

      {/* Tooltip */}
      {hoveredData && (
        <div
          className="absolute z-10 glass-card px-3 py-2 text-xs pointer-events-none"
          style={{ left: tooltipPos.x + 12, top: tooltipPos.y - 10 }}
        >
          <div className="font-semibold text-foreground">{hoveredData.name}</div>
          <div className="text-muted-foreground">
            Risk: <span className="capitalize font-medium" style={{ color: riskColors[hoveredData.riskLevel] }}>{hoveredData.riskLevel}</span>
          </div>
          <div className="text-muted-foreground">Cluster: {hoveredData.dominantCluster}</div>
          <div className="text-muted-foreground">Hospitals: {hoveredData.activeHospitals}</div>
          {selectedQuarter && (
            <div className="text-muted-foreground">
              {selectedQuarter} cases:{" "}
              <span className="font-medium text-foreground/80">
                {hoveredData.quarter_breakdown_v3?.[selectedQuarter] ?? 0}
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
