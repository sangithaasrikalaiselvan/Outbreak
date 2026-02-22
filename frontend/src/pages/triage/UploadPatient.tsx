import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { usePatients, type Department } from "@/contexts/PatientContext";
import { Upload, Mic } from "lucide-react";
import { API_BASE_URL } from "@/config/api";

const DEPARTMENTS: Department[] = ["Cardiology", "Neurology", "General Medicine", "Emergency", "Gynecology"];

const UploadPatient = () => {
  const navigate = useNavigate();
  const { addPatient, selectPatient, autoAssignPatientToBed } = usePatients();
  const [form, setForm] = useState({
    patientId: "",
    age: "",
    gender: "Male",
    symptoms: "",
    bloodPressure: "",
    heartRate: "",
    temperature: "",
    preExistingConditions: "",
  });
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const handleChange = (field: string, value: string) => setForm(prev => ({ ...prev, [field]: value }));

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE_URL}/api/upload/`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        throw new Error(`Upload failed: ${res.statusText}`);
      }

      const data = await res.json();
      const p = data.patient;
      const patient = {
        id: p.patientId,
        age: p.age,
        gender: p.gender,
        symptoms: Array.isArray(p.symptoms) ? p.symptoms.join(", ") : p.symptoms || "",
        bloodPressure: p.bloodPressure,
        heartRate: p.heartRate,
        temperature: p.temperature,
        preExistingConditions: Array.isArray(p.preExistingConditions) ? p.preExistingConditions.join(", ") : p.preExistingConditions || "None",
        arrivalTime: new Date().toLocaleTimeString(),
        riskScore: Math.round((p.riskScore || 0) * 100),
        riskLevel: p.riskLevel as any,
        department: p.department,
        contributingFactors: p.contributingFactors || [],
        reasonSummary: p.reasonSummary || "",
        confidenceScore: Math.round((p.confidenceScore || 0) * 100),
        synthetic: false,
      };
      addPatient(patient);
      selectPatient(patient);
      autoAssignPatientToBed(patient);
      navigate("/triage/analysis");
    } catch (err) {
      console.error("File upload failed:", err);
      setUploadError(err instanceof Error ? err.message : "Upload failed. Please try again.");
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      name: form.patientId || "Unknown",
      age: parseInt(form.age) || 30,
      gender: form.gender,
      chiefComplaint: form.symptoms,
      heartRate: parseInt(form.heartRate) || 75,
      bloodPressure: form.bloodPressure || "120/80",
      temperature: parseFloat(form.temperature) || 37.0,
      respiratoryRate: 16,
      oxygenSaturation: 98,
      medicalHistory: form.preExistingConditions ? form.preExistingConditions.split(",").map(s => s.trim()) : [],
      currentMedications: [],
    };
    try {
      const res = await fetch(`${API_BASE_URL}/api/patients`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      const p = data.patient || data;
      const patient = {
        id: p.patientId,
        age: p.age,
        gender: p.gender,
        symptoms: Array.isArray(p.symptoms) ? p.symptoms.join(", ") : p.symptoms || form.symptoms,
        bloodPressure: p.bloodPressure,
        heartRate: p.heartRate,
        temperature: p.temperature,
        preExistingConditions: Array.isArray(p.preExistingConditions) ? p.preExistingConditions.join(", ") : p.preExistingConditions || form.preExistingConditions || "None",
        arrivalTime: new Date().toLocaleTimeString(),
        riskScore: Math.round((data.riskScore || 0) * 100),
        riskLevel: data.riskLevel as any,
        department: data.department,
        contributingFactors: data.contributingFactors || [],
        reasonSummary: data.reasonSummary || "",
        confidenceScore: Math.round((data.confidenceScore || 0) * 100),
        synthetic: false,
      };
      addPatient(patient);
      selectPatient(patient);
      autoAssignPatientToBed(patient);
      navigate("/triage/analysis");
    } catch (err) {
      console.error("Failed to create patient:", err);
      alert("Failed to create patient. Please try again.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Upload Patient Data</h2>
        <p className="text-muted-foreground">Enter patient information or upload a file</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Patient Information</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="patientId">Patient ID</Label>
                <Input id="patientId" placeholder="e.g. PAT-001" value={form.patientId} onChange={e => handleChange("patientId", e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="age">Age</Label>
                <Input id="age" type="number" placeholder="Age" value={form.age} onChange={e => handleChange("age", e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label>Gender</Label>
                <Select value={form.gender} onValueChange={v => handleChange("gender", v)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Male">Male</SelectItem>
                    <SelectItem value="Female">Female</SelectItem>
                    <SelectItem value="Other">Other</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="bp">Blood Pressure</Label>
                <Input id="bp" placeholder="120/80" value={form.bloodPressure} onChange={e => handleChange("bloodPressure", e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="hr">Heart Rate</Label>
                <Input id="hr" type="number" placeholder="bpm" value={form.heartRate} onChange={e => handleChange("heartRate", e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="temp">Temperature (°C)</Label>
                <Input id="temp" type="number" step="0.1" placeholder="37.0" value={form.temperature} onChange={e => handleChange("temperature", e.target.value)} />
              </div>
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="symptoms">Symptoms</Label>
                <Textarea id="symptoms" placeholder="Describe symptoms..." value={form.symptoms} onChange={e => handleChange("symptoms", e.target.value)} />
              </div>
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="conditions">Pre-Existing Conditions</Label>
                <Input id="conditions" placeholder="e.g. Diabetes, Hypertension" value={form.preExistingConditions} onChange={e => handleChange("preExistingConditions", e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <Button type="submit" className="w-full">Upload and Analyze</Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>File Upload</CardTitle>
          </CardHeader>
          <CardContent>
            <label className="flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed border-border p-8 cursor-pointer hover:border-primary/50 transition-colors">
              <div className="flex gap-2">
                <Upload className="h-8 w-8 text-muted-foreground" />
                <Mic className="h-8 w-8 text-muted-foreground" />
              </div>
              <span className="text-sm text-muted-foreground text-center">
                {uploading ? "Processing..." : "Documents: PDF, TXT, JSON"}
              </span>
              <span className="text-xs text-muted-foreground text-center">
                {!uploading && "Audio: MP3, WAV, M4A, OGG, FLAC"}
              </span>
              <input
                type="file"
                className="hidden"
                accept=".pdf,.txt,.json,.mp3,.wav,.m4a,.ogg,.flac,.webm,.mp4"
                onChange={handleFileUpload}
                disabled={uploading}
              />
            </label>
            {uploadError && (
              <p className="mt-2 text-sm text-red-500">{uploadError}</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default UploadPatient;
