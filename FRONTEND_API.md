# Frontend API Endpoints (Hospital Triage System)

**Purpose**: Hospital-level patient triage, queue management, and bed forecasting

**Base URL**: `http://localhost:8000` (Backend server)

**Frontend**: Hospital Dashboard for single hospital operations

---

## 🏥 Frontend Overview

The Frontend dashboard manages:
- **Patient triage** with AI risk assessment
- **Department queues** and wait times
- **Bed/Ward management** (add, remove, admit, discharge)
- **ML predictions** for bed occupancy (24h forecast)
- **Real-time patient stream** (SSE)
- **EMR/Audio file upload** for patient data extraction

---

## 🎯 Core Endpoints (Hospital Operations)

### 1. Departments API

#### Get All Departments
```http
GET /api/departments
GET /api/departments/
```
**Response**:
```json
{
  "departments": [
    {
      "name": "Emergency",
      "totalBeds": 100,
      "occupiedBeds": 45,
      "availableBeds": 55,
      "occupancyPercentage": 45.0,
      "wards": [
        {
          "name": "Resuscitation Bay",
          "totalBeds": 30,
          "occupiedBeds": 18,
          "availableBeds": 12,
          "occupancyPercentage": 60.0
        },
        {
          "name": "Observation",
          "totalBeds": 40,
          "occupiedBeds": 15,
          "availableBeds": 25,
          "occupancyPercentage": 37.5
        }
      ]
    },
    {
      "name": "Cardiology",
      "totalBeds": 80,
      "occupiedBeds": 52,
      "availableBeds": 28,
      "occupancyPercentage": 65.0,
      "wards": [...]
    }
  ]
}
```

**Available Departments**:
- Emergency
- Cardiology
- Pediatrics
- Orthopedics
- Neurology

#### Get Single Department
```http
GET /api/departments/{department_name}
```
**Example**: `/api/departments/Emergency`

**Response**: Department details with ward breakdown

#### Get Available Beds
```http
GET /api/departments/{department_name}/beds/available
```
**Response**:
```json
{
  "department": "Emergency",
  "availableBeds": 55,
  "totalBeds": 100,
  "occupancyPercentage": 45.0
}
```

---

### 2. Patient Queue API

#### Get Department Queue
```http
GET /api/departments/{department_name}/queue
```
**Example**: `/api/departments/Emergency/queue`

**Response**:
```json
{
  "department": "Emergency",
  "queue": [
    {
      "patientId": "p-001",
      "name": "John Doe",
      "age": 45,
      "riskLevel": "high",
      "estimatedWaitTime": 15,
      "arrivalTime": "2026-02-22T10:30:00Z",
      "symptoms": ["chest pain", "shortness of breath"]
    },
    {
      "patientId": "p-002",
      "name": "Jane Smith",
      "age": 32,
      "riskLevel": "medium",
      "estimatedWaitTime": 45,
      "arrivalTime": "2026-02-22T10:35:00Z",
      "symptoms": ["fever", "headache"]
    }
  ],
  "queueLength": 2,
  "averageWaitTime": 30
}
```

#### Add Patient to Queue
```http
POST /api/departments/{department_name}/queue
```
**Body**:
```json
{
  "patientId": "p-003",
  "name": "Alice Brown",
  "age": 28,
  "riskLevel": "low",
  "estimatedWaitTime": 60
}
```
**Response**: Created patient in queue

#### Remove Patient from Queue
```http
DELETE /api/departments/{department_name}/queue/{patient_id}
```
**Example**: `/api/departments/Emergency/queue/p-001`

**Response**: Confirmation of removal

---

### 3. Bed Management API

#### Admit Patient (Increment Occupied)
```http
POST /api/departments/{department_name}/wards/{ward_name}/increment
```
**Example**: `/api/departments/Cardiology/wards/ICU/increment`

**Response**:
```json
{
  "department": "Cardiology",
  "ward_name": "ICU",
  "total_beds": 20,
  "occupied": 13,
  "available": 7,
  "occupancy_percentage": 65.0,
  "message": "Bed occupied successfully"
}
```

#### Discharge Patient (Decrement Occupied)
```http
POST /api/departments/{department_name}/wards/{ward_name}/decrement
```
**Example**: `/api/departments/Cardiology/wards/ICU/decrement`

**Response**:
```json
{
  "department": "Cardiology",
  "ward_name": "ICU",
  "total_beds": 20,
  "occupied": 12,
  "available": 8,
  "occupancy_percentage": 60.0,
  "message": "Bed released successfully"
}
```

#### Add Bed Capacity
```http
POST /api/departments/{department_name}/wards/{ward_name}/add-capacity?beds_to_add=5
```
**Query Parameters**:
- `beds_to_add`: Number of beds to add (default: 1)

