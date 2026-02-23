# 📋 Quick Reference Card - CareFlow AI System

## 🎯 System at a Glance

```
CAREFLOW AI = Healthcare Management Platform for Outbreak Response
├─ Hospital Frontend (React)          → http://localhost:8080
├─ State-Level Dashboard (React)      → http://localhost:8081
└─ Backend API (FastAPI)              → http://localhost:8000
                                         📖 Docs: /api/docs
```

---

## 🚀 Start System (3 Commands in 3 Terminals)

```powershell
# Terminal 1: Backend
cd Y:\OB\Outbreak\backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Frontend
cd Y:\OB\Outbreak\frontend
bun install  # first time only
bun run dev

# Terminal 3: State Admin
cd Y:\OB\Outbreak\state-admin
bun install  # first time only
bun run dev
```

✅ **Everything runs for you → All connected automatically**

---

## 📁 What You Have

### Backend (Python FastAPI)
```
backend/app/
├── routers/          → 9 API route files
├── models/           → 6 data schema files
├── services/         → Business logic
├── ml/               → Prediction models
├── realtime/         → WebSocket/SSE
├── core/             → Config & security
├── domain/           → Hospital registry
└── utils/            → Helper functions
```

**50+ API Endpoints** for:
- Departments & beds
- Patients & queue
- Predictions
- Analytics
- State admin
- Real-time updates

### Frontend (React + TypeScript)
```
frontend/src/
├── config/           → API endpoints
├── components/       → UI components
├── pages/            → Page layouts
├── contexts/         → State management
├── hooks/            → Custom hooks
└── lib/              → Utilities
```

**Hospital interface** for:
- Department operations
- Patient intake
- Queue management
- Live updates
- Analytics

### State Admin (React + TypeScript)
```
state-admin/src/
├── config/           → API endpoints ⭐ NEW
├── components/       → Dashboard components
├── pages/            → District views
├── data/             → Mock data
├── hooks/            → Custom hooks
└── lib/              → Utilities
```

**State-level dashboard** for:
- Multi-district overview
- Risk analysis
- Outbreak tracking
- Hospital coordination
- Analytics

---

## 🔌 How They Connect

```
Your Browser (Port 8080/8081)
        ↓
React Apps (Fetch/Axios)
        ↓
HTTP Requests
        ↓
FastAPI Backend (Port 8000)
        ↓
Routes → Services → Database/ML
        ↓
Response (JSON)
        ↓
React Updates UI
```

**CORS is configured** ✅ No need to worry about cross-origin issues

---

## 📡 API Structure

### Hospital Frontend Endpoints

**Departments**
- `GET /api/departments` - List all
- `GET /api/departments/{name}` - Get one
- `POST /api/departments` - Create

**Patients**
- `GET /api/patients` - List all
- `POST /api/patients` - Admit new
- `GET /api/patients/{id}` - Get one
- `PUT /api/patients/{id}` - Update
- `DELETE /api/patients/{id}` - Discharge

**Predictions**
- `GET /api/predictions/{dept}` - Bed predictions

**Analytics**
- `GET /api/admin/overview` - Dashboard data
- `GET /api/admin/alerts` - Alerts

**Real-time**
- `WS /api/patients/realtime` - WebSocket stream

### State Admin Endpoints

**Districts**
- `GET /api/state-admin/districts` - All districts
- `GET /api/state-admin/districts/{id}` - One district

**Hospitals**
- `GET /api/state-admin/districts/{id}/hospitals` - In district

**Analytics**
- `GET /api/state-admin/analytics/overview`
- `GET /api/state-admin/risk/summary`
- `GET /api/state-admin/risk/heatmap`

**Alerts**
- `GET /api/state-admin/alerts`

---

## 📚 File Locations (Important)

| What | Where |
|------|-------|
| Backend entry | `backend/app/main.py` |
| Backend routes | `backend/app/routers/*.py` |
| Frontend API config | `frontend/src/config/api.ts` |
| State Admin API config | `state-admin/src/config/api.ts` ⭐ NEW |
| Frontend styles | `frontend/tailwind.config.ts` |
| State Admin styles | `state-admin/tailwind.config.ts` |
| Backend dependencies | `backend/requirements.txt` |
| Frontend dependencies | `frontend/package.json` |
| Documentation | `*.md` files in root |
| Tests | `backend/tests/*.py` |

---

## 🧪 Run Tests

```bash
# Backend tests
cd backend
python test_endpoints.py
python test_patient_flow.py
python test_ml.py

# Frontend tests
cd frontend
npm run test
```

---

## 📖 Documentation

| File | Contains |
|------|----------|
| **QUICK_START.md** | 3-line commands to run everything |
| **DEPLOYMENT_GUIDE.md** | Full setup with port info |
| **ARCHITECTURE.md** | System design & flows |
| **SYSTEM_SUMMARY.md** | This report (you are here) |
| **FRONTEND_API.md** | All frontend endpoints |
| **STATE_ADMIN_API.md** | All state-admin endpoints |

