from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.analysis import router as analysis_router
from app.core.config import settings

app = FastAPI(
    title="CODEGRAPH API",
    description="Local-first Python code intelligence platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(analysis_router, prefix="/api/v1")

@app.get("/")
def root():
    return {"application": "CODEGRAPH", "status": "running", "version": "0.1.0"}

@app.get("/api/v1/health")
def health():
    return {
        "status": "healthy",
        "scan_root_configured": bool(settings.scan_root),
        "github_urls": True,
    }
