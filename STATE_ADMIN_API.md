# State-Admin API Endpoints (Tamil Nadu Health Command Center)

**Purpose**: State-level outbreak surveillance and district risk monitoring for Tamil Nadu

**Base URL**: `http://localhost:8000` (Backend server)

---

## 🗺️ State-Admin Overview

The State-Admin dashboard monitors:
- **District-level risk assessments** (38 districts of Tamil Nadu)
- **Hospital networks** across districts
- **Outbreak clusters** and disease patterns
- **Climate factors** affecting disease spread
- **State-wide alerts** and notifications
- **Simulation/Timeline** for scenario planning

---

## 📊 Current Status

⚠️ **State-Admin is currently using MOCK DATA**

The backend has placeholder files for state-admin endpoints:
- `backend/app/routers/state_admin.py` - **Empty placeholder**
- `backend/app/routers/context.py` - **Empty placeholder**
- `backend/app/routers/hospital_notices.py` - **Empty placeholder**

**Mock data location**: `state-admin/src/data/mockData.ts`

---

## 🎯 Required Backend Endpoints (To Be Implemented)

### 1. Districts API

#### Get All Districts
```http
GET /api/state-admin/districts
```
**Response**:
```json
{
  "districts": [
    {
      "id": "chennai",
      "name": "Chennai",
      "riskLevel": "critical",
      "confidence": 89,
      "dominantCluster": "Fever + Respiratory",
      "activeHospitals": 42,
      "feverCases": 78,
      "erLoad": 85,
      "icuUsage": 72,
      "explanation": "Driven by respiratory + fever surge in dense urban zones."
    },
    {
      "id": "thiruvallur",
      "name": "Thiruvallur",
      "riskLevel": "warning",
      "confidence": 74,
      "dominantCluster": "Dengue + Fever",
      "activeHospitals": 18,
      "feverCases": 55,
      "erLoad": 62,
      "icuUsage": 48,
      "explanation": "Dengue cluster emerging near water-logged areas."
    }
    // ... all 38 Tamil Nadu districts
  ],
  "timestamp": "2026-02-22T10:00:00Z"
}
```

**Risk Levels**: `normal` | `watch` | `warning` | `critical`

#### Get Single District
```http
GET /api/state-admin/districts/{district_id}
```
**Example**: `/api/state-admin/districts/chennai`

**Response**: Detailed district data with sub-district breakdown

#### Get District by Season
```http
GET /api/state-admin/districts?season=may-aug
```
**Query Parameters**:
- `season`: `jan-apr` | `may-aug` | `sep-dec`

**Response**: District data adjusted for seasonal patterns

---

### 2. Hospitals API

#### Get Hospitals by District
```http
GET /api/state-admin/districts/{district_id}/hospitals
```
**Example**: `/api/state-admin/districts/chennai/hospitals`

**Response**:
```json
{
  "district": "Chennai",
  "hospitals": [
    {
      "id": "gh-chennai-001",
      "name": "Government General Hospital Chennai",
      "location": {
        "lat": 13.0827,
        "lng": 80.2707
      },
      "type": "Government",
      "beds": {
        "total": 500,
        "occupied": 425,
        "available": 75,
        "icuTotal": 50,
        "icuOccupied": 36
      },
      "erLoad": 85,
      "status": "high_capacity",
      "feverCases": 45,
      "dominantCluster": "Fever + Respiratory"
    },
    {
      "id": "rg-gh-001",
      "name": "Rajiv Gandhi Government General Hospital",
      "location": {
        "lat": 13.0605,
        "lng": 80.2511
      },
      "type": "Government",
      "beds": {
        "total": 300,
        "occupied": 255,
        "available": 45,
        "icuTotal": 30,
        "icuOccupied": 22
      },
      "erLoad": 78,
      "status": "moderate",
      "feverCases": 38,
      "dominantCluster": "Respiratory"
    }
    // ... all hospitals in district
  ],
  "totalHospitals": 42,
  "timestamp": "2026-02-22T10:00:00Z"
}
```

**Hospital Status**: `low` | `moderate` | `high_capacity` | `critical`

#### Get All State Hospitals
```http
GET /api/state-admin/hospitals
```
**Query Parameters**:
- `district`: Filter by district ID
- `type`: `government` | `private` | `all`
- `status`: Filter by capacity status

**Response**: List of all hospitals across Tamil Nadu with location data

---

### 3. Risk Assessment API

