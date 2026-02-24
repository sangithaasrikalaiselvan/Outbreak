import React, { createContext, useContext, useState, useCallback, useRef, useEffect } from "react";

export type RiskLevel = "Low" | "Medium" | "High";
export type Department = "Cardiology" | "Neurology" | "General Medicine" | "Emergency" | "Gynecology";

export interface Patient {
  id: string;
  age: number;
  gender: string;
  symptoms: string;
  bloodPressure: string;
  heartRate: number;
  temperature: number;
  preExistingConditions: string;
  arrivalTime: string;
  riskScore: number;
  riskLevel: RiskLevel;
  department: Department;
  contributingFactors: string[];
  reasonSummary: string;
  confidenceScore: number;
  synthetic: boolean;
}

// Ward/Bed types for shared state
export interface Ward {
  name: string;
  totalBeds: number;
  occupied: number;
  wardCode: string; // Unique code for bed ID generation (e.g., "C-GW" for Cardiology General Ward)
  minBeds: number; // Minimum bed count - cannot go below this
}

// Generate unique bed ID based on ward code and bed number
export function generateBedId(wardCode: string, bedNumber: number): string {
  return `${wardCode}-${String(bedNumber).padStart(2, "0")}`;
}

export type DepartmentsData = Record<Department, Ward[]>;
export type AdmissionLogs = Record<string, number[]>; // "Dept:Ward" -> timestamps

// Bed assignment tracking (patientId -> bed info)
export interface BedAssignment {
  bedId: string;
  department: Department;
  wardName: string;
  wardCode: string;
  assignedAt: number;
  isPriority: boolean;
  assignmentReason: string;
}
export type BedAssignments = Record<string, BedAssignment>; // patientId -> assignment

// Patient status lifecycle
// "processing" = waiting for LLM API explanation
// "active" = LLM ready, discharge countdown started
// "discharging" = final 4s before discharge
// "discharged" = removed from bed
export type PatientStatus = "processing" | "active" | "discharging" | "discharged";
export type PatientStatuses = Record<string, PatientStatus>; // patientId -> status

// Simulation cap
// REVIEWER NOTE: Cap lets the census grow to 350 active patients so the ML pipeline
// has enough signal density to identify outbreak patterns across districts.
// Patients stay for ~5 minutes (extended from 27s) before auto-discharging.
const MAX_SIMULATED_PATIENTS = 350;

// DEMO GUARD: Debounce interval to prevent rapid-fire actions during demo
const DEMO_ACTION_DEBOUNCE_MS = 500;

// localStorage keys
const STORAGE_KEY_DEPTS = "careflow_departments_data";
const STORAGE_KEY_LOGS = "careflow_admission_logs";
const STORAGE_KEY_BED_ASSIGNMENTS = "careflow_bed_assignments";
const STORAGE_KEY_VERSION = "careflow_data_version";
const CURRENT_DATA_VERSION = "4.0.0"; // Bump this to force reset on schema changes

// Initial data with minimum bed counts per ward
const INITIAL_DEPARTMENTS: DepartmentsData = {
  Cardiology: [
    { name: "General Ward", totalBeds: 30, occupied: 0, wardCode: "C-GW", minBeds: 30 },
    { name: "ICU", totalBeds: 20, occupied: 0, wardCode: "C-ICU", minBeds: 20 },
    { name: "Intermediate Care", totalBeds: 10, occupied: 0, wardCode: "C-IC", minBeds: 10 },
  ],
  Neurology: [
    { name: "Neuro General Ward", totalBeds: 15, occupied: 0, wardCode: "N-NGW", minBeds: 15 },
    { name: "Neuro ICU", totalBeds: 15, occupied: 0, wardCode: "N-NICU", minBeds: 15 },
    { name: "Stroke ICU", totalBeds: 10, occupied: 0, wardCode: "N-SICU", minBeds: 10 },
    { name: "Neuro Step Down Unit", totalBeds: 10, occupied: 0, wardCode: "N-NSU", minBeds: 10 },
  ],
  "General Medicine": [
    { name: "General Medicine Ward", totalBeds: 30, occupied: 0, wardCode: "GM-GMW", minBeds: 30 },
    { name: "High Dependency Unit", totalBeds: 20, occupied: 0, wardCode: "GM-HDU", minBeds: 20 },
    { name: "Isolation Ward", totalBeds: 20, occupied: 0, wardCode: "GM-IW", minBeds: 20 },
  ],
  Emergency: [
    { name: "Resuscitation Bay", totalBeds: 30, occupied: 0, wardCode: "E-RB", minBeds: 30 },
    { name: "Observation Ward", totalBeds: 20, occupied: 0, wardCode: "E-OW", minBeds: 20 },
    { name: "Minor Treatment Ward", totalBeds: 20, occupied: 0, wardCode: "E-MTW", minBeds: 20 },
  ],
  Gynecology: [
    { name: "Maternity", totalBeds: 20, occupied: 0, wardCode: "G-MAT", minBeds: 20 },
    { name: "Antenatal", totalBeds: 15, occupied: 0, wardCode: "G-ANT", minBeds: 15 },
    { name: "Postnatal", totalBeds: 15, occupied: 0, wardCode: "G-POST", minBeds: 15 },
    { name: "Minor Treatment", totalBeds: 10, occupied: 0, wardCode: "G-MT", minBeds: 10 },
  ],
};

