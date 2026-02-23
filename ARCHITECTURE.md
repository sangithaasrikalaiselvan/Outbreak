# 🏗️ CareFlow AI - System Architecture

## System Overview

```
┌────────────────────────────────────────────────────────────┐
│                     HTTP/WebSocket Clients                  │
├────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────┐              ┌──────────────────┐    │
│  │   Frontend       │              │  State Admin     │    │
│  │  (React/Vite)   │              │  (React/Vite)   │    │
│  │  :8080           │              │  :8081           │    │
│  │                  │              │                  │    │
│  │ - Hospital UI    │              │ - State-level    │    │
│  │ - Patient Mgmt   │              │   Dashboard      │    │
│  │ - Dept Ops       │              │ - Risk Analysis  │    │
│  │ - Real-time      │              │ - Districts      │    │
│  │   Updates        │              │ - Alerts         │    │
│  └────────┬─────────┘              └────────┬─────────┘    │
│           │                                  │              │
│           │        CORS-enabled             │              │
│           │        HTTP POST/GET             │              │
│           │        WebSocket (SSE)           │              │
│           └──────────────┬───────────────────┘              │
│                          │                                  │
│                          ▼                                  │
│           ┌──────────────────────────────┐                │
│           │     Backend (FastAPI)        │                │
│           │     Python, Uvicorn          │                │
│           │     :8000                    │                │
│           │                              │                │
│           │  CORS Origins:               │                │
│           │  - localhost:8080            │                │
│           │  - localhost:8081            │                │
│           │  - localhost:5173            │                │
│           │  - 127.0.0.1:*               │                │
│           └──────────────┬───────────────┘                │
│                          │                                  │
└──────────────────────────┼──────────────────────────────────┘
                           │
            ┌──────────────┼──────────────┬───────────────┐
            ▼              ▼              ▼               ▼
      ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
      │ Routers  │  │ Services │  │ Database │  │ Real-time│
      │ & Models │  │ & Logic  │  │          │  │ Events   │
      └──────────┘  └──────────┘  └──────────┘  └──────────┘
```

---

## Core Components

### 1. Backend (FastAPI)
**Location**: `backend/app/`

**Key Files**:
- `main.py` - Application entry point, CORS configuration
- `core/config.py` - Configuration management
- `core/security.py` - Authentication & authorization
- `core/dependencies.py` - Dependency injection

**Routers** (`routers/`):
- `departments.py` - Department CRUD, bed management
- `patients.py` - Patient admission, queue management
- `predictions.py` - ML-driven bed predictions
- `admin.py` - Analytics & system admin
- `realtime.py` - WebSocket connections
- `upload.py` - File upload handling

**Services** (`services/`):
- Business logic implementation
- Data transformation
- External integrations

**Models** (`models/`):
- `department.py` - Department schema
- `patient.py` - Patient schema
- `outbreak.py` - Outbreak detection
- `signal.py` - Disease signals

**Real-time** (`realtime/`):
- `broadcaster.py` - Event broadcasting
- `ws_manager.py` - WebSocket management

**ML** (`ml/`):
- `bed_predictor.py` - Bed availability prediction
- `data_generator.py` - Training data generation

---

### 2. Frontend (React + Vite)
**Location**: `frontend/`

**Key Files**:
- `src/App.tsx` - Root component
- `src/main.tsx` - Entry point
- `src/config/api.ts` - API configuration & endpoints
- `vite.config.ts` - Vite configuration (Port: 8080)

**Directories**:
- `src/components/` - Reusable UI components
- `src/pages/` - Page components
- `src/contexts/` - React contexts for state
- `src/hooks/` - Custom React hooks
- `src/lib/` - Utility functions

**Styling**:
- Tailwind CSS via `tailwind.config.ts`
- PostCSS configuration
- ShadCN/UI components

---

### 3. State Admin (React + Vite)
**Location**: `state-admin/`

**Key Files**:
- `src/App.tsx` - Root component
- `src/main.tsx` - Entry point
- `src/config/api.ts` - API configuration & endpoints ⭐ (NEW)
- `vite.config.ts` - Vite configuration (Port: 8081) ⭐ (UPDATED to 8081)

**Directories**:
- `src/components/` - State-level dashboard components
- `src/pages/` - District, hospital, analytics pages
- `src/data/` - Mock/static data
- `src/hooks/` - Custom hooks
- `src/lib/` - Utility functions

---

## Communication Flow

### API Request Flow
```
1. User Action (Click button)
   ↓
2. React Component Event Handler
   ↓
3. API Call via fetch() / axios
   ↓
4. Browser CORS Check
   ↓
5. HTTP Request to Backend
   ↓
6. Backend Router receives request
   ↓
7. Service Logic Execution
   ↓
8. Database/Cache Query
   ↓
9. Response serialization
   ↓
10. CORS Response Headers Added
    ↓
11. Response sent to Frontend
    ↓
12. React setState() or state update
    ↓
13. UI re-renders with new data
```

### Real-time Flow (WebSocket)
```
Frontend ──────────────────────────► Backend
   ↑                                   ▼
   │                            Listen on /api/patients/realtime
   │                                   ▼
   │                            Event triggers (new patient, bed update)
   │                                   ▼
   │                            Broadcaster sends event to all connected clients
   └───────────────────────────────────┘
   
Event Stream (SSE or WebSocket):
  frontend ---ws://localhost:8000/api/patients/realtime--→ backend
  frontend ←────────── event data (JSON) ─────────────── backend
```