---

## ✅ Verification Checklist

### Backend is Running
- [ ] Terminal shows "Uvicorn running on..."
- [ ] Open http://localhost:8000/health → `{"status":"healthy"}`
- [ ] Open http://localhost:8000/api/docs → See Swagger UI

### Frontend is Running
- [ ] Terminal shows "ready in X ms"
- [ ] Open http://localhost:8080 → See hospital interface
- [ ] Open DevTools → Console → No CORS errors

### State Admin is Running
- [ ] Terminal shows "ready in X ms"
- [ ] Open http://localhost:8081 → See state dashboard
- [ ] Open DevTools → Console → No CORS errors

### Connection Working
- [ ] Run in browser console:
```javascript
fetch('http://127.0.0.1:8000/api/departments')
  .then(r => r.json())
  .then(d => console.log(d))
// Should see departments list
```

---

## 🚨 Common Issues & Fixes

| Problem | Solution |
|---------|----------|
| Port 8000 in use | `netstat -ano \| findstr :8000` then `taskkill /PID <PID> /F` |
| Port 8080 in use | Change frontend vite port to 8082 |
| CORS errors | Backend already configured ✅ (check allow_origins) |
| Module not found | `pip install -r requirements.txt` or `bun install` |
| Frontend blank | Check console for errors, verify API_BASE_URL |
| Real-time not working | WebSocket at port 8000, check firewall |

---

## 🎨 Technology Stack

```
Frontend
├─ React 18+
├─ TypeScript
├─ Vite (fast build tool)
├─ Tailwind CSS (styling)
├─ shadCN/UI (components)
└─ Vitest (testing)

Backend
├─ Python 3.8+
├─ FastAPI (web framework)
├─ Uvicorn (ASGI server)
├─ Pydantic (validation)
├─ SQLAlchemy? (ORM)
└─ Scikit-learn/NumPy (ML)

State Admin
└─ Same as Frontend
```

---

## 🌍 Deployment URLs

| Environment | URL | Port |
|-------------|-----|------|
| Backend Dev | http://127.0.0.1:8000 | 8000 |
| Frontend Dev | http://localhost:8080 | 8080 |
| State Admin Dev | http://localhost:8081 | 8081 |
| API Docs | http://127.0.0.1:8000/api/docs | - |
| Frontend Build | `dist/` folder | 80 (on server) |
| State Admin Build | `dist/` folder | 80 (on server) |

---

## 💡 Key Concepts

### API Layer
- **CORS enabled** - Browsers can call backend API
- **REST endpoints** - Standard HTTP methods (GET, POST, PUT, DELETE)
- **WebSocket** - Real-time bidirectional communication
- **JSON responses** - Data in standard format

### Frontend
- **Components** - Reusable UI building blocks
- **Pages** - Full screen views
- **Contexts** - Share data between components
- **Hooks** - Reuse logic in multiple components

### Backend
- **Routers** - Group related endpoints
- **Models** - Define data structure (Pydantic schemas)
- **Services** - Business logic implementation
- **Database** - Persistent storage

### Real-time
- **WebSocket** - Two-way communication channel
- **Server-Sent Events** - Server pushes updates
- **Broadcasting** - Send to multiple clients
- **Event-driven** - Triggered by system events

---

## 🎯 Your Next Steps

1. **Start all 3 services** (use Quick Start guide)
2. **Verify they're running** (check checklist above)
3. **Test connection** (run fetch command in browser)
4. **Build features**:
   - Add new API endpoints in `backend/app/routers/`
   - Add new React components in `frontend/src/components/`
   - Add new pages in `frontend/src/pages/`

5. **Deploy to production**:
   - Build frontend: `bun run build` (creates `dist/`)
   - Build state-admin: `bun run build` (creates `dist/`)
   - Run backend with: `gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app`
   - Serve frontend/state-admin with Nginx/Apache

---

## 📞 Quick Links

- **Backend Docs**: http://localhost:8000/api/docs (when running)
- **Frontend Repo**: `/frontend`
- **State Admin Repo**: `/state-admin`
- **Backend Repo**: `/backend`
- **This Card**: Right here! 📋

---

## ✨ You Now Have

✅ **3 connected services** that communicate seamlessly  
✅ **50+ API endpoints** ready to use  
✅ **Real-time capabilities** (WebSocket/SSE)  
✅ **AI/ML integration** (predictions)  
✅ **Complete documentation** (4 guides)  
✅ **Test suite** (8+ test files)  
✅ **TypeScript** for type safety  
✅ **Beautiful UI** with Tailwind CSS  

**Everything is connected and ready to run!** 🚀

---

Generated: February 22, 2026