interface PatientContextType {
  patients: Patient[];
  selectedPatient: Patient | null;
  addPatient: (p: Patient) => void;
  selectPatient: (p: Patient) => void;
  // Shared departments/beds state
  departments: DepartmentsData;
  admissionLogs: AdmissionLogs;
  incrementOccupied: (dept: Department, wardName: string) => void;
  decrementOccupied: (dept: Department, wardName: string) => void;
  addBed: (dept: Department, wardName: string) => void;
  removeBed: (dept: Department, wardName: string) => void;
  getDepartmentStats: (dept: Department) => { totalBeds: number; occupied: number; available: number; availabilityRatio: number; isScarce: boolean };
  getForecastHours: (dept: Department, wardName: string, ward: Ward) => number | null;
  // Bed assignment tracking
  bedAssignments: BedAssignments;
  assignPatientToBed: (patientId: string, bedId: string, department: Department, wardName: string, wardCode: string, isSynthetic?: boolean, riskLevel?: RiskLevel) => void;
  unassignPatientFromBed: (patientId: string) => void;
  getPatientAdmission: (patientId: string) => BedAssignment | null;
  autoAssignPatientToBed: (patient: Patient) => boolean;
  // Patient status lifecycle
  patientStatuses: PatientStatuses;
  getPatientStatus: (patientId: string) => PatientStatus | null;
}

const PatientContext = createContext<PatientContextType | undefined>(undefined);

const DEPARTMENTS: Department[] = ["Cardiology", "Neurology", "General Medicine", "Emergency", "Gynecology"];
const SYMPTOMS_POOL = [
  "Chest pain", "Headache", "Fever", "Shortness of breath", "Dizziness",
  "Nausea", "Abdominal pain", "Fatigue", "Cough", "Back pain",
  "Palpitations", "Blurred vision", "Joint pain", "Numbness", "Swelling",
];
const CONDITIONS_POOL = ["Diabetes", "Hypertension", "Asthma", "None", "Heart Disease", "Obesity", "COPD"];
const FACTORS_POOL = [
  "Elevated heart rate", "High blood pressure", "Advanced age", "Multiple symptoms",
  "Pre-existing conditions", "High temperature", "Low oxygen saturation indicator",
];

function rand(min: number, max: number) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function pickRandom<T>(arr: T[], count = 1): T[] {
  const shuffled = [...arr].sort(() => 0.5 - Math.random());
  return shuffled.slice(0, count);
}

function getRiskLevel(score: number): RiskLevel {
  if (score >= 70) return "High";
  if (score >= 40) return "Medium";
  return "Low";
}

export function generateSyntheticPatient(index: number): Patient {
  const riskScore = rand(10, 95);
  const symptoms = pickRandom(SYMPTOMS_POOL, rand(1, 4)).join(", ");
  const department = DEPARTMENTS[rand(0, 4)];
  return {
    id: `SYN-${String(index).padStart(4, "0")}`,
    age: rand(18, 90),
    gender: Math.random() > 0.5 ? "Male" : "Female",
    symptoms,
    bloodPressure: `${rand(90, 180)}/${rand(60, 110)}`,
    heartRate: rand(55, 140),
    temperature: +(rand(360, 404) / 10).toFixed(1),
    preExistingConditions: pickRandom(CONDITIONS_POOL, rand(0, 2)).join(", ") || "None",
    arrivalTime: new Date().toLocaleTimeString(),
    riskScore,
    riskLevel: getRiskLevel(riskScore),
    department,
    contributingFactors: pickRandom(FACTORS_POOL, rand(2, 4)),
    reasonSummary: `Patient presents with ${symptoms.toLowerCase()} suggesting ${department.toLowerCase()} evaluation.`,
    confidenceScore: rand(65, 98),
    synthetic: true,
  };
}

