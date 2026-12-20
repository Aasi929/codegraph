from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.services.analyzer import analyze_repository, get_impact
from app.core.config import settings

router = APIRouter()

class AnalyzeRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2000)

@router.post("/analyze")
def analyze(request: AnalyzeRequest):
    try:
        return analyze_repository(
            request.path,
            settings.scan_root,
            settings.max_files,
            settings.max_file_bytes,
            settings.clone_root,
            settings.clone_timeout,
        )
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/impact/{node_id:path}")
def impact(node_id: str):
    try:
        return get_impact(node_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Run an analysis and select a valid module first.") from exc
