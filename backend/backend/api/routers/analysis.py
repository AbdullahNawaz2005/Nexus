"""Wire-compatible status endpoints for the deferred video analysis feature."""
from pathlib import PurePath
from uuid import uuid4

from fastapi import APIRouter, Request, UploadFile

from backend.core.exceptions import BackendError, NotFoundError
from backend.schemas.models import ErrorDetail, VideoAnalysisJob, VideoAnalysisJobFailed, VideoAnalysisJobQueued

router = APIRouter(prefix="/analysis-jobs", tags=["analysis"])
VIDEO_EXTENSIONS = frozenset({".mp4", ".webm", ".mov", ".ogv", ".m4v"})


@router.post("", status_code=202, response_model=VideoAnalysisJobQueued)
async def submit(video: UploadFile, request: Request):
    if not await video.read(1):
        raise BackendError("empty_file", "Uploaded file is empty", 400)
    if PurePath(video.filename or "").suffix.lower() not in VIDEO_EXTENSIONS:
        raise BackendError("unsupported_media", "Video format not supported", 415)
    job_id = uuid4().hex
    request.app.state.analysis_jobs[job_id] = VideoAnalysisJobFailed(
        id=job_id,
        error=ErrorDetail(code="analysis_unavailable", message="Video analysis is deferred"),
    )
    return VideoAnalysisJobQueued(id=job_id)


@router.get("/{job_id}", response_model=VideoAnalysisJob)
@router.post("/{job_id}/cancel", response_model=VideoAnalysisJob)
async def status(job_id: str, request: Request):
    job = request.app.state.analysis_jobs.get(job_id)
    if job is None:
        raise NotFoundError("Analysis job not found")
    return job