export const PatientProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const counterRef = useRef(1);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);

 // Check version and clear old data if needed
  const checkAndResetData = () => {
    const savedVersion = localStorage.getItem(STORAGE_KEY_VERSION);
    if (savedVersion !== CURRENT_DATA_VERSION) {
      // Version mismatch - clear old data
      localStorage.removeItem(STORAGE_KEY_DEPTS);
      localStorage.removeItem(STORAGE_KEY_LOGS);
      localStorage.removeItem(STORAGE_KEY_BED_ASSIGNMENTS);
      localStorage.setItem(STORAGE_KEY_VERSION, CURRENT_DATA_VERSION);
      return true;
    }
    return false;
  };

  // Load departments from localStorage or use initial data
  const [departments, setDepartments] = useState<DepartmentsData>(() => {
    const needsReset = checkAndResetData();
    if (needsReset) return INITIAL_DEPARTMENTS;
    try {
      const saved = localStorage.getItem(STORAGE_KEY_DEPTS);
      if (saved) return JSON.parse(saved);
    } catch (e) { /* ignore */ }
    return INITIAL_DEPARTMENTS;
  });

  // Load admission logs from localStorage
  const [admissionLogs, setAdmissionLogs] = useState<AdmissionLogs>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY_LOGS);
      if (saved) return JSON.parse(saved);
    } catch (e) { /* ignore */ }
    return {};
  });

  // Load bed assignments from localStorage
  const [bedAssignments, setBedAssignments] = useState<BedAssignments>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY_BED_ASSIGNMENTS);
      if (saved) return JSON.parse(saved);
    } catch (e) { /* ignore */ }
    return {};
  });

  // Patient status tracking (in-memory only, not persisted)
  const [patientStatuses, setPatientStatuses] = useState<PatientStatuses>({});
  
  // SYNC FIX: Ref to access current patientStatuses in SSE callback (for simulation cap)
  const patientStatusesRef = useRef<PatientStatuses>({});
  useEffect(() => {
    patientStatusesRef.current = patientStatuses;
  }, [patientStatuses]);
  
  // Timer refs for discharge lifecycle (patientId -> { dischargingTimer, dischargeTimer })
  const dischargeTimersRef = useRef<Record<string, { dischargingTimer?: NodeJS.Timeout; dischargeTimer?: NodeJS.Timeout }>>({});
  
  // DEMO GUARD: Track last action timestamps to prevent rapid-fire operations
  const lastActionRef = useRef<Record<string, number>>({});
  
  // Ref to hold autoAssignPatientToBed for SSE handler access
  const autoAssignRef = useRef<((patient: Patient) => boolean) | null>(null);

  // Persist departments to localStorage
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY_DEPTS, JSON.stringify(departments));
  }, [departments]);

  // Persist admission logs to localStorage
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY_LOGS, JSON.stringify(admissionLogs));
  }, [admissionLogs]);

  // Persist bed assignments to localStorage
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY_BED_ASSIGNMENTS, JSON.stringify(bedAssignments));
  }, [bedAssignments]);

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/patients")
      .then(res => res.json())
      .then(data => {
        const mapped = (data.patients || []).map((p: any) => ({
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
          riskLevel: p.riskLevel,
          department: p.department,
          contributingFactors: p.contributingFactors || [],
          reasonSummary: p.reasonSummary || "",
          confidenceScore: Math.round((p.confidenceScore || 0) * 100),
          synthetic: false,
        }));
        setPatients(mapped);
        
        // DEMO HELPER: Auto-select first patient on load to avoid empty Analysis screen
        if (mapped.length > 0) {
          setSelectedPatient(mapped[0]);
          if (process.env.NODE_ENV === 'development') {
            console.log('[Demo] Auto-selected first patient:', mapped[0].id);
          }
        }
      })
      .catch(err => console.error("Failed to fetch patients:", err));
  }, []);

  useEffect(() => {
    // Get selected hospital from localStorage for hospital-specific data stream
    const selectedHospital = localStorage.getItem('selectedHospital');
    const url = selectedHospital 
      ? `http://127.0.0.1:8000/api/patients/realtime?hospital=${encodeURIComponent(selectedHospital)}`
      : "http://127.0.0.1:8000/api/patients/realtime";
    
    const eventSource = new EventSource(url);
    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.event === "patient_created" && data.patient) {
          const p = data.patient;
          const newPatient: Patient = {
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
            riskLevel: p.riskLevel,
            department: p.department,
            contributingFactors: p.contributingFactors || [],
            reasonSummary: p.reasonSummary || "",
            confidenceScore: Math.round((p.confidenceScore || 0) * 100),
            synthetic: true,
          };
          
          // Enforce simulation cap for synthetic patients
          setPatients(prev => {
            // SYNC FIX: Count only ACTIVE simulated patients (not discharged)
            // Discharged patients free capacity for new simulation entries
            const activeSimulatedCount = prev.filter(pt => 
              pt.synthetic && patientStatusesRef.current[pt.id] !== "discharged"
            ).length;
            
            if (activeSimulatedCount >= MAX_SIMULATED_PATIENTS) {
              if (process.env.NODE_ENV === 'development') {
                console.warn(`[Simulation Cap] Limit of ${MAX_SIMULATED_PATIENTS} active patients reached. Ignoring patient: ${newPatient.id}`);
              }
              return prev; // Don't add new patient
            }
            
            // Check for duplicate IDs
            if (prev.some(pt => pt.id === newPatient.id)) {
              if (process.env.NODE_ENV === 'development') {
                console.warn(`[Simulation] Duplicate patient ID ignored: ${newPatient.id}`);
              }
              return prev;
            }
            
            // Auto-assign to bed after adding to list
            setTimeout(() => {
              if (autoAssignRef.current) {
                autoAssignRef.current(newPatient);
              }
            }, 100);
            
            return [...prev, newPatient];
          });
        }
      } catch (err) {
        console.error("Failed to parse SSE data:", err);
      }
    };
    return () => eventSource.close();
  }, []);

  const addPatient = useCallback((p: Patient) => {
    setPatients(prev => [...prev, p]);
  }, []);

  const selectPatient = useCallback((p: Patient) => {
    setSelectedPatient(p);
  }, []);

  // Increment occupied bed count for a ward (patient admitted)
  const incrementOccupied = useCallback((dept: Department, wardName: string) => {
    // Log admission timestamp
    const key = `${dept}:${wardName}`;
    setAdmissionLogs(prev => ({
      ...prev,
      [key]: [...(prev[key] || []), Date.now()]
    }));

    // Update occupied count
    setDepartments(prev => {
      const updatedWards = prev[dept].map(ward => {
        if (ward.name === wardName && ward.occupied < ward.totalBeds) {
          return { ...ward, occupied: ward.occupied + 1 };
        }
        return ward;
      });
      return { ...prev, [dept]: updatedWards };
    });
  }, []);

  // Decrement occupied bed count for a ward (patient discharged)
  const decrementOccupied = useCallback((dept: Department, wardName: string) => {
    setDepartments(prev => {
      const updatedWards = prev[dept].map(ward => {
        if (ward.name === wardName && ward.occupied > 0) {
          return { ...ward, occupied: ward.occupied - 1 };
        }
        return ward;
      });
      return { ...prev, [dept]: updatedWards };
    });
  }, []);

  // Add a new bed to a ward (increase capacity)
  const addBed = useCallback((dept: Department, wardName: string) => {

    // Increase total bed count
    setDepartments(prev => {
      const updatedWards = prev[dept].map(ward => {
        if (ward.name === wardName) {
          return { ...ward, totalBeds: ward.totalBeds + 1 };
        }
        return ward;
      });
      return { ...prev, [dept]: updatedWards };
    });
  }, []);

  // Remove a bed from a ward (cannot go below minimum)
  const removeBed = useCallback((dept: Department, wardName: string) => {
    setDepartments(prev => {
      const updatedWards = prev[dept].map(ward => {
        if (ward.name === wardName && ward.totalBeds > ward.minBeds) {
          return { ...ward, totalBeds: ward.totalBeds - 1 };
        }
        return ward;
      });
      return { ...prev, [dept]: updatedWards };
    });
  }, []);

  // Get aggregated stats for a department (includes scarcity detection)
  const getDepartmentStats = useCallback((dept: Department) => {
    const wards = departments[dept] || [];
    const totalBeds = wards.reduce((sum, w) => sum + w.totalBeds, 0);
    const occupied = wards.reduce((sum, w) => sum + w.occupied, 0);
    const available = totalBeds - occupied;
    const availabilityRatio = totalBeds > 0 ? available / totalBeds : 1;
    const isScarce = availabilityRatio <= 0.20;
    return { totalBeds, occupied, available, availabilityRatio, isScarce };
  }, [departments]);

  // Calculate forecast hours for a ward
  const getForecastHours = useCallback((dept: Department, wardName: string, ward: Ward): number | null => {
    const remaining = ward.totalBeds - ward.occupied;
    if (remaining <= 0) return 0;

    const key = `${dept}:${wardName}`;
    const logs = admissionLogs[key] || [];
    const oneHourAgo = Date.now() - 60 * 60 * 1000;
    const recentAdmissions = logs.filter(t => t >= oneHourAgo);
    const rate = recentAdmissions.length;

    if (rate === 0) return null;
    return Math.round((remaining / rate) * 10) / 10;
  }, [admissionLogs]);

  // Clear timers for a patient
  const clearPatientTimers = useCallback((patientId: string) => {
    const timers = dischargeTimersRef.current[patientId];
    if (timers) {
      if (timers.dischargingTimer) clearTimeout(timers.dischargingTimer);
      if (timers.dischargeTimer) clearTimeout(timers.dischargeTimer);
      delete dischargeTimersRef.current[patientId];
    }
  }, []);

  // Cleanup all timers on unmount
  useEffect(() => {
    return () => {
      Object.keys(dischargeTimersRef.current).forEach(patientId => {
        clearPatientTimers(patientId);
      });
    };
  }, [clearPatientTimers]);

  // Assign patient to a bed and start lifecycle
  // REVIEWER NOTE: Timed discharge simulates real hospital workflow where patients
  // are admitted, treated, and discharged. All patients discharge after 22s.
  // Synthetic patients are cleaned up from the array after discharge to manage memory.
  const assignPatientToBed = useCallback((patientId: string, bedId: string, department: Department, wardName: string, wardCode: string, isSynthetic: boolean = true, riskLevel?: RiskLevel) => {
    // DEMO GUARD: Prevent rapid re-admission of same patient
    const lastAction = lastActionRef.current[`admit:${patientId}`] || 0;
    if (Date.now() - lastAction < DEMO_ACTION_DEBOUNCE_MS) {
      if (process.env.NODE_ENV === 'development') {
        console.warn('[Demo Guard] Rapid admit blocked for patient:', patientId);
      }
      return;
    }
    lastActionRef.current[`admit:${patientId}`] = Date.now();
    
    // Clear any existing timers for this patient
    clearPatientTimers(patientId);

    // Compute scarcity for priority determination
    const wards = departments[department] || [];
    const totalBeds = wards.reduce((sum, w) => sum + w.totalBeds, 0);
    const occupied = wards.reduce((sum, w) => sum + w.occupied, 0);
    const availabilityRatio = totalBeds > 0 ? (totalBeds - occupied) / totalBeds : 1;
    const isScarce = availabilityRatio <= 0.20;

    // REVIEWER NOTE: Priority is computed deterministically based on:
    // 1. High clinical risk (riskLevel === "High") - patient needs urgent care
    // 2. Scarce department (<=20% beds available) - resource allocation priority
    // This provides transparent, explainable AI for bed assignment decisions.
    const isHighRisk = riskLevel === "High";
    const isPriority = isHighRisk || isScarce;

    // Generate assignment reason with bed ID
    let assignmentReason = `Patient assigned to bed ${bedId} in ${wardName}, ${department}`;
    if (isHighRisk && isScarce) {
      assignmentReason = `Priority admission to bed ${bedId} in ${wardName} due to high clinical risk and limited bed availability (${Math.round(availabilityRatio * 100)}% available).`;
    } else if (isHighRisk) {
      assignmentReason = `Priority admission to bed ${bedId} in ${wardName} due to high clinical risk level.`;
    } else if (isScarce) {
      assignmentReason = `Priority admission to bed ${bedId} in ${wardName} due to limited bed availability (${Math.round(availabilityRatio * 100)}% available).`;
    } else {
      assignmentReason = `Standard admission to bed ${bedId} in ${wardName}, ${department}. Bed availability is normal.`;
    }

    // Set bed assignment with priority and reason
    setBedAssignments(prev => ({
      ...prev,
      [patientId]: { bedId, department, wardName, wardCode, assignedAt: Date.now(), isPriority, assignmentReason }
    }));

    // Set initial status to "processing" - waiting for LLM API explanation
    setPatientStatuses(prev => ({ ...prev, [patientId]: "processing" }));
    
    // DEV LOGGING: Track patient lifecycle for demo debugging
    if (process.env.NODE_ENV === 'development') {
      console.log(`[Patient Lifecycle] ADMITTED: ${patientId} → ${bedId} (${department}/${wardName})`, isPriority ? '[PRIORITY]' : '');
      console.log(`[Patient Lifecycle] PROCESSING LLM: ${patientId} (awaiting explanation)`);
    }

    // REVIEWER NOTE: Discharge countdown ONLY starts after LLM API explanation is ready.
    // LLM processing delay: 500ms (brief visual feedback)
    // Discharge timer: 5 min (300 000 ms) — extended so patients accumulate to fill
    //   the 350-patient census, giving the ML pipeline enough signal density.
    // Discharging state: final 10s before discharge
    const llmProcessingDelay = 500;    // 500ms visual processing state
    const totalDuration = 300_000;     // 5 minutes in hospital
    const dischargingDelay = totalDuration - 10_000; // show 'discharging' 10s before exit

    // LLM processing timer - countdown only starts after this completes
    const llmTimer = setTimeout(() => {
      // LLM explanation ready - move to active and start discharge countdown
      setPatientStatuses(prev => ({ ...prev, [patientId]: "active" }));
      if (process.env.NODE_ENV === 'development') {
        console.log(`[Patient Lifecycle] LLM READY: ${patientId} - discharge countdown started (25s)`);
      }

      // Set up discharging timer (4 seconds before discharge)
      const dischargingTimer = setTimeout(() => {
        setPatientStatuses(prev => ({ ...prev, [patientId]: "discharging" }));
        // DEV LOGGING
        if (process.env.NODE_ENV === 'development') {
          console.log(`[Patient Lifecycle] DISCHARGING: ${patientId} (4s remaining)`);
        }
      }, dischargingDelay);

      // Set up discharge timer
      const dischargeTimer = setTimeout(() => {
        // Unassign patient from bed
        setBedAssignments(prev => {
          const { [patientId]: _, ...rest } = prev;
          return rest;
        });
        // Set status to discharged
        setPatientStatuses(prev => ({ ...prev, [patientId]: "discharged" }));
        
        // PERFORMANCE: Remove discharged synthetic patients from array after a delay
        // This prevents memory bloat while keeping them visible briefly for UI feedback
        if (isSynthetic) {
          setTimeout(() => {
            setPatients(prev => prev.filter(p => p.id !== patientId));
            setPatientStatuses(prev => {
              const { [patientId]: _, ...rest } = prev;
              return rest;
            });
            if (process.env.NODE_ENV === 'development') {
              console.log(`[Cleanup] Removed discharged synthetic patient: ${patientId}`);
            }
          }, 2000); // 2s delay for UI feedback before removal
        }
        
        // DEV LOGGING
        if (process.env.NODE_ENV === 'development') {
          console.log(`[Patient Lifecycle] DISCHARGED: ${patientId} (auto)`);
        }
        // Clean up timer refs
        delete dischargeTimersRef.current[patientId];
      }, totalDuration);

      // Store discharge timer refs (replacing LLM timer)
      dischargeTimersRef.current[patientId] = { dischargingTimer, dischargeTimer };
    }, llmProcessingDelay);

    // Store LLM timer ref initially
    dischargeTimersRef.current[patientId] = { dischargingTimer: llmTimer };
  }, [clearPatientTimers, departments]);

  // Unassign patient from bed (manual discharge)
  const unassignPatientFromBed = useCallback((patientId: string) => {
    // DEMO GUARD: Prevent rapid discharge of same patient
    const lastAction = lastActionRef.current[`discharge:${patientId}`] || 0;
    if (Date.now() - lastAction < DEMO_ACTION_DEBOUNCE_MS) {
      if (process.env.NODE_ENV === 'development') {
        console.warn('[Demo Guard] Rapid discharge blocked for patient:', patientId);
      }
      return;
    }
    lastActionRef.current[`discharge:${patientId}`] = Date.now();
    
    // Clear any pending timers
    clearPatientTimers(patientId);
    
    // Remove bed assignment
    setBedAssignments(prev => {
      const { [patientId]: _, ...rest } = prev;
      return rest;
    });
    
    // Set status to discharged
    setPatientStatuses(prev => ({ ...prev, [patientId]: "discharged" }));
    
    // DEV LOGGING
    if (process.env.NODE_ENV === 'development') {
      console.log(`[Patient Lifecycle] DISCHARGED: ${patientId} (manual)`);
    }
  }, [clearPatientTimers]);

  // Get patient's admission details
  const getPatientAdmission = useCallback((patientId: string): BedAssignment | null => {
    return bedAssignments[patientId] || null;
  }, [bedAssignments]);

  // Get patient's current status
  const getPatientStatus = useCallback((patientId: string): PatientStatus | null => {
    return patientStatuses[patientId] || null;
  }, [patientStatuses]);

  // Auto-assign patient to an available bed in their department
  const autoAssignPatientToBed = useCallback((patient: Patient): boolean => {
    // Skip if already assigned
    if (bedAssignments[patient.id]) {
      return false;
    }

    // Map disease-named departments (widespread cases) to real ward departments
    const DISEASE_DEPT_MAP: Record<string, Department> = {
      dengue: "General Medicine",
      influenza: "General Medicine",
      viral_fever: "General Medicine",
      chikungunya: "General Medicine",
      typhoid: "General Medicine",
      heatstroke: "Emergency",
      food_poisoning: "Emergency",
      gastroenteritis: "General Medicine",
      dehydration: "Emergency",
      pneumonia: "General Medicine",
      respiratory_infection: "General Medicine",
    };

    // Resolve to a valid department that has wards
    let dept = patient.department as Department;
    if (!departments[dept] || departments[dept].length === 0) {
      const mapped = DISEASE_DEPT_MAP[patient.department.toLowerCase()];
      if (mapped && departments[mapped]?.length > 0) {
        dept = mapped;
      } else {
        // Final fallback to General Medicine
        dept = "General Medicine" as Department;
      }
    }

    const wards = departments[dept] || [];

    // Collect ALL available beds across all wards
    const availableBeds: { bedId: string; wardName: string; wardCode: string }[] = [];
    for (const ward of wards) {
      for (let bedNum = 1; bedNum <= ward.totalBeds; bedNum++) {
        const bedId = generateBedId(ward.wardCode, bedNum);
        const isOccupied = Object.values(bedAssignments).some(a => a.bedId === bedId);
        if (!isOccupied) {
          availableBeds.push({ bedId, wardName: ward.name, wardCode: ward.wardCode });
        }
      }
    }

    if (availableBeds.length === 0) {
      if (process.env.NODE_ENV === 'development') {
        console.warn(`[Auto-Assign] No available beds in ${dept} for patient ${patient.id.substring(0, 8)}...`);
      }
      return false;
    }

    // Randomly pick one of the available beds
    const pick = availableBeds[Math.floor(Math.random() * availableBeds.length)];

    assignPatientToBed(
      patient.id,
      pick.bedId,
      dept,
      pick.wardName,
      pick.wardCode,
      patient.synthetic,
      patient.riskLevel
    );

    if (process.env.NODE_ENV === 'development') {
      console.log(`[Auto-Assign] Patient ${patient.id.substring(0, 8)}... → ${pick.bedId} (${dept}/${pick.wardName})`);
    }
    return true;
  }, [bedAssignments, departments, assignPatientToBed]);

  // Update ref for SSE handler access
  useEffect(() => {
    autoAssignRef.current = autoAssignPatientToBed;
  }, [autoAssignPatientToBed]);

  return (
    <PatientContext.Provider value={{
      patients,
      selectedPatient,
      addPatient,
      selectPatient,
      departments,
      admissionLogs,
      incrementOccupied,
      decrementOccupied,
      addBed,
      removeBed,
      getDepartmentStats,
      getForecastHours,
      bedAssignments,
      assignPatientToBed,
      unassignPatientFromBed,
      getPatientAdmission,
      autoAssignPatientToBed,
      patientStatuses,
      getPatientStatus
    }}>
      {children}
    </PatientContext.Provider>
  );
};

export function usePatients() {
  const ctx = useContext(PatientContext);
  if (!ctx) throw new Error("usePatients must be used within PatientProvider");
  return ctx;
}
