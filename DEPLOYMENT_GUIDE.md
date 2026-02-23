# CareFlow AI - Full Stack Deployment Guide

## 🚀 Overview
This is a full-stack healthcare system with:
- **Backend**: FastAPI (Python) running on `http://localhost:8000`
- **Frontend**: React + Vite running on `http://localhost:8080`
- **State Admin**: React + Vite running on `http://localhost:8081`

---

## 📋 Prerequisites
- Python 3.8+
- Node.js 16+ & npm/bun
- Windows PowerShell or Command Prompt

---

## 🏃 Quick Start

### 1️⃣ Start Backend
```powershell
cd backend
# Create virtual environment (if not exists)
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run backend
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Backend will be available at: http://localhost:8000
# API Docs: http://localhost:8000/api/docs
```

### 2️⃣ Start Frontend (Hospital Interface)
```powershell
cd frontend
# Install dependencies
bun install
# or use npm
npm install

# Run development server
bun run dev
# or
npm run dev

# Frontend will be available at: http://localhost:8080
```

### 3️⃣ Start State Admin (Dashboard)
```powershell
cd state-admin
# Install dependencies
bun install
# or use npm
npm install

# Run development server
bun run dev
# or
npm run dev

# State Admin will be available at: http://localhost:8081
```

---

## 🔌 Backend-Frontend Connection

### Architecture
```
┌─────────────────────────────────────────────┐
│         Frontend (React + Vite)             │
│       http://localhost:8080                 │
├─────────────────────────────────────────────┤
│     State Admin (React + Vite)              │
│       http://localhost:8081                 │
└──────────────┬──────────────────────────────┘
               │ API Calls via HTTP/WebSocket
               ▼
┌─────────────────────────────────────────────┐
│    Backend (FastAPI + Python)               │
│     http://localhost:8000                   │
│    - Department Management                  │
│    - Patient Triage & Queuing               │
│    - Real-time Analytics                    │
│    - ML-Driven Predictions                  │
└─────────────────────────────────────────────┘
```

### CORS Configuration
The backend is configured with CORS for:
- `http://localhost:5173` (Vite default)
- `http://localhost:3000` (Alternative)
- `http://localhost:8080` (Frontend)
- `http://localhost:8081` (State Admin)
- `http://127.0.0.1:*` (All above with IP)

### API Base URLs
**Frontend** (`frontend/src/config/api.ts`):
```typescript
export const API_BASE_URL = "http://127.0.0.1:8000";
```

**State Admin** (`state-admin/src/config/api.ts`):
```typescript
export const API_BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
```

### Environment Variables
Both frontends support `.env` files:

**frontend/.env**:
```env
VITE_API_URL=http://127.0.0.1:8000
NODE_ENV=development
```

**state-admin/.env**:
```env
VITE_API_URL=http://127.0.0.1:8000
NODE_ENV=development
```

---

## 🔗 Main API Endpoints

### Department Management
- `GET /api/departments` - List all departments
- `GET /api/departments/{name}` - Get department details

### Patient Management
- `GET /api/patients` - List patients
- `POST /api/patients` - Create patient
- `GET /api/patients/{id}` - Get patient details
- `GET /api/patients/realtime` - WebSocket real-time updates

### Predictions
- `GET /api/predictions/{department}` - Get bed predictions

### Admin/Analytics
- `GET /api/admin/overview` - Analytics overview
- `GET /api/admin/trends/weekly-risk` - Weekly risk trends
- `GET /api/admin/alerts` - Current alerts

### State Admin
- `GET /api/state-admin/districts` - List districts
- `GET /api/state-admin/analytics/overview` - Analytics
- `GET /api/state-admin/risk/heatmap` - Risk heatmap

---

## 📡 Testing Connections

### Test Backend Availability
```bash
curl http://127.0.0.1:8000/health
```

### Test From Frontend Console
```javascript
fetch('http://127.0.0.1:8000/api/departments')
  .then(r => r.json())
  .then(d => console.log(d))
```

### Check Backend Logs
Backend logs will show in the terminal where you ran `uvicorn`:
```
INFO: POST /api/patients - 201 Created
INFO: GET /api/departments - 200 OK
```

---

## ⚙️ Configuration Files

### Backend
- **main.py**: FastAPI application entry point with CORS
- **requirements.txt**: Python dependencies
- **app/core/config.py**: Configuration (currently empty, can be extended)

### Frontend
- **vite.config.ts**: Port 8080 configuration
- **src/config/api.ts**: API endpoints
- **package.json**: Dependencies & scripts

### State Admin
- **vite.config.ts**: Port 8081 configuration
- **src/config/api.ts**: API endpoints
- **package.json**: Dependencies & scripts

---

## 🐛 Troubleshooting

### Frontend can't reach backend
**Problem**: CORS errors or "Failed to fetch"

**Solution**:
1. Verify backend is running: `http://localhost:8000/health`
2. Check CORS is configured in [backend/app/main.py](backend/app/main.py)
3. Verify correct API URL in frontend config:
   - Frontend: [frontend/src/config/api.ts](frontend/src/config/api.ts)
   - State Admin: [state-admin/src/config/api.ts](state-admin/src/config/api.ts)

### Port Already in Use
**Problem**: "Address already in use"

**Solution**:
```powershell
# Find process using port
netstat -ano | findstr :8000    # Backend
netstat -ano | findstr :8080    # Frontend
netstat -ano | findstr :8081    # State Admin

# Kill process (replace PID)
taskkill /PID <PID> /F
```

### Module Not Found
**Problem**: Python "ModuleNotFoundError"

**Solution**:
```powershell
cd backend
pip install -r requirements.txt
```

### WebSocket Connection Failed
**Problem**: Real-time updates not working

**Solution**: Ensure WebSocket endpoint is available at:
```
ws://127.0.0.1:8000/api/patients/realtime
```

---

## 📦 Production Deployment

### Backend
```powershell
# Use production ASGI server
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000
```

### Frontend & State Admin
```powershell
cd frontend
bun run build
# Outputs to dist/ folder

cd ../state-admin
bun run build
# Outputs to dist/ folder
```

Update CORS origins in backend to production domains.

---

## 📚 Documentation

- **[FRONTEND_API.md](FRONTEND_API.md)** - Frontend API reference
- **[STATE_ADMIN_API.md](STATE_ADMIN_API.md)** - State Admin API reference
- **[BED_ENHANCEMENTS.md](backend/BED_ENHANCEMENTS.md)** - Bed management features
- **[Backend README](backend/README.md)** - Backend details

---

## 🎯 Summary

| Component | Port | URL | Type |
|-----------|------|-----|------|
| Backend | 8000 | http://localhost:8000 | FastAPI |
| Frontend | 8080 | http://localhost:8080 | React + Vite |
| State Admin | 8081 | http://localhost:8081 | React + Vite |

✅ **All three are connected via HTTP/CORS and ready to communicate!**
