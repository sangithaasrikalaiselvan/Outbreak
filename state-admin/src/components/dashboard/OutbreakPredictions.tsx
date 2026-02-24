import { useMemo } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { getTrendData, hospitalsByDistrict, getDistrictData } from "@/data/mockData";
import { TrendingUp, TrendingDown, Brain, AlertTriangle, CheckCircle2, Database } from "lucide-react";
import { BackendPrediction } from "@/hooks/useBackendData";

type QuarterLabel = "Q1" | "Q2" | "Q3" | "Q4";

const QUARTER_DISPLAY: Record<QuarterLabel, string> = {
  Q1: "Q1 (Dec\u2013Feb)",
  Q2: "Q2 (Mar\u2013Apr)",
  Q3: "Q3 (May\u2013Aug)",
  Q4: "Q4 (Sep\u2013Nov)",
};

interface OutbreakPredictionsProps {
  seasonKey: string;
  dayOffset: number;
  predictions?: BackendPrediction[];
  hasRealData?: boolean;
  selectedQuarter?: QuarterLabel | null;
}

const riskClassLabel = ["Low", "Moderate", "High"];
const riskClassColor = [
  "hsl(152,60%,42%)",   // green
  "hsl(38,92%,50%)",    // amber
  "hsl(0,72%,51%)",    // red
];

function RiskBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const color = value > 0.65 ? riskClassColor[2] : value > 0.35 ? riskClassColor[1] : riskClassColor[0];
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 rounded-full bg-secondary overflow-hidden">
        <div className="h-full rounded-full transition-all duration-700" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="mono-text text-xs font-semibold" style={{ color }}>{pct}%</span>
    </div>
  );
}

export default function OutbreakPredictions({ seasonKey, dayOffset, predictions = [], hasRealData = false, selectedQuarter = null }: OutbreakPredictionsProps) {
  const trendData = useMemo(() => {
    const all = getTrendData(seasonKey, 60);
    return all.slice(0, Math.max(1, Math.min(dayOffset + 1, 60)));
  }, [seasonKey, dayOffset]);

  const districts = useMemo(() => getDistrictData(seasonKey, dayOffset), [seasonKey, dayOffset]);

  return (
    <div className="flex-1 flex flex-col gap-4 animate-fade-in overflow-auto">

      {/* ── Real ML Predictions panel ─────────────────────────────── */}
      {predictions.length > 0 ? (
        <div className="glass-card p-5">
          <div className="flex items-center gap-2 mb-4">
            <Brain className="w-4 h-4 text-primary" />
            <span className="section-title">ML Outbreak Predictions</span>
            <span className="ml-auto flex items-center gap-1 text-xs text-emerald-400 mono-text">
              <Database className="w-3 h-3" /> LIVE — {predictions.length} district{predictions.length !== 1 ? "s" : ""}
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {[...predictions]
              .sort((a, b) => b.outbreak_risk - a.outbreak_risk)
              .map(p => {
                const cls = p.outbreak_risk > 0.65 ? 2 : p.outbreak_risk > 0.35 ? 1 : 0;
                return (
                  <div key={p.district_id} className="glass-card-hover p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-semibold text-foreground capitalize">
                        {p.district_id.replace(/-/g, " ")}
                      </span>
                      <span
                        className="text-xs font-bold px-2 py-0.5 rounded-full"
                        style={{ background: `${riskClassColor[cls]}22`, color: riskClassColor[cls] }}
                      >
                        {riskClassLabel[cls]}
                      </span>
                    </div>
                    <RiskBar value={p.outbreak_risk} />
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>Confidence: <span className="text-foreground font-medium">{p.confidence.toFixed(1)}%</span></span>
                      <span>{new Date(p.time_bucket).toLocaleDateString("en-GB", { day: "2-digit", month: "short" })}</span>
                    </div>
                    {p.drivers.length > 0 && (
                      <div className="text-xs text-muted-foreground">
                        <span className="text-foreground/60">Drivers: </span>
                        {p.drivers.slice(0, 3).join(", ")}
                      </div>
                    )}
                  </div>
                );
              })}
          </div>
        </div>
      ) : (
        <div className="glass-card p-5">
          <div className="flex items-center gap-2 mb-2">
            <Brain className="w-4 h-4 text-muted-foreground" />
            <span className="section-title">ML Outbreak Predictions</span>
            {selectedQuarter && (
              <span className="ml-auto text-xs mono-text text-muted-foreground">
                {QUARTER_DISPLAY[selectedQuarter]}
              </span>
            )}
          </div>
          {selectedQuarter ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground py-4">
              <CheckCircle2 className="w-4 h-4 text-risk-normal" />
              No risk detected for {QUARTER_DISPLAY[selectedQuarter]}. Run{" "}
              <strong className="text-foreground mx-1">POST /api/state-admin/run-predictions?quarter={selectedQuarter}</strong>
              to generate quarter-specific ML results.
            </div>
          ) : (
            <div className="flex items-center gap-2 text-sm text-muted-foreground py-4">
              <AlertTriangle className="w-4 h-4 text-risk-watch" />
              No predictions yet. Run <strong className="text-foreground mx-1">POST /api/state-admin/aggregate</strong>
              then <strong className="text-foreground mx-1">POST /api/state-admin/run-predictions</strong> to generate real ML results.
            </div>
          )}
        </div>
      )}

      {/* ── Simulated Risk Growth chart (always shown as context) ─── */}
      <div className="glass-card p-5">
        <div className="flex items-center gap-2 mb-3">
          <span className="section-title">Simulated Risk Growth Over Time</span>
          {!hasRealData && (
            <span className="text-xs text-muted-foreground ml-auto">(mock data)</span>
          )}
        </div>
        <div className="h-48">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trendData}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(200, 30%, 20%)" />
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: "hsl(200, 20%, 55%)" }} interval="preserveStartEnd" />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "hsl(200, 20%, 55%)" }} />
              <Tooltip
                contentStyle={{
                  background: "hsl(210, 32%, 16%)",
                  border: "1px solid hsl(200, 30%, 28%)",
                  borderRadius: 8, fontSize: 12,
                  color: "hsl(190, 80%, 92%)",
                }}
              />
              <Line type="monotone" dataKey="risk" stroke="hsl(185, 72%, 48%)" strokeWidth={2} dot={false} animationDuration={300} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* ── District breakdown ─────────────────────────────────────── */}
      <div className="glass-card p-5">
        <div className="flex items-center gap-2 mb-3">
          <span className="section-title">District & Hospital Breakdown</span>
          {hasRealData && (
            <span className="flex items-center gap-1 text-xs text-emerald-400 mono-text ml-auto">
              <CheckCircle2 className="w-3 h-3" /> Real aggregated data
            </span>
          )}
        </div>
        <div className="mt-1 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {districts.map(d => {
            const isGrowing = d.feverCases > 40;
            return (
              <div key={d.id} className="glass-card-hover p-3">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-semibold text-foreground">{d.name}</span>
                  {isGrowing ? (
                    <span className="flex items-center gap-1 text-risk-critical text-xs font-medium">
                      <TrendingUp className="w-3 h-3" /> Rising
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-risk-normal text-xs font-medium">
                      <TrendingDown className="w-3 h-3" /> Stable
                    </span>
                  )}
                </div>
                <div className="text-xs text-muted-foreground space-y-1">
                  {(hospitalsByDistrict[d.name] || []).map(h => (
                    <div key={h}>• {h}</div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