#### Get District Risk Summary
```http
GET /api/state-admin/risk/summary
```
**Response**:
```json
{
  "stateLevel": {
    "overallRisk": "warning",
    "confidence": 76,
    "affectedDistricts": 15,
    "totalDistricts": 38
  },
  "byRiskLevel": {
    "critical": 2,
    "warning": 8,
    "watch": 12,
    "normal": 16
  },
  "topRiskDistricts": [
    { "id": "chennai", "name": "Chennai", "riskLevel": "critical", "confidence": 89 },
    { "id": "thiruvallur", "name": "Thiruvallur", "riskLevel": "critical", "confidence": 82 }
  ],
  "timestamp": "2026-02-22T10:00:00Z"
}
```

#### Get District Heat Map Data
```http
GET /api/state-admin/risk/heatmap
```
**Response**: GeoJSON-compatible risk data for map visualization
```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "districtId": "chennai",
        "districtName": "Chennai",
        "riskLevel": "critical",
        "confidence": 89,
        "color": "#ef4444"
      },
      "geometry": {
        "type": "Polygon",
        "coordinates": [...]
      }
    }
  ],
  "timestamp": "2026-02-22T10:00:00Z"
}
```

---

### 4. Outbreak Clusters API

#### Get Active Clusters
```http
GET /api/state-admin/clusters
```
**Response**:
```json
{
  "clusters": [
    {
      "id": "cluster-001",
      "type": "Fever + Respiratory",
      "districts": ["chennai", "thiruvallur"],
      "hospitals": 28,
      "cases": 345,
      "severity": "high",
      "trending": "increasing",
      "firstDetected": "2026-02-15T00:00:00Z"
    },
    {
      "id": "cluster-002",
      "type": "Dengue + Fever",
      "districts": ["thiruvallur", "kanchipuram"],
      "hospitals": 12,
      "cases": 156,
      "severity": "moderate",
      "trending": "stable",
      "firstDetected": "2026-02-18T00:00:00Z"
    }
  ],
  "timestamp": "2026-02-22T10:00:00Z"
}
```

#### Get Cluster by District
```http
GET /api/state-admin/districts/{district_id}/clusters
```
**Response**: Clusters affecting specific district

---

### 5. Alerts & Notifications API

#### Get State Alerts
```http
GET /api/state-admin/alerts
```
**Query Parameters**:
- `severity`: `HIGH` | `MEDIUM` | `LOW`
- `district`: Filter by district ID

**Response**:
```json
{
  "alerts": [
    {
      "id": "alert-001",
      "severity": "HIGH",
      "district": "chennai",
      "districtName": "Chennai",
      "message": "Prepare isolation wards for respiratory surge. ICU capacity at 72%.",
      "category": "capacity",
      "actionRequired": true,
      "createdAt": "2026-02-22T09:30:00Z"
    },
    {
      "id": "alert-002",
      "severity": "HIGH",
      "district": "thiruvallur",
      "districtName": "Thiruvallur",
      "message": "Dengue vector control teams needed in 4 sub-districts immediately.",
      "category": "outbreak",
      "actionRequired": true,
      "createdAt": "2026-02-22T08:45:00Z"
    }
  ],
  "total": 6,
  "unread": 3,
  "timestamp": "2026-02-22T10:00:00Z"
}
```

#### Create Alert
```http
POST /api/state-admin/alerts
```
**Body**:
```json
{
  "severity": "HIGH",
  "district": "chennai",
  "message": "New respiratory cluster detected",
  "category": "outbreak",
  "actionRequired": true
}
```

---

### 6. Climate Data API

#### Get Climate by Season
```http
GET /api/state-admin/climate?season=may-aug
```
**Response**:
```json
{
  "season": "may-aug",
  "label": "May – Aug",
  "data": {
    "temperature": 38,
    "humidity": 78,
    "rainfallIndex": 45
  },
  "impact": {
    "dengueRisk": "high",
    "waterborneRisk": "moderate",
    "respiratoryRisk": "low"
  }
}
```

#### Get Climate Trends
```http
GET /api/state-admin/climate/trends?days=30
```
**Response**: Historical climate data and disease correlation

---

### 7. Analytics API

#### Get State Analytics
```http
GET /api/state-admin/analytics/overview
```
**Response**:
```json
{
  "totalDistricts": 38,
  "districtsAtRisk": 22,
  "totalHospitals": 350,
  "totalBeds": 75000,
  "occupancyRate": 68.5,
  "feverCasesTotal": 1250,
  "activeClusters": 8,
  "criticalAreas": 2,
  "timestamp": "2026-02-22T10:00:00Z"
}
```

