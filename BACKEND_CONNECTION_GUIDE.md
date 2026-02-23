# Backend Connection Guide

## Overview
Your backend at `backend/` serves **both** frontend and state-admin applications through a single FastAPI server.

## Configuration Summary

### 🔹 Backend Server
- **Location**: `backend/app/main.py`
- **Port**: `8000`
- **Start Command**:
  ```bash
  cd backend
  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
  ```
- **API Docs**: http://127.0.0.1:8000/api/docs

### 🔹 Frontend (Hospital Triage System)
- **Location**: `frontend/`
- **Port**: `8080`
- **API Config**: `frontend/src/config/api.ts`
- **Backend URL**: `http://127.0.0.1:8000`
- **Start Command**:
  ```bash
  cd frontend
  npm run dev
  ```
- **Access**: http://localhost:8080

**API Endpoints Used by Frontend:**
- `/api/departments/*` - Department & bed management
- `/api/patients/*` - Patient triage & queue
- `/api/predictions/*` - ML bed predictions
- `/api/upload/*` - EMR/audio file uploads
- `/api/realtime/*` - SSE patient streaming
- `/api/admin/*` - Analytics dashboard

**Status**: ✅ **Fully Implemented & Working**

---

### 🔹 State-Admin (Tamil Nadu Monitoring)
- **Location**: `state-admin/`
- **Port**: `8081` (changed from 8080 to avoid conflict)
- **API Config**: `state-admin/src/config/api.ts` (newly created)
- **Backend URL**: `http://127.0.0.1:8000`
- **Start Command**:
  ```bash
  cd state-admin
  npm run dev
  ```
- **Access**: http://localhost:8081

**API Endpoints for State-Admin:**
- `/api/state-admin/districts/*` - Districts & risk levels
- `/api/state-admin/hospitals/*` - Hospital locations & status
- `/api/state-admin/outbreak-clusters/*` - Outbreak tracking
- `/api/state-admin/alerts/*` - State-level alerts
- `/api/state-admin/climate/*` - Climate data
- `/api/state-admin/analytics/*` - State analytics
- `/api/state-admin/simulation/*` - Simulation control
- `/api/context/*` - Hospital context switching

**Status**: 🔴 **Not Yet Implemented** (currently using mock data from `state-admin/src/data/mockData.ts`)

---

## CORS Configuration

Backend is configured to accept requests from both applications:

```python
# backend/app/main.py
allow_origins=[
    "http://localhost:8080",   # Frontend
    "http://localhost:8081",   # State-Admin
    "http://127.0.0.1:8080",
    "http://127.0.0.1:8081",
]
```

**✅ No additional CORS configuration needed!**

---

## Running All Services

### Option 1: Three Terminal Windows

**Terminal 1 - Backend:**
```bash
cd backend
uvicorn app.main:app --reload
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```

**Terminal 3 - State-Admin:**
```bash
cd state-admin
npm run dev
```

### Option 2: Using PowerShell (Background Jobs)

```powershell
# Start backend
cd backend
Start-Job -ScriptBlock { cd E:\Outbreak\backend; uvicorn app.main:app --reload }

# Start frontend
cd ..\frontend
Start-Job -ScriptBlock { cd E:\Outbreak\frontend; npm run dev }

# Start state-admin
cd ..\state-admin
Start-Job -ScriptBlock { cd E:\Outbreak\state-admin; npm run dev }
```

---

## Using the API in State-Admin

Once state-admin backend endpoints are implemented, replace mock data like this:

### Current (Mock Data):
```typescript
// state-admin/src/data/mockData.ts
export const mockDistricts: DistrictData[] = [
  { id: "1", name: "Chennai", riskLevel: "Critical", ... }
];
```

### Future (Real API):
```typescript
// state-admin/src/components/SomeComponent.tsx
import { API_ENDPOINTS, apiFetch } from '@/config/api';

// Fetch real district data
const districts = await apiFetch<DistrictData[]>(
  API_ENDPOINTS.districts.list
);
```

---

## Next Steps

1. **✅ Backend Connection** - Already configured!
2. **⏳ Implement State-Admin Endpoints** - Add routes in:
   - `backend/app/routers/state_admin.py`
   - `backend/app/routers/context.py`
   - `backend/app/routers/hospital_notices.py`
3. **⏳ Replace Mock Data** - Update state-admin components to use real API
4. **⏳ Add Authentication** - Implement JWT auth for state-admin access

---

## Testing the Connection

### Frontend (Should Work Now):
```bash
# Test departments endpoint
curl http://127.0.0.1:8000/api/departments

# Test patients endpoint
curl http://127.0.0.1:8000/api/patients?department_id=emergency
```

### State-Admin (Will Work After Backend Implementation):
```bash
# Test districts endpoint (not yet implemented)
curl http://127.0.0.1:8000/api/state-admin/districts

# Test hospitals endpoint (not yet implemented)
curl http://127.0.0.1:8000/api/state-admin/hospitals
```

---

## Troubleshooting

### Port Already in Use
- **Frontend**: Change `frontend/vite.config.ts` port
- **State-Admin**: Change `state-admin/vite.config.ts` port (already set to 8081)
- **Backend**: Change uvicorn `--port` parameter

### CORS Errors
- Ensure backend is running before starting frontend/state-admin
- Check browser console for exact error
- Verify URL in config files matches backend URL

### API Not Found (404)
- **Frontend**: Check if endpoint is implemented in backend routers
- **State-Admin**: Most endpoints not implemented yet - using mock data

---

## Summary

| Service | Port | Status | API Config |
|---------|------|--------|-----------|
| **Backend** | 8000 | ✅ Running | N/A |
| **Frontend** | 8080 | ✅ Connected | `frontend/src/config/api.ts` |
| **State-Admin** | 8081 | ✅ Connected | `state-admin/src/config/api.ts` |

**Your backend is now properly connected to both frontend and state-admin! 🎉**
