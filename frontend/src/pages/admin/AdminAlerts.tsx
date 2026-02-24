import { useMemo, useState, useEffect, useCallback } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { AlertTriangle, CheckCircle, Bell, BellOff, Radio } from "lucide-react";
import { cn } from "@/lib/utils";
import { usePatients, Department } from "@/contexts/PatientContext";
import { API_BASE_URL } from "@/config/api";
import { useToast } from "@/hooks/use-toast";

// ── State Admin Notice types ──────────────────────────────────────────────────
interface StateAdminNotice {
  id: string;
  scope_type: string;
  scope_id: string | null;
  title: string;
  message: string;
  severity: string;
  category: string;
  actionRequired: boolean;
  createdAt: string;
  read: boolean;
}

// ── Hook: poll /api/hospital-notices every 5 s + SSE push ────────────────────
function useStateAdminNotices(districtId?: string) {
  const [notices, setNotices] = useState<StateAdminNotice[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const { toast } = useToast();

  const fetch = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (districtId) params.set("district_id", districtId);
      const r = await window.fetch(
        `${API_BASE_URL}/api/hospital-notices?${params}`,
        { headers: { "Content-Type": "application/json" } }
      );
      if (!r.ok) return;
      const d = await r.json();
      setNotices(d.notifications ?? []);
      setUnread(d.unread ?? 0);
    } catch {
      // backend unreachable — fail silently, keep previous data
    } finally {
      setLoading(false);
    }
  }, [districtId]);

  // Polling fallback (5 s) to stay in sync even if SSE misses an event
  useEffect(() => {
    fetch();
    const id = setInterval(fetch, 5000);
    return () => clearInterval(id);
  }, [fetch]);

  // SSE subscription — instant push when a new notice is broadcast
  useEffect(() => {
    if (!districtId) return;
    const url = `${API_BASE_URL}/api/hospital-notices/stream?district_id=${encodeURIComponent(districtId)}`;
    const es = new EventSource(url);

    es.onmessage = (event) => {
      try {
        const incoming: StateAdminNotice = JSON.parse(event.data);
        setNotices(prev => {
          // Avoid duplicate if polling already fetched it
          if (prev.some(n => n.id === incoming.id)) return prev;
          return [incoming, ...prev];
        });
        if (!incoming.read) setUnread(prev => prev + 1);

        // Show an instant toast for CRITICAL / WARNING notices
        const isHigh = incoming.severity === "CRITICAL" || incoming.severity === "HIGH";
        toast({
          title: `${isHigh ? "🚨" : "⚠️"} State Admin Notice`,
          description: incoming.title,
          variant: isHigh ? "destructive" : "default",
          duration: isHigh ? 12000 : 8000,
        });
      } catch { /* ignore malformed events */ }
    };

    es.onerror = () => {
      // Browser will auto-reconnect; close on component unmount only
      es.close();
    };

    return () => es.close();
  }, [districtId, toast]);

  const markRead = useCallback(async (id: string) => {
    try {
      await window.fetch(`${API_BASE_URL}/api/hospital-notices/${id}/read`, {
        method: "PATCH",
      });
      setNotices(prev =>
        prev.map(n => (n.id === id ? { ...n, read: true } : n))
      );
      setUnread(prev => Math.max(0, prev - 1));
    } catch {
      // ignore
    }
  }, []);

  return { notices, unread, loading, markRead, refresh: fetch };
}

const DEPARTMENTS: Department[] = ["Cardiology", "Neurology", "General Medicine", "Emergency", "Gynecology"];
const riskColors = ["hsl(152,60%,42%)", "hsl(38,92%,50%)", "hsl(0,72%,51%)"];