---

## Data Flow Diagram

### Department & Bed Management
```
Frontend UI          Backend             Database
   ↓                    ↓                    ↓
View Departments ──► GET /departments ──► Fetch from JSON/DB
   ↓                    ↓                    ↓
Display Beds ◄──── List all departments ◄─────┘
   ↓
Admit Patient ──► POST /patients ────► Create record
   ↓              Update bed count      Update capacity
Display Update ◄─── Response ◄───────────────┘
```

### Patient Triage & Prediction
```
User Input           Backend              ML Model
   ↓                    ↓                    ↓
Patient Data ──► POST /patients ──► Extract features
   ↓              Assess Risk         ↓
Show Risk         Predict Queue ◄── bed_predictor.py
   ↓              Queue Position       ↓
Display           Response ──────────→ UI Update
Recommendations   ✓ Department
                  ✓ Bed Number
                  ✓ Wait Time
```

---

## Port Configuration

| Service | Port | Host | Status URL |
|---------|------|------|-----------|
| Backend | 8000 | 127.0.0.1 | http://127.0.0.1:8000/health |
| Frontend | 8080 | :: (all) | http://localhost:8080 |
| State Admin | 8081 | :: (all) | http://localhost:8081 |

---

## CORS Configuration

**Configured in**: `backend/app/main.py` (Lines 32-44)

**Allowed Origins**:
```python
allow_origins=[
    "http://localhost:5173",  # Vite default
    "http://localhost:3000",  # Alt frontend
    "http://localhost:8080",  # Frontend
    "http://localhost:8081",  # State Admin
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8080",
    "http://127.0.0.1:8081",
]
```

**Allowed Methods**: All (GET, POST, PUT, DELETE, OPTIONS, etc.)
**Allowed Headers**: All
**Credentials**: Enabled

---

## API Endpoint Categories

### Department Management
```
GET    /api/departments              List all departments
GET    /api/departments/{name}       Get specific department
POST   /api/departments              Create department (admin)
PUT    /api/departments/{name}       Update department (admin)
```

### Patient Management
```
GET    /api/patients                 List all patients
POST   /api/patients                 Admit new patient
GET    /api/patients/{id}            Get patient details
PUT    /api/patients/{id}            Update patient
DELETE /api/patients/{id}            Discharge patient
GET    /api/patients/{id}/analysis   Get patient risk analysis
```

### Analytics & Predictions
```
GET    /api/predictions/{dept}       Get bed predictions
GET    /api/admin/overview           System overview
GET    /api/admin/trends/weekly-risk Weekly risk trends
GET    /api/admin/trends/departments Department analytics
GET    /api/admin/alerts             Current alerts
```

### State Admin
```
GET    /api/state-admin/districts           All districts
GET    /api/state-admin/districts/{id}      District details
GET    /api/state-admin/districts/{id}/hospitals
GET    /api/state-admin/analytics/overview
GET    /api/state-admin/risk/summary
GET    /api/state-admin/risk/heatmap
```

### Real-time
```
GET    /api/patients/realtime        WebSocket/SSE stream
WS     ws://localhost:8000/realtime  WebSocket connection
```

---

## File Structure Reference

```
backend/
├── main.py                 ← Entry point, CORS setup
├── requirements.txt        ← Python dependencies
├── app/
│   ├── main.py            ← App initialization
│   ├── core/
│   │   ├── config.py      ← Settings
│   │   ├── security.py    ← Auth logic
│   │   └── dependencies.py
│   ├── routers/           ← API endpoints
│   ├── models/            ← Data schemas
│   ├── services/          ← Business logic
│   ├── ml/                ← ML models
│   └── realtime/          ← WebSocket management

frontend/
├── vite.config.ts         ← Port 8080
├── src/
│   ├── main.tsx           ← React entry
│   ├── App.tsx            ← Root component
│   ├── config/
│   │   └── api.ts         ← API URL & endpoints
│   ├── components/        ← UI components
│   ├── pages/             ← Page components
│   └── contexts/          ← React state

state-admin/
├── vite.config.ts         ← Port 8081 ⭐ UPDATED
├── src/
│   ├── main.tsx           ← React entry
│   ├── App.tsx            ← Root component
│   ├── config/
│   │   └── api.ts         ← API URL & endpoints ⭐ NEW
│   ├── components/        ← Dashboard components
│   ├── pages/             ← District/hospital pages
│   └── hooks/             ← Custom hooks
```

---

## Security Considerations

✅ **Implemented**:
- CORS enabled for specific origins
- HTTPS ready (configure in production)
- Authentication placeholders in `core/security.py`

🔒 **For Production**:
- Implement JWT authentication
- Use environment variables for secrets
- Enable HTTPS
- Restrict CORS origins to production domains
- Implement rate limiting

---

## Summary

✅ **Backend** connects to Frontends via HTTP REST API
✅ **CORS** configured for cross-origin requests
✅ **WebSocket** support for real-time updates
✅ **Frontend** & **State Admin** run on different ports
✅ **Both frontends** configured to connect to backend

**Next Steps**:
1. Start Backend on :8000
2. Start Frontend on :8080
3. Start State Admin on :8081
4. Access applications in browser
5. Use API Docs at http://localhost:8000/api/docs