**Example**: `/api/departments/Emergency/wards/Resuscitation%20Bay/add-capacity?beds_to_add=5`

**Response**:
```json
{
  "department": "Emergency",
  "ward": "Resuscitation Bay",
  "total": 35,
  "occupied": 18,
  "available": 17,
  "minBeds": 30,
  "message": "Added 5 bed(s) to capacity",
  "last_updated": "2026-02-22T10:45:00Z"
}
```

#### Remove Bed Capacity
```http
POST /api/departments/{department_name}/wards/{ward_name}/remove-capacity?beds_to_remove=3
```
**Query Parameters**:
- `beds_to_remove`: Number of beds to remove (default: 1)

**Constraints**: 
- Cannot reduce below minimum bed count
- Cannot reduce below current occupied count

**Response**:
```json
{
  "department": "Emergency",
  "ward": "Resuscitation Bay",
  "total": 32,
  "occupied": 18,
  "available": 14,
  "minBeds": 30,
  "message": "Removed 3 bed(s) from capacity",
  "last_updated": "2026-02-22T10:50:00Z"
}
```

**Error Response** (if constraint violated):
```json
{
  "detail": "Cannot reduce below minimum bed count of 30"
}
```

---

### 4. Forecasting API

#### Get Department Forecast
```http
GET /api/departments/{department_name}/forecast
```
**Example**: `/api/departments/Cardiology/forecast`

**Response**:
```json
{
  "department": "Cardiology",
  "forecasts": {
    "General Ward": null,
    "ICU": 4.5,
    "Intermediate Care": 8.2
  },
  "timestamp": "2026-02-22T10:00:00Z"
}
```
**Note**: `null` means ward not filling within forecast window

#### Get Ward Forecast
```http
GET /api/departments/{department_name}/wards/{ward_name}/forecast
```
**Example**: `/api/departments/Cardiology/wards/ICU/forecast`

**Response**:
```json
{
  "department": "Cardiology",
  "ward": "ICU",
  "forecast_hours": 4.5,
  "current_available": 7,
  "current_occupied": 13,
  "total_beds": 20,
  "timestamp": "2026-02-22T10:00:00Z"
}
```

#### Get Critical Wards
```http
GET /api/departments/analytics/critical-wards?threshold_hours=2.0
```
**Query Parameters**:
- `threshold_hours`: Alert threshold in hours (default: 2.0)

**Response**:
```json
{
  "threshold_hours": 2.0,
  "critical_wards": [
    {
      "department": "Emergency",
      "ward": "Resuscitation Bay",
      "forecast_hours": 1.5,
      "status": "critical",
      "current_available": 5,
      "total_beds": 30
    },
    {
      "department": "Cardiology",
      "ward": "ICU",
      "forecast_hours": 1.8,
      "status": "critical",
      "current_available": 3,
      "total_beds": 20
    }
  ],
  "count": 2,
  "timestamp": "2026-02-22T10:00:00Z"
}
```

---

### 5. ML Predictions API

#### Train ML Model
```http
POST /api/predictions/train
```
**Response**:
```json
{
  "status": "training_started",
  "estimatedTime": "2 minutes",
  "modelVersion": "2.1"
}
```

#### Get Model Info
```http
GET /api/predictions/model-info
```
**Response**:
```json
{
  "modelVersion": "2.1",
  "accuracy": 0.87,
  "trainedAt": "2026-02-22T08:00:00Z",
  "dataPointsUsed": 5000,
  "status": "ready"
}
```

#### Get Department Predictions (24h)
```http
GET /api/predictions/{department}
```
**Example**: `/api/predictions/Emergency`

**Response**:
```json
{
  "department": "Emergency",
  "generated_at": "2026-02-22T10:00:00Z",
  "predictions": [
    {
      "datetime": "2026-02-22T11:00:00Z",
      "hours_ahead": 1,
      "predicted_occupied": 48,
      "predicted_available": 52,
      "predicted_occupancy_rate": 0.48,
      "confidence_lower": 45,
      "confidence_upper": 51,
      "total_beds": 100
    },
    {
      "datetime": "2026-02-22T12:00:00Z",
      "hours_ahead": 2,
      "predicted_occupied": 52,
      "predicted_available": 48,
      "predicted_occupancy_rate": 0.52,
      "confidence_lower": 48,
      "confidence_upper": 56,
      "total_beds": 100
    }
    // ... next 22 hours
  ]
}
```

