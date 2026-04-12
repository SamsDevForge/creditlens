"""
CreditLens — FastAPI Backend
Entry point
"""
import os
import sys
from pathlib import Path

# Add backend directory to path to support 'uvicorn backend.main:app' from root
backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from routes.upload import router as upload_router
from routes.analysis import router as analysis_router
from routes.benchmark import router as benchmark_router
from routes.fraud_detection import router as fraud_router
from routes.financial_analyzer import router as financial_analyzer_router

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

app = FastAPI(
    title="CreditLens API",
    description="AI-powered corporate credit intelligence platform",
    version="1.0.0",
)

# Allow frontend (any origin in dev; lock down in prod)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router,              prefix="/api")
app.include_router(analysis_router,            prefix="/api")
app.include_router(benchmark_router,           prefix="/api")
app.include_router(fraud_router,               prefix="/api")
app.include_router(financial_analyzer_router,  prefix="/api")

@app.get("/health")
def health():
    return {"status": "ok"}

# Serve frontend static files securely under /static
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Serve main single-page app at root
@app.get("/")
def serve_root():
    return FileResponse(str(FRONTEND_DIR / "index.html"))

# Catch-all route to support frontend-side routing or refreshes without 404
@app.get("/{full_path:path}")
def serve_catchall(full_path: str):
    return FileResponse(str(FRONTEND_DIR / "index.html"))