#### Get Trend Data
```http
GET /api/state-admin/analytics/trends?district=chennai&days=30
```
**Query Parameters**:
- `district`: District ID (optional, omit for state-level)
- `days`: Number of days (default: 30)

**Response**:
```json
{
  "district": "chennai",
  "period": "30 days",
  "data": [
    { "day": 1, "risk": 65, "feverCases": 45, "erLoad": 72, "label": "Day 1" },
    { "day": 2, "risk": 68, "feverCases": 48, "erLoad": 75, "label": "Day 2" }
    // ... 30 days
  ]
}
```

#### Get Predictions
```http
GET /api/state-admin/analytics/predictions
```
**Response**: ML-based district risk predictions (next 7 days)

---

### 8. Simulation API (Timeline Feature)

#### Get Simulation State
```http
GET /api/state-admin/simulation/state
```
**Response**:
```json
{
  "isPlaying": false,
  "currentDate": "2026-05-15",
  "dayOffset": 45,
  "speed": 1.0,
  "scenario": "baseline"
}
```

#### Update Simulation
```http
POST /api/state-admin/simulation/control
```
**Body**:
```json
{
  "action": "play" | "pause" | "reset",
  "speed": 1.0,
  "scenario": "baseline" | "worst_case" | "optimistic"
}
```

---

### 9. Hospital Context API

#### Get Hospital Details
```http
GET /api/state-admin/hospitals/{hospital_id}
```
**Response**: Detailed hospital data including department breakdown

#### Switch Hospital Context
```http
POST /api/state-admin/context/switch
```
**Body**:
```json
{
  "hospitalId": "gh-chennai-001",
  "userId": "admin-user-001"
}
```
**Response**: Updates user's active hospital context

---

## 🔗 Integration with Frontend API

State-Admin can also use some Frontend endpoints for drill-down:

### From State-Admin → Frontend
1. Click district hospital → View hospital details
2. Use Frontend's `/api/departments` to see hospital departments
3. Use Frontend's `/api/predictions/{department}` for hospital forecasts

### Shared Endpoints
- `/api/admin/overview` - Both can use
- `/api/admin/alerts` - Both can use
- `/api/admin/trends/*` - Both can use

---

## 📱 Frontend Configuration

### Create API Config
```typescript
// state-admin/src/config/api.ts
export const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export const STATE_ADMIN_ENDPOINTS = {
  districts: `${API_BASE_URL}/api/state-admin/districts`,
  hospitals: (districtId: string) => `${API_BASE_URL}/api/state-admin/districts/${districtId}/hospitals`,
  riskSummary: `${API_BASE_URL}/api/state-admin/risk/summary`,
  heatmap: `${API_BASE_URL}/api/state-admin/risk/heatmap`,
  clusters: `${API_BASE_URL}/api/state-admin/clusters`,
  alerts: `${API_BASE_URL}/api/state-admin/alerts`,
  climate: (season: string) => `${API_BASE_URL}/api/state-admin/climate?season=${season}`,
  analytics: `${API_BASE_URL}/api/state-admin/analytics/overview`,
  trends: (districtId: string, days: number) => `${API_BASE_URL}/api/state-admin/analytics/trends?district=${districtId}&days=${days}`,
};
```

### Example Usage
```typescript
// Fetch districts
const response = await fetch(STATE_ADMIN_ENDPOINTS.districts);
const data = await response.json();

// Fetch hospitals in Chennai
const hospitals = await fetch(STATE_ADMIN_ENDPOINTS.hospitals('chennai'));
const hospitalData = await hospitals.json();

// Fetch risk summary
const risk = await fetch(STATE_ADMIN_ENDPOINTS.riskSummary);
const riskData = await risk.json();
```

---

## 🎨 Data Models (TypeScript)

```typescript
export type RiskLevel = "normal" | "watch" | "warning" | "critical";

export interface DistrictData {
  id: string;
  name: string;
  riskLevel: RiskLevel;
  confidence: number;
  dominantCluster: string;
  activeHospitals: number;
  feverCases: number;
  erLoad: number;
  icuUsage: number;
  explanation: string;
}

export interface HospitalData {
  id: string;
  name: string;
  location: { lat: number; lng: number };
  type: "Government" | "Private";
  beds: {
    total: number;
    occupied: number;
    available: number;
    icuTotal: number;
    icuOccupied: number;
  };
  erLoad: number;
  status: "low" | "moderate" | "high_capacity" | "critical";
  feverCases: number;
  dominantCluster: string;
}

export interface ClimateData {
  temperature: number;
  humidity: number;
  rainfallIndex: number;
}

export interface AlertData {
  id: string;
  severity: "HIGH" | "MEDIUM" | "LOW";
  district: string;
  districtName: string;
  message: string;
  category: "capacity" | "outbreak" | "resource" | "weather";
  actionRequired: boolean;
  createdAt: string;
}
```