#### Get Daily Forecast (7 days)
```http
GET /api/predictions/{department}/daily
```
**Response**:
```json
{
  "department": "Emergency",
  "generated_at": "2026-02-22T10:00:00Z",
  "forecasts": [
    {
      "date": "2026-02-22",
      "avg_occupied": 48.5,
      "avg_available": 51.5,
      "avg_occupancy_rate": 0.485,
      "min_available": 42,
      "max_available": 58,
      "total_beds": 100
    }
    // ... next 6 days
  ]
}
```

#### Get All Departments Predictions
```http
GET /api/predictions
GET /api/predictions/
```
**Response**: Predictions for all departments

#### Get Peak Hours
```http
GET /api/predictions/{department}/peak-hours
```
**Response**:
```json
{
  "department": "Emergency",
  "peak_hours": [
    {
      "hour": 14,
      "label": "2:00 PM",
      "predicted_occupancy": 0.82
    },
    {
      "hour": 18,
      "label": "6:00 PM",
      "predicted_occupancy": 0.78
    }
  ]
}
```

---

### 6. Patients API

#### Create Patient (AI Triage)
```http
POST /api/patients/
```
**Body**:
```json
{
  "name": "John Doe",
  "age": 45,
  "gender": "Male",
  "symptoms": ["chest pain", "shortness of breath"],
  "bloodPressure": "140/90",
  "heartRate": 95,
  "temperature": 37.2,
  "preExistingConditions": ["Hypertension", "Diabetes"]
}
```

**Response**:
```json
{
  "patientId": "p-12345",
  "name": "John Doe",
  "age": 45,
  "gender": "Male",
  "riskLevel": "high",
  "riskScore": 0.82,
  "department": "Cardiology",
  "priority": "immediate",
  "contributingFactors": [
    "High heart rate",
    "Chest pain symptom",
    "Pre-existing cardiac condition"
  ],
  "explanation": "Patient exhibits critical cardiac symptoms requiring immediate cardiology assessment. High heart rate (95 bpm) combined with chest pain indicates potential cardiac event.",
  "estimatedWaitTime": 5,
  "createdAt": "2026-02-22T10:00:00Z"
}
```

**Risk Levels**: `low` | `medium` | `high` | `critical`

#### Get All Patients
```http
GET /api/patients/
```
**Response**: List of all patients in system

#### Get Patient Analysis
```http
GET /api/patients/{patient_id}/analysis
```
**Example**: `/api/patients/p-12345/analysis`

**Response**: Detailed patient risk analysis and ML explanation

---

### 7. Real-time Streaming (SSE)

#### Realtime Patient Stream
```http
GET /api/patients/realtime
```
**Type**: Server-Sent Events (SSE)

**Description**: Continuous stream of synthetic patients every 2 seconds

**Frontend Usage**:
```javascript
const eventSource = new EventSource('http://localhost:8000/api/patients/realtime');

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('New patient:', data.patient);
  
  // data.patient structure:
  // {
  //   patientId: "p-xxx",
  //   name: "...",
  //   age: ...,
  //   riskLevel: "...",
  //   department: "...",
  //   ...
  // }
};

eventSource.onerror = (error) => {
  console.error('SSE error:', error);
  eventSource.close();
};

// Close connection when done
// eventSource.close();
```

---

### 8. Upload API

#### Upload EMR/EHR File or Audio
```http
POST /api/upload/
```
**Content-Type**: `multipart/form-data`

**Supported Formats**:
- **Documents**: PDF, TXT, JSON
- **Audio**: MP3, WAV, M4A, OGG, FLAC, WEBM, MP4

**Example (cURL)**:
```bash
curl -X POST "http://localhost:8000/api/upload/" \
  -F "file=@patient_record.pdf"
```

**Example (JavaScript)**:
```javascript
const formData = new FormData();
formData.append('file', fileInput.files[0]);

const response = await fetch('http://localhost:8000/api/upload/', {
  method: 'POST',
  body: formData
});

const patient = await response.json();
```

**Response**: Same as Create Patient response (patient with AI triage)

---

### 9. Admin Analytics API

#### Get Overview
```http
GET /api/admin/overview
```
**Response**:
```json
{
  "totalPatients": 1250,
  "riskDistribution": {
    "low": 420,
    "medium": 580,
    "high": 200,
    "critical": 50
  },
  "departmentLoad": {
    "Emergency": 0.72,
    "Cardiology": 0.65,
    "Pediatrics": 0.58
  },
  "timestamp": "2026-02-22T10:00:00Z"
}
```

#### Get Risk Summary
```http
GET /api/admin/risk-summary
```
**Response**: Breakdown of patients by risk level

#### Get Symptom Trends
```http
GET /api/admin/trends/symptoms?days=7
```
**Query Parameters**:
- `days`: Number of days (1-60, default: 7)

