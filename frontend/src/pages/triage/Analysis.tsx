import { useNavigate, useSearchParams } from "react-router-dom";
import { useEffect } from "react";
import { usePatients } from "@/contexts/PatientContext";
import { RiskBadge } from "@/components/RiskBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Brain, Shield, Stethoscope, Bed, LogOut } from "lucide-react";

/**
 * Analysis - Patient Risk & Admission Details Page
 * 
 * REVIEWER NOTES:
 * - Shows ML-derived risk assessment with explainable AI factors
 * - Displays real-time admission status (Active → Discharging → Discharged)
 * - Priority admission explanation shows why patient was prioritized
 * - Status updates in real-time as patient lifecycle progresses
 * - Manual discharge button allows staff to discharge a patient
 */
const Analysis = () => {
  const { selectedPatient, getPatientAdmission, getPatientStatus, patients, selectPatient, unassignPatientFromBed } = usePatients();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const patientIdFromUrl = searchParams.get("patientId");

  // SYNC FIX: If navigated via URL with patientId (e.g., from bed click), select that patient
  useEffect(() => {
    if (patientIdFromUrl && (!selectedPatient || selectedPatient.id !== patientIdFromUrl)) {
      const patient = patients.find(p => p.id === patientIdFromUrl);
      if (patient) {
        selectPatient(patient);
      }
    }
  }, [patientIdFromUrl, patients, selectedPatient, selectPatient]);

  if (!selectedPatient) {
    return (
      <div className="flex flex-col items-center justify-center gap-4 py-20">
        <p className="text-muted-foreground">No patient selected.</p>
        <Button variant="outline" onClick={() => navigate("/triage/realtime")}>Go to Real-Time Data</Button>
      </div>
    );
  }

  const p = selectedPatient;
  const admission = getPatientAdmission(p.id);
  const status = getPatientStatus(p.id);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Patient Analysis — {p.id}</h2>
        <p className="text-muted-foreground">{p.gender}, Age {p.age}</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center gap-3 space-y-0">
            <Shield className="h-5 w-5 text-primary" />
            <CardTitle>Risk Assessment</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Risk Score</span>
              <span className="text-3xl font-bold">{p.riskScore}</span>
            </div>
            <Progress value={p.riskScore} className="h-3" />
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Risk Level</span>
              <RiskBadge level={p.riskLevel} />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center gap-3 space-y-0">
            <Brain className="h-5 w-5 text-primary" />
            <CardTitle>Explainable AI</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-sm font-medium text-muted-foreground mb-1">Contributing Factors</p>
              <div className="flex flex-wrap gap-2">
                {p.contributingFactors.map((f, i) => (
                  <span key={i} className="rounded-full bg-accent px-3 py-1 text-xs font-medium text-accent-foreground">{f}</span>
                ))}
              </div>
            </div>
            <div>
              <p className="text-sm font-medium text-muted-foreground mb-1">Reason Summary</p>
              <p className="text-sm">{p.reasonSummary}</p>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Confidence</span>
              <span className="font-bold text-primary">{p.confidenceScore}%</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center gap-3 space-y-0">
            <Stethoscope className="h-5 w-5 text-primary" />
            <CardTitle>Department Classification</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-xl font-semibold">{p.department}</p>
            <p className="text-sm text-muted-foreground">Symptoms: {p.symptoms}</p>
            <Button onClick={() => navigate("/triage/department")} className="w-full">View Department</Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center gap-3 space-y-0">
            <Bed className="h-5 w-5 text-primary" />
            <CardTitle>Admission Details</CardTitle>
          </CardHeader>
          <CardContent>
            {admission ? (
              <div className="space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-md bg-muted p-3">
                    <p className="text-xs text-muted-foreground">Department</p>
                    <p className="text-sm font-semibold">{admission.department}</p>
                  </div>
                  <div className="rounded-md bg-muted p-3">
                    <p className="text-xs text-muted-foreground">Ward</p>
                    <p className="text-sm font-semibold">{admission.wardName}</p>
                  </div>
                  <div className="rounded-md bg-muted p-3">
                    <p className="text-xs text-muted-foreground">Bed ID</p>
                    <p className="text-sm font-semibold font-mono">{admission.bedId}</p>
                  </div>
                  <div className="rounded-md bg-muted p-3">
                    <p className="text-xs text-muted-foreground">Status</p>
                    {/* VISUAL STABILITY: min-w prevents layout jump when text changes */}
                    <p className={`text-sm font-semibold min-w-[80px] ${
                      status === "processing" ? "text-blue-600" :
                      status === "active" ? "text-green-600" :
                      status === "discharging" ? "text-amber-600" :
                      "text-gray-600"
                    }`}>
                      {status === "processing" ? "Processing LLM..." :
                       status === "active" ? "Active" :
                       status === "discharging" ? "Discharging..." :
                       "Admitted"}
                    </p>
                  </div>
                  <div className="rounded-md bg-muted p-3">
                    <p className="text-xs text-muted-foreground">Priority Status</p>
                    <p className={`text-sm font-semibold ${admission.isPriority ? "text-red-600" : "text-gray-600"}`}>
                      {admission.isPriority ? "Yes" : "No"}
                    </p>
                  </div>
                </div>
                <div className="rounded-md bg-muted p-3">
                  <p className="text-xs text-muted-foreground">Assignment Reason</p>
                  <p className="text-sm">{admission.assignmentReason}</p>
                </div>
              </div>
            ) : status === "discharged" ? (
              <div className="rounded-md bg-gray-50 border border-gray-200 p-4 text-center">
                <p className="text-sm font-medium text-gray-700">Discharged</p>
                <p className="text-xs text-gray-600 mt-1">Patient has been discharged from the hospital</p>
              </div>
            ) : (
              <div className="rounded-md bg-amber-50 border border-amber-200 p-4 text-center">
                <p className="text-sm font-medium text-amber-700">Pending Admission</p>
                <p className="text-xs text-amber-600 mt-1">Patient has not been assigned to a bed yet</p>
              </div>
            )}
            {/* Manual Discharge Button */}
            {admission && status !== "discharged" && (
              <Button
                variant="destructive"
                className="w-full mt-3"
                onClick={() => unassignPatientFromBed(p.id)}
              >
                <LogOut className="h-4 w-4 mr-2" />
                Discharge Patient
              </Button>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Vitals Summary</CardTitle></CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-3">
              {[
                ["Blood Pressure", p.bloodPressure],
                ["Heart Rate", `${p.heartRate} bpm`],
                ["Temperature", `${p.temperature} °C`],
                ["Conditions", p.preExistingConditions],
              ].map(([label, val]) => (
                <div key={label as string} className="rounded-md bg-muted p-3">
                  <p className="text-xs text-muted-foreground">{label}</p>
                  <p className="text-sm font-semibold">{val}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Analysis;
