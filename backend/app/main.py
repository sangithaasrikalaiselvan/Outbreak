"""
CareFlow AI Backend - FastAPI Application Entry Point.

A sophisticated healthcare triage system API providing:
- Department management with real-time bed availability
- Patient queue management with AI-driven risk assessment
- RESTful endpoints aligned with frontend data expectations
- Supabase synthetic disease generator (background task)
- District-level outbreak summary endpoint
"""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
# Load .env from the backend/ root regardless of where uvicorn is invoked from
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.routers.departments import departments_router
from app.routers.predictions import predictions_router
from app.routers.patients import router as patients_router
from app.routers.realtime import router as realtime_router
from app.routers.upload import router as upload_router
from app.routers.admin import router as admin_router
from app.routers.state_admin import router as state_admin_router
from app.routers.hospital_notices import router as hospital_notices_router
from app.routers.district_summary import router as district_summary_router
from app.services.disease_generator import synthetic_generator_loop
from app.services.auto_intelligence import auto_intelligence_loop
from app.storage.in_memory_epi_repo import InMemoryEpiRepository
from app.routers.state_admin import set_repository


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start background tasks on startup; cancel on shutdown."""
    # Wire the real patient store into the aggregation pipeline
    set_repository(InMemoryEpiRepository())

    task_disease = asyncio.create_task(synthetic_generator_loop())
    task_intel   = asyncio.create_task(auto_intelligence_loop())
    try:
        yield
    finally:
        for task in (task_disease, task_intel):
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

# Initialize FastAPI application
app = FastAPI(
    title="CareFlow AI API",
    description="Healthcare Triage System Backend",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# CORS middleware configuration for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev server
        "http://localhost:3000",  # State-admin / alternative frontend
        "http://localhost:8080",  # Frontend dev server
        "http://localhost:8081",  # Vite fallback port
        "http://localhost:5174",  # State-admin Vite port
        "http://localhost:5175",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8080",
        "http://127.0.0.1:8081",
        "http://127.0.0.1:5174",
        "http://localhost:8082",   # Hospital frontend fallback port
        "http://127.0.0.1:8082",
        "http://localhost:8083",   # State-admin fallback port
        "http://127.0.0.1:8083",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(departments_router)
app.include_router(predictions_router)
app.include_router(patients_router)
app.include_router(realtime_router)
app.include_router(upload_router)
app.include_router(admin_router)
app.include_router(district_summary_router)

# State Admin & Intelligence Layer (Tharun)
app.include_router(state_admin_router)
app.include_router(hospital_notices_router)

# Wire real ML predict function — lazy-loads .pkl on first prediction call;
# never runs automatically, only executes when POST /api/state-admin/run-predictions is called.
from app.services.outbreak_predict import predict_outbreak_with_model  # noqa: E402
from app.routers.state_admin import set_predict_fn                      # noqa: E402
set_predict_fn(predict_outbreak_with_model)


@app.get("/showcase", include_in_schema=False)
async def showcase():
    """Serve the standalone end-to-end showcase page."""
    return FileResponse(Path(__file__).resolve().parent.parent.parent / "showcase.html")


@app.get("/")
async def root():
    """Root endpoint returning API information."""
    return {
        "name": "CareFlow AI API",
        "version": "1.0.0",
        "status": "operational",
        "docs": "/api/docs",
    }


@app.get("/api/health")
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