**Response**:
```json
{
  "period": "7 days",
  "symptoms": [
    { "symptom": "Fever", "count": 345, "percentage": 27.6 },
    { "symptom": "Cough", "count": 298, "percentage": 23.8 },
    { "symptom": "Chest pain", "count": 156, "percentage": 12.5 }
  ]
}
```

#### Get Weekly Risk Trend
```http
GET /api/admin/trends/weekly-risk
```

#### Get Department Trends
```http
GET /api/admin/trends/departments
```

#### Get Alerts
```http
GET /api/admin/alerts
```

---

## 🔧 Frontend Configuration

### API Config File
```typescript
// frontend/src/config/api.ts
export const API_BASE_URL = "http://127.0.0.1:8000";

export const ENDPOINTS = {
  departments: `${API_BASE_URL}/api/departments`,
  patients: `${API_BASE_URL}/api/patients`,
  predictions: `${API_BASE_URL}/api/predictions`,
  upload: `${API_BASE_URL}/api/upload`,
  realtime: `${API_BASE_URL}/api/patients/realtime`,
  admin: `${API_BASE_URL}/api/admin`,
};
```

### React/TypeScript Examples

#### Fetch Departments
```typescript
const response = await fetch(`${API_BASE_URL}/api/departments`);
const data = await response.json();
```

#### Create Patient
```typescript
const patient = {
  name: "John Doe",
  age: 45,
  gender: "Male",
  symptoms: ["fever", "cough"],
  bloodPressure: "120/80",
  heartRate: 75,
  temperature: 38.5,
  preExistingConditions: []
};

const response = await fetch(`${API_BASE_URL}/api/patients/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(patient)
});

const result = await response.json();
```

#### Get Predictions
```typescript
const response = await fetch(`${API_BASE_URL}/api/predictions/Emergency`);
const predictions = await response.json();
```

#### Real-time Stream
```typescript
const eventSource = new EventSource(`${API_BASE_URL}/api/patients/realtime`);

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  addPatientToUI(data.patient);
};
```

---

## 🚨 Error Codes

| Code | Description |
|------|-------------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request (validation error) |
| 404 | Resource not found |
| 500 | Internal Server Error |

### Common Errors

**Ward Not Found**:
```json
{
  "detail": "Ward 'Invalid' not found in department 'Cardiology'"
}
```

**At Full Capacity**:
```json
{
  "detail": "Ward 'ICU' is at full capacity"
}
```

**No Occupied Beds**:
```json
{
  "detail": "Ward 'ICU' has no occupied beds to release"
}
```

**Below Minimum**:
```json
{
  "detail": "Cannot reduce below minimum bed count of 30"
}
```

---

## 📊 Available Departments & Wards

### Emergency
- Resuscitation Bay (30 beds)
- Observation (40 beds)
- Fast Track (30 beds)

### Cardiology
- General Ward (30 beds)
- ICU (20 beds)
- Intermediate Care (30 beds)

### Pediatrics
- General Pediatrics (40 beds)
- NICU (15 beds)
- Observation (20 beds)

### Orthopedics
- General Ward (30 beds)
- Post-Op (25 beds)

### Neurology
- General Ward (25 beds)
- ICU (15 beds)

---

## 🎨 Data Models (TypeScript)

```typescript
export interface Patient {
  patientId: string;
  name: string;
  age: number;
  gender: "Male" | "Female" | "Other";
  symptoms: string[];
  bloodPressure: string;
  heartRate: number;
  temperature: number;
  preExistingConditions: string[];
  riskLevel: "low" | "medium" | "high" | "critical";
  riskScore: number;
  department: string;
  contributingFactors: string[];
  explanation: string;
  estimatedWaitTime: number;
  createdAt: string;
}

export interface Department {
  name: string;
  totalBeds: number;
  occupiedBeds: number;
  availableBeds: number;
  occupancyPercentage: number;
  wards: Ward[];
}

export interface Ward {
  name: string;
  totalBeds: number;
  occupiedBeds: number;
  availableBeds: number;
  occupancyPercentage: number;
}

export interface Prediction {
  datetime: string;
  hours_ahead: number;
  predicted_occupied: number;
  predicted_available: number;
  predicted_occupancy_rate: number;
  confidence_lower: number;
  confidence_upper: number;
  total_beds: number;
}
```

---

## 🔗 Related Documentation

- **Backend**: `backend/README.md`
- **API Examples**: `backend/API_EXAMPLES.txt`
- **State-Admin API**: `STATE_ADMIN_API.md` (separate system)

---

**Last Updated**: February 2026  
**Status**: ✅ Fully Implemented  
**Base URL**: `http://localhost:8000`  
**Docs**: `http://localhost:8000/api/docs`
