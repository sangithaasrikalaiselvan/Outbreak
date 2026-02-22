import { useMemo } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { getTrendData, hospitalsByDistrict, getDistrictData } from "@/data/mockData";
import { TrendingUp, TrendingDown } from "lucide-react";

interface OutbreakPredictionsProps {
  seasonKey: string;
  dayOffset: number;
}

export default function OutbreakPredictions({ seasonKey, dayOffset }: OutbreakPredictionsProps) {
  const trendData = useMemo(() => {
    const all = getTrendData(seasonKey, 60);
    return all.slice(0, Math.max(1, Math.min(dayOffset + 1, 60)));
  }, [seasonKey, dayOffset]);

  const districts = useMemo(() => getDistrictData(seasonKey, dayOffset), [seasonKey, dayOffset]);

  return (
    <div className="flex-1 flex flex-col gap-4 animate-fade-in">
      {/* Growth Chart */}
      <div className="glass-card p-5 flex-1">
        <span className="section-title">Risk Growth Over Time</span>
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trendData}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(200, 30%, 20%)" />
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: "hsl(200, 20%, 55%)" }} interval="preserveStartEnd" />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "hsl(200, 20%, 55%)" }} />
              <Tooltip
                contentStyle={{
                  background: "hsl(210, 32%, 16%)",
                  border: "1px solid hsl(200, 30%, 28%)",
                  borderRadius: 8,
                  fontSize: 12,
                  color: "hsl(190, 80%, 92%)",
                }}
              />
              <Line
                type="monotone"
                dataKey="risk"
                stroke="hsl(185, 72%, 48%)"
                strokeWidth={2}
                dot={false}
                animationDuration={300}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* District Breakdown */}
      <div className="glass-card p-5">
        <span className="section-title">District & Hospital Breakdown</span>
        <div className="mt-3 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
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
