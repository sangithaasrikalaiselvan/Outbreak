import { DistrictData, ClimateData, RiskLevel } from "@/data/mockData";
import { Thermometer, Droplets, CloudRain } from "lucide-react";

type QuarterLabel = "Q1" | "Q2" | "Q3" | "Q4";

const QUARTER_LABEL: Record<QuarterLabel, string> = {
  Q1: "Dec\u2013Feb",
  Q2: "Mar\u2013Apr",
  Q3: "May\u2013Aug",
  Q4: "Sep\u2013Nov",
};

interface AnalyticsPanelProps {
  district: DistrictData | null;
  climate: ClimateData;
  selectedQuarter?: QuarterLabel | null;
}

const riskBadgeClass: Record<RiskLevel, string> = {
  normal: "risk-badge-normal",
  watch: "risk-badge-watch",
  warning: "risk-badge-warning",
  critical: "risk-badge-critical",
};

function ProgressBar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex justify-between text-xs">
        <span className="text-muted-foreground">{label}</span>
        <span className="mono-text font-medium" style={{ color }}>{value}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-secondary overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700"
          style={{ width: `${value}%`, background: color }}
        />
      </div>
    </div>
  );
}

export default function AnalyticsPanel({ district, climate, selectedQuarter = null }: AnalyticsPanelProps) {
  const d = district;

  return (
    <div className="w-72 shrink-0 flex flex-col gap-3">
      {/* Outbreak Risk Card */}
      <div className="glass-card p-4">
        <span className="section-title">Outbreak Risk</span>
        {d ? (
          <div className="mt-3 space-y-3">
            <div className="flex items-center justify-between">
              <span className={riskBadgeClass[d.riskLevel]}>{d.riskLevel}</span>
              <span className="mono-text text-sm font-semibold text-primary">{d.confidence}%</span>
            </div>
            <p className="text-xs text-muted-foreground leading-relaxed">{d.explanation}</p>
          </div>
        ) : (
          <p className="text-xs text-muted-foreground mt-3">Select a district to view risk analysis.</p>
        )}
      </div>

      {/* Contributing Signals */}
      <div className="glass-card p-4">
        <span className="section-title">Contributing Signals</span>
        {d ? (
          <div className="mt-3 space-y-3">
            {/* Phase 4 — quarter-specific case count (additive, shown only when a quarter is active) */}
            {selectedQuarter && (
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">
                  Quarter Cases ({QUARTER_LABEL[selectedQuarter]})
                </span>
                <span className="mono-text font-semibold text-primary">
                  {d.quarter_breakdown_v3?.[selectedQuarter] ?? 0}
                </span>
              </div>
            )}
            <ProgressBar label="Fever Cases ↑" value={d.feverCases} color="hsl(0, 80%, 55%)" />
            <ProgressBar label="ER Load ↑" value={d.erLoad} color="hsl(28, 90%, 55%)" />
            <ProgressBar label="ICU Usage ↑" value={d.icuUsage} color="hsl(48, 90%, 55%)" />
          </div>
        ) : (
          <p className="text-xs text-muted-foreground mt-3">No district selected.</p>
        )}
      </div>

      {/* Climate Snapshot */}
      <div className="glass-card p-4">
        <span className="section-title">Climate Snapshot</span>
        <div className="mt-3 space-y-3">
          <div className="flex items-center gap-3">
            <Thermometer className="w-4 h-4 text-risk-warning" />
            <span className="text-sm text-foreground">{climate.temperature}°C</span>
            <span className="text-xs text-muted-foreground">Temperature</span>
          </div>
          <div className="flex items-center gap-3">
            <Droplets className="w-4 h-4 text-primary" />
            <span className="text-sm text-foreground">{climate.humidity}%</span>
            <span className="text-xs text-muted-foreground">Humidity</span>
          </div>
          <div className="flex items-center gap-3">
            <CloudRain className="w-4 h-4 text-risk-watch" />
            <span className="text-sm text-foreground">{climate.rainfallIndex}</span>
            <span className="text-xs text-muted-foreground">Rainfall Index</span>
          </div>
        </div>
      </div>
    </div>
  );
}
