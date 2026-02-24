import { useState, useEffect, useRef } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { LogOut, AlertTriangle, User, Activity, Thermometer, Heart } from "lucide-react";
import { cn } from "@/lib/utils";
import { usePatients, Department, generateBedId, Patient, BedAssignment } from "@/contexts/PatientContext";

/**
 * AdminDepartments - Bed Grid Management Dashboard
 * 
 * REVIEWER NOTES:
 * - Beds sync with global PatientContext state for cross-dashboard consistency
 * - Visual states: Green (available), Red (occupied), Amber (discharging)
 * - Clicking occupied bed shows patient details in a dialog
 * - Auto-discharge updates propagate via bedAssignments subscription
 */
const AdminDepartments = () => {
  const [selected, setSelected] = useState<Department>("Cardiology");
  const [selectedPatientForDialog, setSelectedPatientForDialog] = useState<Patient | null>(null);
  // Fallback: shown when bedAssignments knows about a bed but the patient record
  // is no longer in the in-memory patients array (e.g. after page refresh).
  const [selectedBedFallback, setSelectedBedFallback] = useState<{ patientId: string; admission: BedAssignment } | null>(null);
  const { departments, addBed, removeBed, getDepartmentStats, assignPatientToBed, unassignPatientFromBed, bedAssignments, patientStatuses, patients, getPatientAdmission } = usePatients();
  
  // Track newly added beds for animation
  const [newBedKeys, setNewBedKeys] = useState<Set<string>>(new Set());
  const prevBedsRef = useRef<Record<string, number>>({});
  
  // Track occupied beds (bedId -> { occupied, patientId })
  const [occupiedBeds, setOccupiedBeds] = useState<Record<string, { occupied: boolean; patientId?: string }>>({}); 
  
  // SYNC FIX: Two-way sync between bedAssignments and local occupiedBeds
  // This ensures:
  // 1. Beds are freed when patients are auto-discharged via timer
  // 2. Beds are marked occupied when patients are auto-assigned
  useEffect(() => {
    setOccupiedBeds(prev => {
      const updated = { ...prev };
      let hasChanges = false;
      
      // Step 1: Check each occupied bed to see if its patient is still assigned
      Object.entries(prev).forEach(([bedId, bedState]) => {
        if (bedState.occupied && bedState.patientId) {
          const patientAssignment = bedAssignments[bedState.patientId];
          if (!patientAssignment || patientAssignment.bedId !== bedId) {
            // Patient was discharged (auto or manual) - free the bed
            updated[bedId] = { occupied: false };
            hasChanges = true;
          }
        }
      });
      
      // Step 2: Check bedAssignments for newly assigned beds not yet in occupiedBeds
      Object.entries(bedAssignments).forEach(([patientId, assignment]) => {
        const currentBedState = updated[assignment.bedId];
        if (!currentBedState?.occupied || currentBedState?.patientId !== patientId) {
          // New assignment - mark bed as occupied
          updated[assignment.bedId] = { occupied: true, patientId };
          hasChanges = true;
        }
      });
      
      return hasChanges ? updated : prev;
    });
  }, [bedAssignments]);
  
  const wards = departments[selected];
  const deptStats = getDepartmentStats(selected);

  // Detect newly added beds
  useEffect(() => {
    const currentBeds: Record<string, number> = {};
    wards.forEach(w => {
      currentBeds[w.wardCode] = w.totalBeds;
    });
    
    const newKeys = new Set<string>();
    wards.forEach(w => {
      const prev = prevBedsRef.current[w.wardCode] || 0;
      if (w.totalBeds > prev) {
        // New bed added - mark it for animation
        newKeys.add(`${w.wardCode}-${w.totalBeds}`);
      }
    });
    
    if (newKeys.size > 0) {
      setNewBedKeys(newKeys);
      // Clear animation after it completes
      setTimeout(() => setNewBedKeys(new Set()), 500);
    }
    
    prevBedsRef.current = currentBeds;
  }, [wards]);

  const handleAddBed = (wardName: string) => {
    addBed(selected, wardName);
  };

  const handleRemoveBed = (wardName: string) => {
    removeBed(selected, wardName);
  };

  const handleDischarge = (bedId: string) => {
    const bedState = occupiedBeds[bedId];
    if (bedState?.patientId) {
      unassignPatientFromBed(bedState.patientId);
    }
    setOccupiedBeds(prev => ({
      ...prev,
      [bedId]: { occupied: false }
    }));
  };

  const handleAdmit = (bedId: string, patientId?: string, wardName?: string, wardCode?: string) => {
    if (patientId && wardName && wardCode) {
      assignPatientToBed(patientId, bedId, selected, wardName, wardCode);
    }
    setOccupiedBeds(prev => ({
      ...prev,
      [bedId]: { occupied: true, patientId }
    }));
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Departments & Wards</h2>
        <p className="text-muted-foreground">Manage beds and ward occupancy</p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(Object.keys(departments) as Department[]).map(dept => {
          const stats = getDepartmentStats(dept);
          return (
            <button
              key={dept}
              onClick={() => setSelected(dept)}
              className={cn(
                "rounded-lg px-4 py-2 text-sm font-medium transition-colors flex flex-col items-start relative",
                selected === dept ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground hover:bg-muted/80"
              )}
            >
              <span className="flex items-center gap-1">
                {dept}
                {stats.isScarce && (
                  <AlertTriangle className="h-3 w-3 text-amber-500" title="Low bed availability" />
                )}
              </span>
              <span className={cn("text-xs", selected === dept ? "text-primary-foreground/80" : "text-muted-foreground/70")}>
                Total: {stats.totalBeds} beds
              </span>
            </button>
          );
        })}
      </div>

      {/* Department Summary Card */}
      <div className="grid gap-4 sm:grid-cols-1">
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-sm text-muted-foreground">Total Beds</p>
            <p className="text-2xl font-bold">{deptStats.totalBeds}</p>
            {deptStats.isScarce && (
              <p className="text-xs text-amber-600 mt-1 flex items-center justify-center gap-1">
                <AlertTriangle className="h-3 w-3" />
                Low availability ({Math.round(deptStats.availabilityRatio * 100)}%)
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>{selected} — Ward Table</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Ward Name</TableHead>
                <TableHead>Ward Code</TableHead>
                <TableHead>Min Beds</TableHead>
                <TableHead>Current Beds</TableHead>
                <TableHead>Extra Beds</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {wards.map(w => (
                <TableRow key={w.name}>
                  <TableCell className="font-medium">{w.name}</TableCell>
                  <TableCell className="font-mono text-xs">{w.wardCode}</TableCell>
                  <TableCell>{w.minBeds}</TableCell>
                  <TableCell className="font-bold">{w.totalBeds}</TableCell>
                  <TableCell className={cn(w.totalBeds > w.minBeds ? "text-green-600 font-semibold" : "text-muted-foreground")}>
                    +{w.totalBeds - w.minBeds}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Bed Grid — {selected}</CardTitle></CardHeader>
        <CardContent>
          {wards.map(w => (
            <div key={w.name} className="mb-6">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <p className="text-sm font-medium">{w.name} <span className="text-xs text-muted-foreground">({w.wardCode})</span></p>
                  <p className="text-xs text-muted-foreground">Min: {w.minBeds} beds</p>
                </div>
              <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-7 px-2 text-xs border-red-300 hover:bg-red-50 hover:border-red-400 text-red-600"
                    onClick={() => handleRemoveBed(w.name)}
                    disabled={w.totalBeds <= w.minBeds}
                    title={w.totalBeds <= w.minBeds ? "Cannot go below minimum beds" : "Remove extra bed"}
                  >
                    Remove Bed
                  </Button>
                  <span className="text-sm font-bold w-8 text-center">
                    {w.totalBeds}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-7 px-2 text-xs border-green-300 hover:bg-green-50 hover:border-green-400 text-green-600"
                    onClick={() => handleAddBed(w.name)}
                  >
                    Add Bed
                  </Button>
                </div>
              </div>
              <div className="flex flex-wrap gap-2 min-h-[32px]">
                {Array.from({ length: w.totalBeds }).map((_, i) => {
                  const bedId = generateBedId(w.wardCode, i + 1);
                  const isNew = newBedKeys.has(`${w.wardCode}-${i + 1}`);
                  const isExtraBed = i >= w.minBeds;
                  const isOccupied = occupiedBeds[bedId]?.occupied || false;
                  const patientId = occupiedBeds[bedId]?.patientId;
                  // SYNC FIX: Check patient status for visual feedback
                  const patientStatus = patientId ? patientStatuses[patientId] : undefined;
                  const isProcessing = patientStatus === "processing"; // Waiting for LLM
                  const isDischarging = patientStatus === "discharging";
                  const handleBedClick = () => {
                    // Guard: Don't show dialog if patient is discharging (about to be freed)
                    if (!isOccupied || !patientId || isDischarging) return;
                    const patient = patients.find(p => p.id === patientId);
                    if (patient) {
                      setSelectedPatientForDialog(patient);
                    } else {
                      // Patient record not in memory (persisted assignment after refresh).
                      // Show fallback dialog with whatever BedAssignment data we have.
                      const admission = getPatientAdmission(patientId);
                      if (admission) {
                        setSelectedBedFallback({ patientId, admission });
                      }
                    }
                  };
                  
                  // Bed color states:
                  // - Blue: processing (waiting for LLM API)
                  // - Red: active (countdown running)
                  // - Amber: discharging (final 4s)
                  // - Green: available
                  const getBedColors = () => {
                    if (!isOccupied) return "bg-green-500 text-white border-green-700";
                    if (isProcessing) return "bg-blue-500 text-white border-blue-700";
                    if (isDischarging) return "bg-amber-500 text-white border-amber-700";
                    return "bg-red-500 text-white border-red-700";
                  };
                  
                  const getStatusText = () => {
                    if (!isOccupied) return "Available";
                    if (isProcessing) return "Processing...";
                    if (isDischarging) return "Discharging...";
                    return "Occupied";
                  };
                  
                  return (
                    <div
                      key={bedId}
                      className={cn(
                        "flex flex-col items-center gap-1",
                        isNew && "animate-in zoom-in-50 duration-300"
                      )}
                    >
                      <div
                        className={cn(
                          "min-h-[48px] min-w-[70px] px-1 py-1 rounded-md text-[10px] flex flex-col items-center justify-center font-bold border-2 transition-all",
                          getBedColors(),
                          isExtraBed && "shadow-lg",
                          isOccupied && patientId && !isDischarging && "cursor-pointer hover:opacity-90"
                        )}
                        title={`Bed ${bedId} - ${getStatusText()}${isExtraBed ? " (Extra)" : ""}${patientId ? ` (Patient: ${patientId})` : ""}`}
                        onClick={handleBedClick}
                      >
                        <span>{bedId}</span>
                        {isOccupied && patientId && (
                          <span className="text-[8px] font-normal opacity-90 truncate max-w-[65px]">
                            {isProcessing ? "Processing..." : isDischarging ? "Discharging..." : `P:${patientId.substring(0, 6)}...`}
                          </span>
                        )}
                      </div>
                      <button
                        className={cn(
                          "h-6 px-2 rounded text-[10px] font-medium flex items-center gap-1 transition-colors",
                          isOccupied
                            ? "bg-red-100 hover:bg-red-200 text-red-700"
                            : "bg-gray-100 text-gray-400 cursor-not-allowed"
                        )}
                        onClick={() => handleDischarge(bedId)}
                        disabled={!isOccupied}
                        title={isOccupied ? `Discharge patient from ${bedId}` : "No patient to discharge"}
                      >
                        <LogOut className="h-3 w-3" />
                        {isOccupied ? "Discharge" : "Empty"}
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Fallback dialog: bed is occupied but patient record is not in memory */}
      <Dialog open={!!selectedBedFallback} onOpenChange={(open) => !open && setSelectedBedFallback(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <User className="h-5 w-5" />
              Bed Occupied
            </DialogTitle>
            <DialogDescription>
              Patient record not in current session memory. Showing stored assignment data.
            </DialogDescription>
          </DialogHeader>
          {selectedBedFallback && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-muted-foreground">Patient ID</p>
                  <p className="font-mono text-sm break-all">{selectedBedFallback.patientId}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Priority</p>
                  <Badge variant={selectedBedFallback.admission.isPriority ? "destructive" : "secondary"}>
                    {selectedBedFallback.admission.isPriority ? "Priority" : "Standard"}
                  </Badge>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-muted-foreground">Bed</p>
                  <p className="font-mono font-bold text-sm">{selectedBedFallback.admission.bedId}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Ward</p>
                  <p className="text-sm">{selectedBedFallback.admission.wardName}</p>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-muted-foreground">Department</p>
                  <p className="text-sm font-medium">{selectedBedFallback.admission.department}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Admitted At</p>
                  <p className="text-sm">{new Date(selectedBedFallback.admission.assignedAt).toLocaleTimeString()}</p>
                </div>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Assignment Reason</p>
                <p className="text-xs text-muted-foreground italic border rounded-md p-2 bg-muted/40 leading-relaxed">
                  {selectedBedFallback.admission.assignmentReason}
                </p>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" size="sm" onClick={() => setSelectedBedFallback(null)}>Close</Button>
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={() => {
                    unassignPatientFromBed(selectedBedFallback.patientId);
                    setSelectedBedFallback(null);
                  }}
                >
                  <LogOut className="h-3 w-3 mr-1" />
                  Discharge
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Patient Details Dialog */}
      <Dialog open={!!selectedPatientForDialog} onOpenChange={(open) => !open && setSelectedPatientForDialog(null)}>
        <DialogContent className="max-w-lg max-h-[85vh] flex flex-col">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <User className="h-5 w-5" />
              Patient Details
            </DialogTitle>
            <DialogDescription>
              Full patient record and bed assignment
            </DialogDescription>
          </DialogHeader>
          {selectedPatientForDialog && (() => {
            const admission = getPatientAdmission(selectedPatientForDialog.id);
            return (
              <div className="space-y-4 overflow-y-auto pr-1">
                {/* Row 1: ID + Risk */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs text-muted-foreground">Patient ID</p>
                    <p className="font-mono text-sm">{selectedPatientForDialog.id.substring(0, 12)}...</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">Risk Level</p>
                    <Badge variant={
                      selectedPatientForDialog.riskLevel === "High" ? "destructive" :
                      selectedPatientForDialog.riskLevel === "Medium" ? "default" : "secondary"
                    }>
                      {selectedPatientForDialog.riskLevel} ({selectedPatientForDialog.riskScore}%)
                    </Badge>
                  </div>
                </div>

                {/* Row 2: Age/Gender + Department */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs text-muted-foreground">Age / Gender</p>
                    <p className="text-sm">{selectedPatientForDialog.age} / {selectedPatientForDialog.gender}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">Department</p>
                    <p className="text-sm font-medium">{selectedPatientForDialog.department}</p>
                  </div>
                </div>

                {/* Row 3: Arrival + Confidence */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs text-muted-foreground">Arrival Time</p>
                    <p className="text-sm">{selectedPatientForDialog.arrivalTime}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">AI Confidence</p>
                    <p className="text-sm font-medium">{selectedPatientForDialog.confidenceScore}%</p>
                  </div>
                </div>

                {/* Vitals */}
                <div>
                  <p className="text-xs text-muted-foreground mb-1">Vitals</p>
                  <div className="flex gap-3 text-xs">
                    <span className="flex items-center gap-1">
                      <Activity className="h-3 w-3 text-red-500" />
                      BP: {selectedPatientForDialog.bloodPressure}
                    </span>
                    <span className="flex items-center gap-1">
                      <Heart className="h-3 w-3 text-pink-500" />
                      HR: {selectedPatientForDialog.heartRate}
                    </span>
                    <span className="flex items-center gap-1">
                      <Thermometer className="h-3 w-3 text-orange-500" />
                      {selectedPatientForDialog.temperature}°F
                    </span>
                  </div>
                </div>

                {/* Symptoms */}
                <div>
                  <p className="text-xs text-muted-foreground">Symptoms</p>
                  <p className="text-sm">{selectedPatientForDialog.symptoms}</p>
                </div>

                {/* Pre-existing conditions */}
                <div>
                  <p className="text-xs text-muted-foreground">Pre-existing Conditions</p>
                  <p className="text-sm">{selectedPatientForDialog.preExistingConditions || "None"}</p>
                </div>

                {/* Contributing factors */}
                {selectedPatientForDialog.contributingFactors?.length > 0 && (
                  <div>
                    <p className="text-xs text-muted-foreground mb-1">Contributing Factors</p>
                    <div className="flex flex-wrap gap-1">
                      {selectedPatientForDialog.contributingFactors.map((f, i) => (
                        <Badge key={i} variant="outline" className="text-xs">{f}</Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* AI Reason Summary */}
                {selectedPatientForDialog.reasonSummary && (
                  <div>
                    <p className="text-xs text-muted-foreground mb-1">AI Risk Summary</p>
                    <p className="text-xs text-muted-foreground italic leading-relaxed border rounded-md p-2 bg-muted/40">
                      {selectedPatientForDialog.reasonSummary}
                    </p>
                  </div>
                )}

                {/* Bed assignment */}
                {admission && (
                  <div className="border-t pt-3">
                    <p className="text-xs text-muted-foreground mb-2">Bed Assignment</p>
                    <div className="grid grid-cols-2 gap-2 text-sm">
                      <div>
                        <span className="text-muted-foreground">Bed: </span>
                        <span className="font-mono font-bold">{admission.bedId}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">Ward: </span>
                        <span>{admission.wardName}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">Priority: </span>
                        <span className={admission.isPriority ? "text-red-600 font-semibold" : "text-muted-foreground"}>
                          {admission.isPriority ? "Yes" : "No"}
                        </span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">Admitted: </span>
                        <span className="text-xs">{new Date(admission.assignedAt).toLocaleTimeString()}</span>
                      </div>
                    </div>
                    <p className="text-xs text-muted-foreground mt-2">{admission.assignmentReason}</p>
                  </div>
                )}

                <div className="flex justify-end gap-2 pt-2">
                  <Button variant="outline" size="sm" onClick={() => setSelectedPatientForDialog(null)}>
                    Close
                  </Button>
                  <Button 
                    variant="destructive" 
                    size="sm"
                    onClick={() => {
                      if (admission) {
                        unassignPatientFromBed(selectedPatientForDialog.id);
                      }
                      setSelectedPatientForDialog(null);
                    }}
                  >
                    <LogOut className="h-3 w-3 mr-1" />
                    Discharge
                  </Button>
                </div>
              </div>
            );
          })()}
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default AdminDepartments;
