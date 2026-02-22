import { useMemo } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { usePatients, Department } from "@/contexts/PatientContext";

const COLORS = ["hsl(199,89%,48%)", "hsl(168,60%,42%)", "hsl(38,92%,50%)", "hsl(0,72%,51%)", "hsl(270,60%,50%)"];
const LINE_COLORS = ["hsl(0,72%,51%)", "hsl(38,92%,50%)", "hsl(199,89%,48%)", "hsl(168,60%,42%)"];

const SYMPTOM_KEYWORDS = ["chest pain", "fever", "headache", "cough", "shortness of breath", "dizziness", "nausea"];
const DEPARTMENTS: Department[] = ["Cardiology", "Neurology", "General Medicine", "Emergency", "Gynecology"];

const AdminTrends = () => {
  const { patients } = usePatients();

  // Aggregate symptom counts from real patient data
  const symptomCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    SYMPTOM_KEYWORDS.forEach(s => counts[s] = 0);
    
    patients.forEach(p => {
      const symptomsLower = p.symptoms.toLowerCase();
      SYMPTOM_KEYWORDS.forEach(keyword => {
        if (symptomsLower.includes(keyword)) {
          counts[keyword]++;
        }
      });
    });
    
    return counts;
  }, [patients]);

  // Weekly symptom data (simulated weeks based on patient count)
  const weeklySymptoms = useMemo(() => {
    const total = patients.length || 1;
    return [
      { week: "W1", "Chest pain": Math.round(symptomCounts["chest pain"] * 0.2), Fever: Math.round(symptomCounts["fever"] * 0.25), Headache: Math.round(symptomCounts["headache"] * 0.2), Cough: Math.round(symptomCounts["cough"] * 0.15) },
      { week: "W2", "Chest pain": Math.round(symptomCounts["chest pain"] * 0.25), Fever: Math.round(symptomCounts["fever"] * 0.2), Headache: Math.round(symptomCounts["headache"] * 0.3), Cough: Math.round(symptomCounts["cough"] * 0.2) },
      { week: "W3", "Chest pain": Math.round(symptomCounts["chest pain"] * 0.2), Fever: Math.round(symptomCounts["fever"] * 0.3), Headache: Math.round(symptomCounts["headache"] * 0.25), Cough: Math.round(symptomCounts["cough"] * 0.35) },
      { week: "W4", "Chest pain": Math.round(symptomCounts["chest pain"] * 0.35), Fever: Math.round(symptomCounts["fever"] * 0.25), Headache: Math.round(symptomCounts["headache"] * 0.25), Cough: Math.round(symptomCounts["cough"] * 0.3) },
    ];
  }, [symptomCounts]);

  // Department case counts from real patient data
  const deptComparison = useMemo(() => {
    const counts: Record<string, number> = {};
    DEPARTMENTS.forEach(d => counts[d] = 0);
    
    patients.forEach(p => {
      if (counts[p.department] !== undefined) {
        counts[p.department]++;
      }
    });
    
    return [
      { dept: "Cardiology", cases: counts["Cardiology"] },
      { dept: "Neurology", cases: counts["Neurology"] },
      { dept: "General Med", cases: counts["General Medicine"] },
      { dept: "Emergency", cases: counts["Emergency"] },
      { dept: "Gynecology", cases: counts["Gynecology"] },
    ];
  }, [patients]);

  // Time of day arrivals (based on arrivalTime if available)
  const timeOfDay = useMemo(() => {
    const hourBuckets: Record<string, number> = {
      "6AM": 0, "9AM": 0, "12PM": 0, "3PM": 0, "6PM": 0, "9PM": 0, "12AM": 0
    };
    
    patients.forEach(p => {
      try {
        const time = new Date(p.arrivalTime);
        const hour = time.getHours();
        if (hour >= 6 && hour < 9) hourBuckets["6AM"]++;
        else if (hour >= 9 && hour < 12) hourBuckets["9AM"]++;
        else if (hour >= 12 && hour < 15) hourBuckets["12PM"]++;
        else if (hour >= 15 && hour < 18) hourBuckets["3PM"]++;
        else if (hour >= 18 && hour < 21) hourBuckets["6PM"]++;
        else if (hour >= 21 || hour < 0) hourBuckets["9PM"]++;
        else hourBuckets["12AM"]++;
      } catch {
        // If arrivalTime isn't parseable, skip
      }
    });
    
    return Object.entries(hourBuckets).map(([hour, arrivals]) => ({ hour, arrivals }));
  }, [patients]);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Disease & Symptom Trends</h2>
        <p className="text-muted-foreground">Symptom pattern aggregation from {patients.length} patients</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Weekly Symptom Trends</CardTitle></CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={weeklySymptoms}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(214,20%,88%)" />
                <XAxis dataKey="week" />
                <YAxis />
                <Tooltip />
                {["Chest pain", "Fever", "Headache", "Cough"].map((s, i) => (
                  <Line key={s} type="monotone" dataKey={s} stroke={LINE_COLORS[i]} strokeWidth={2} dot={{ r: 3 }} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Department Comparison</CardTitle></CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={deptComparison}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(214,20%,88%)" />
                <XAxis dataKey="dept" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="cases" radius={[4, 4, 0, 0]}>
                  {deptComparison.map((_, i) => <Cell key={i} fill={COLORS[i]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Time-of-Day Arrivals</CardTitle></CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={timeOfDay}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(214,20%,88%)" />
                <XAxis dataKey="hour" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="arrivals" fill="hsl(199,89%,48%)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default AdminTrends;
