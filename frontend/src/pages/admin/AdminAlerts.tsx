import { useMemo } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { AlertTriangle, CheckCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { usePatients, Department } from "@/contexts/PatientContext";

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

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Risk & Alerts</h2>
        <p className="text-muted-foreground">Real-time monitoring from {patients.length} patients</p>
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