const AdminAlerts = () => {
  const { patients, departments } = usePatients();

  // Calculate department high-risk percentages from real patient data
  const deptRisk = useMemo(() => {
    const deptCounts: Record<string, { total: number; highRisk: number }> = {};
    DEPARTMENTS.forEach(d => deptCounts[d] = { total: 0, highRisk: 0 });
    
    patients.forEach(p => {
      if (deptCounts[p.department]) {
        deptCounts[p.department].total++;
        if (p.riskLevel === "High") {
          deptCounts[p.department].highRisk++;
        }
      }
    });
    
    return DEPARTMENTS.map(dept => ({
      dept,
      highRiskPct: deptCounts[dept].total > 0 
        ? Math.round((deptCounts[dept].highRisk / deptCounts[dept].total) * 100)
        : 0
    }));
  }, [patients]);

  // Calculate overall risk distribution from real patient data
  const riskDistribution = useMemo(() => {
    const counts = { Low: 0, Medium: 0, High: 0 };
    patients.forEach(p => {
      if (counts[p.riskLevel] !== undefined) {
        counts[p.riskLevel]++;
      }
    });
    return [
      { name: "Low", value: counts.Low },
      { name: "Medium", value: counts.Medium },
      { name: "High", value: counts.High },
    ];
  }, [patients]);

  // Generate dynamic alerts based on real data
  const alerts = useMemo(() => {
    const alertList: { condition: string; departments: string; triggered: boolean }[] = [];
    
    // High risk > 30% alert
    const highRiskDepts = deptRisk.filter(d => d.highRiskPct > 30).map(d => d.dept);
    alertList.push({
      condition: "High Risk > 30%",
      departments: highRiskDepts.length > 0 ? highRiskDepts.join(", ") : "None",
      triggered: highRiskDepts.length > 0
    });
    
    // Ward occupancy > 85% alert
    const overOccupiedWards: string[] = [];
    (Object.keys(departments) as Department[]).forEach(dept => {
      departments[dept].forEach(ward => {
        const occupancy = (ward.occupied / ward.totalBeds) * 100;
        if (occupancy > 85) {
          overOccupiedWards.push(ward.name);
        }
      });
    });
    alertList.push({
      condition: "Ward Occupancy > 85%",
      departments: overOccupiedWards.length > 0 ? overOccupiedWards.join(", ") : "None",
      triggered: overOccupiedWards.length > 0
    });
    
    // ICU/Critical care > 90% alert
    const criticalWards: string[] = [];
    (Object.keys(departments) as Department[]).forEach(dept => {
      departments[dept].forEach(ward => {
        if (ward.name.toLowerCase().includes("icu") || ward.name.toLowerCase().includes("ccu")) {
          const occupancy = (ward.occupied / ward.totalBeds) * 100;
          if (occupancy > 90) {
            criticalWards.push(ward.name);
          }
        }
      });
    });
    alertList.push({
      condition: "ICU Occupancy > 90%",
      departments: criticalWards.length > 0 ? criticalWards.join(", ") : "None",
      triggered: criticalWards.length > 0
    });
    
    // Patient surge alert (more than 10 patients in last hour equivalent)
    const recentHighRisk = patients.filter(p => p.riskLevel === "High").length;
    alertList.push({
      condition: "High Risk Patient Count > 5",
      departments: recentHighRisk > 5 ? `${recentHighRisk} patients` : "Normal",
      triggered: recentHighRisk > 5
    });
    
    return alertList;
  }, [deptRisk, departments, patients]);

  // ── State Admin Notices (live from backend) ──────────────────────────────
  // Read the district that was chosen at login so we get the right scoped notices.
  const hospitalDistrict = localStorage.getItem("selectedDistrict") ?? undefined;
  const { notices, unread, loading: noticesLoading, markRead } = useStateAdminNotices(hospitalDistrict);

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-3">
        <div>
          <h2 className="text-2xl font-bold">Risk & Alerts</h2>
          <p className="text-muted-foreground">Real-time monitoring from {patients.length} patients</p>
        </div>
        {unread > 0 && (
          <span className="ml-auto flex items-center gap-1.5 rounded-full bg-destructive/10 border border-destructive/30 px-3 py-1 text-sm font-semibold text-destructive">
            <Bell className="h-4 w-4" />
            {unread} unread {unread === 1 ? "notice" : "notices"} from State Admin
          </span>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Department High Risk %</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Department</TableHead>
                  <TableHead>High Risk %</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {deptRisk.map(d => (
                  <TableRow key={d.dept}>
                    <TableCell className="font-medium">{d.dept}</TableCell>
                    <TableCell>{d.highRiskPct}%</TableCell>
                    <TableCell>
                      <div className={cn(
                        "inline-block h-3 w-3 rounded-full",
                        d.highRiskPct > 30 ? "bg-destructive" : d.highRiskPct > 20 ? "bg-warning" : "bg-success"
                      )} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Hospital Risk Distribution</CardTitle></CardHeader>
          <CardContent className="flex justify-center">
            <ResponsiveContainer width={250} height={250}>
              <PieChart>
                <Pie data={riskDistribution} dataKey="value" cx="50%" cy="50%" outerRadius={90} label>
                  {riskDistribution.map((_, i) => <Cell key={i} fill={riskColors[i]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        {/* ── State Admin Notices ──────────────────────────────────────── */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="flex items-center gap-2">
              <Bell className="h-5 w-5 text-primary" />
              State Admin Notices
              {unread > 0 && (
                <span className="rounded-full bg-destructive text-destructive-foreground text-xs font-bold px-2 py-0.5">
                  {unread}
                </span>
              )}
              {/* Live SSE indicator */}
              {hospitalDistrict && (
                <span className="ml-1 flex items-center gap-1 text-[10px] text-emerald-500 font-medium">
                  <Radio className="h-3 w-3 animate-pulse" /> Live
                </span>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {noticesLoading && <p className="text-sm text-muted-foreground">Loading notices…</p>}
            {!noticesLoading && notices.length === 0 && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground py-4">
                <BellOff className="h-4 w-4" />
                No notices from State Admin at this time.
              </div>
            )}
            <div className="space-y-3">
              {notices.map(n => {
                const sev = n.severity.toUpperCase();
                const isHigh = sev === "HIGH" || sev === "CRITICAL";
                return (
                  <div
                    key={n.id}
                    className={cn(
                      "flex items-start gap-3 rounded-lg border p-4 transition-opacity",
                      n.read ? "opacity-50" : "",
                      isHigh
                        ? "border-destructive/30 bg-destructive/5"
                        : "border-yellow-500/30 bg-yellow-500/5"
                    )}
                  >
                    <AlertTriangle className={cn(
                      "h-5 w-5 mt-0.5 shrink-0",
                      isHigh ? "text-destructive" : "text-yellow-500"
                    )} />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className={cn(
                          "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold",
                          isHigh
                            ? "bg-destructive/20 text-destructive"
                            : "bg-yellow-500/20 text-yellow-700 dark:text-yellow-300"
                        )}>
                          {n.severity}
                        </span>
                        <span className="text-sm font-semibold">{n.title}</span>
                        {n.scope_type === "DISTRICT" && n.scope_id && (
                          <span className="text-xs text-muted-foreground">• {n.scope_id} District</span>
                        )}
                        {n.scope_type === "STATE" && (
                          <span className="text-xs text-muted-foreground">• All Districts</span>
                        )}
                        <span className="ml-auto text-xs text-muted-foreground">
                          {new Date(n.createdAt).toLocaleTimeString()}
                        </span>
                      </div>
                      <p className="mt-1 text-sm text-muted-foreground leading-relaxed">{n.message}</p>
                    </div>
                    {!n.read && (
                      <button
                        onClick={() => markRead(n.id)}
                        className="shrink-0 text-xs text-primary hover:underline whitespace-nowrap"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Alert Triggers</CardTitle></CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2">
              {alerts.map((a, i) => (
                <div key={i} className={cn(
                  "flex items-start gap-3 rounded-lg border p-4",
                  a.triggered ? "border-destructive/30 bg-destructive/5" : "border-success/30 bg-success/5"
                )}>
                  {a.triggered
                    ? <AlertTriangle className="h-5 w-5 text-destructive mt-0.5" />
                    : <CheckCircle className="h-5 w-5 text-success mt-0.5" />}
                  <div>
                    <p className="text-sm font-semibold">{a.condition}</p>
                    <p className="text-xs text-muted-foreground">{a.departments}</p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default AdminAlerts;