---

## 🚀 Migration Path (Mock → Real API)

### Step 1: Create API Service
```typescript
// state-admin/src/services/stateAdminApi.ts
import { STATE_ADMIN_ENDPOINTS } from '@/config/api';

export const stateAdminApi = {
  getDistricts: async (season?: string) => {
    const url = season 
      ? `${STATE_ADMIN_ENDPOINTS.districts}?season=${season}`
      : STATE_ADMIN_ENDPOINTS.districts;
    const response = await fetch(url);
    return response.json();
  },

  getHospitals: async (districtId: string) => {
    const response = await fetch(STATE_ADMIN_ENDPOINTS.hospitals(districtId));
    return response.json();
  },

  getRiskSummary: async () => {
    const response = await fetch(STATE_ADMIN_ENDPOINTS.riskSummary);
    return response.json();
  },

  getAlerts: async (severity?: string) => {
    const url = severity
      ? `${STATE_ADMIN_ENDPOINTS.alerts}?severity=${severity}`
      : STATE_ADMIN_ENDPOINTS.alerts;
    const response = await fetch(url);
    return response.json();
  }
};
```

### Step 2: Replace Mock Data
```typescript
// In your components, replace:
// OLD:
import { getDistrictData } from '@/data/mockData';
const districts = getDistrictData(seasonKey);

// NEW:
import { stateAdminApi } from '@/services/stateAdminApi';
const { districts } = await stateAdminApi.getDistricts(seasonKey);
```

---

## 🔐 Authentication (Future)

State-Admin may require authentication:

```http
POST /api/auth/login
```
**Body**:
```json
{
  "username": "tn_admin",
  "password": "secure_password",
  "role": "state_admin"
}
```

**Response**:
```json
{
  "token": "jwt_token_here",
  "user": {
    "id": "user-001",
    "name": "Tamil Nadu Admin",
    "role": "state_admin",
    "permissions": ["view_districts", "manage_alerts", "run_simulations"]
  }
}
```

---

## 📊 Backend Implementation Priority

### Phase 1 (Critical) ✅
1. `/api/state-admin/districts` - Get all districts
2. `/api/state-admin/districts/{id}/hospitals` - Get hospitals
3. `/api/state-admin/alerts` - Get alerts

### Phase 2 (Important) ⏳
4. `/api/state-admin/risk/summary` - Risk overview
5. `/api/state-admin/clusters` - Outbreak clusters
6. `/api/state-admin/analytics/overview` - State analytics

### Phase 3 (Nice to Have) 🔮
7. `/api/state-admin/simulation/*` - Timeline simulation
8. `/api/state-admin/analytics/predictions` - ML predictions
9. `/api/state-admin/climate/*` - Climate correlation

---

## 🆚 State-Admin vs Frontend

| Feature | State-Admin | Frontend |
|---------|------------|----------|
| **Scope** | State-level (Tamil Nadu) | Hospital-level |
| **Users** | State health officials | Hospital staff |
| **Focus** | District outbreak monitoring | Patient triage & beds |
| **Geography** | 38 districts, 350+ hospitals | Single hospital |
| **Data** | Aggregate district stats | Individual patient records |
| **Actions** | Alert management, resource allocation | Admit/discharge patients |

**They are completely separate systems with different API needs!**

---

## 📝 Notes

1. **Current Status**: State-Admin uses mock data from `mockData.ts`
2. **Backend Files**: `state_admin.py`, `context.py`, `hospital_notices.py` are empty placeholders
3. **GeoJSON**: District boundaries stored in `/public/maps/tamilnadu-districts.geojson`
4. **Hospital Markers**: 30 hospitals with coordinates in `TamilNaduMap.tsx`
5. **Real-time**: State-Admin does NOT use SSE streaming (unlike Frontend)

---

**Last Updated**: February 2026  
**Status**: 🔴 Backend Not Implemented - Using Mock Data  
**Next Steps**: Implement backend endpoints in `app/routers/state_admin.py`
