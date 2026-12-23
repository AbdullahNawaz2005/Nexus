from typing import Literal

from fastapi import APIRouter, Form, Request, UploadFile
from fastapi.responses import FileResponse
from backend.core.exceptions import BackendError, NotFoundError
from backend.vision.calibration import parse_calibration
from backend.schemas.models import VideoAnalysisJob, VideoAnalysisJobQueued

router = APIRouter(prefix="/analysis-jobs", tags=["analysis"])


@router.post("", status_code=202, response_model=VideoAnalysisJobQueued)
def submit(
    video: UploadFile,
    request: Request,
    calibration: str | None = Form(None),
    output_height: Literal["720", "original"] | None = Form(None),
):
    data = validated(calibration) if calibration is not None else None
    return request.app.state.analysis_jobs.submit(video, data, output_height)


def validated(calibration):
    try:
        return parse_calibration(calibration)
    except ValueError as exc:
        raise BackendError("invalid_calibration", str(exc), 422) from exc


@router.post("/calibration/validate")
def validate(calibration: str = Form()):
    validated(calibration)
    return {"valid": True}


@router.get("/{job_id}", response_model=VideoAnalysisJob)
def status(job_id: str, request: Request):
    job = request.app.state.analysis_jobs.get(job_id)
    if job is None:
        raise NotFoundError("Analysis job not found")
    return job


@router.post("/{job_id}/cancel", response_model=VideoAnalysisJob)
def cancel(job_id: str, request: Request):
    return request.app.state.analysis_jobs.cancel(job_id)


@router.get("/{job_id}/artifacts/{name}")
def artifact(job_id: str, name: str, request: Request, inline: bool = False):
    service = request.app.state.analysis_jobs
    job = service.get(job_id)
    if (
        job is None
        or job.status != "succeeded"
        or name not in {"analysis.json", "frames.jsonl", "annotated.mp4", "calibration.json"}
    ):
        raise NotFoundError("Analysis artifact unavailable")
    path = service.root / job_id / "result" / name
    if not path.is_file():
        raise NotFoundError("Analysis artifact unavailable")
    return FileResponse(path, filename=name, content_disposition_type="inline" if inline else "attachment")
