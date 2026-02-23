# 🚀 Quick Start Guide - CareFlow AI

## Start All Services (3 Terminal Windows)

### Terminal 1: Backend (FastAPI)
```powershell
cd Y:\OB\Outbreak\backend
python -m venv venv  # First time only
venv\Scripts\activate
pip install -r requirements.txt  # First time only
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
✅ Backend: http://localhost:8000
📖 Docs: http://localhost:8000/api/docs

---

### Terminal 2: Frontend (Hospital Interface)
```powershell
cd Y:\OB\Outbreak\frontend
bun install  # First time only
bun run dev
```
✅ Frontend: http://localhost:8080

---

### Terminal 3: State Admin (Dashboard)
```powershell
cd Y:\OB\Outbreak\state-admin
bun install  # First time only
bun run dev
```
✅ State Admin: http://localhost:8081

---

## 🎯 Verify Everything Works

### ✓ Backend Health
```bash
curl http://127.0.0.1:8000/health
```
Expected: `{"status":"healthy"}`

### ✓ Frontend to Backend Communication
Open browser DevTools → Console → Enter:
```javascript
fetch('http://127.0.0.1:8000/api/departments').then(r => r.json()).then(d => console.log(d))
```

### ✓ Access Applications
- Hospital Frontend: http://localhost:8080
- State Admin Dashboard: http://localhost:8081
- API Documentation: http://localhost:8000/api/docs

---

## 📁 File Locations Reference

### Backend
- Main entry: [backend/app/main.py](backend/app/main.py) - CORS configured ✓
- Config: [backend/app/core/config.py](backend/app/core/config.py)
- Routes: [backend/app/routers/](backend/app/routers/)

### Frontend
- API config: [frontend/src/config/api.ts](frontend/src/config/api.ts) ✓
- Main app: [frontend/src/App.tsx](frontend/src/App.tsx)

### State Admin  
- API config: [state-admin/src/config/api.ts](state-admin/src/config/api.ts) ✓
- Main app: [state-admin/src/App.tsx](state-admin/src/App.tsx)

---

## 🔌 Connection Details

```
Frontend (8080)  ──┐
                    │─── HTTP/WebSocket ──→ Backend (8000)
State Admin (8081)─┘
```

**CORS is configured** in the backend to accept requests from:
- http://localhost:8080 (Frontend)
- http://localhost:8081 (State Admin)
- http://127.0.0.1:8080, :8081, :5173, :3000, :8000

---

## 💡 Tips

- **Hot reload**: Both React apps have hot module reloading enabled
- **Backend docs**: Check http://localhost:8000/api/docs for all endpoints
- **Environment**: Use `.env` files to override API_BASE_URL if needed
- **WebSocket**: Real-time data streams available at `/api/patients/realtime`

---

## ❌ Having Issues?

1. **Port in use?** Kill the process:
   ```powershell
   netstat -ano | findstr :8000  # Find PID
   taskkill /PID <PID> /F        # Kill process
   ```

2. **CORS errors?** Backend already configured - just ensure port 8080/8081 are correct

3. **Module not found?** Reinstall dependencies:
   ```powershell
   pip install -r backend/requirements.txt  # or
   bun install  # in frontend/state-admin
   ```

---

## 📖 Full Documentation
See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for detailed setup and troubleshooting.
