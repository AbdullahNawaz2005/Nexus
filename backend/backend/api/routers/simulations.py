from typing import Annotated

from fastapi import APIRouter, Header, Request

from backend.core.exceptions import BackendError
from backend.schemas.models import ReplayPage, SimulationJobQueued, SimulationRequest, SimulationStatus
from backend.services.video_demand import validate_video_demand

router = APIRouter(prefix="/simulations", tags=["simulations"])


@router.post("", status_code=202, response_model=SimulationJobQueued)
def submit(
    body: SimulationRequest,
    request: Request,
    idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
):
    if body.analysis_job_id is not None:
        analysis_job = request.app.state.analysis_jobs.get(body.analysis_job_id)
        if analysis_job is None:
            raise BackendError("analysis_job_not_found", "Analysis job not found", 404)
        if analysis_job.status != "succeeded":
            raise BackendError("analysis_not_ready", "Analysis job has not succeeded", 409)
        validate_video_demand(body, analysis_job.result)
    return request.app.state.simulations.submit(body, idempotency_key)


@router.get("/{job_id}", response_model=SimulationStatus)
def status(job_id: str, request: Request):
    return request.app.state.simulations.status(job_id)


@router.post("/{job_id}/cancel", response_model=SimulationStatus)
def cancel(job_id: str, request: Request):
    return request.app.state.simulations.cancel(job_id)


@router.get("/{job_id}/replay", response_model=ReplayPage)
def replay(job_id: str, request: Request, cursor: str | None = None):
    return request.app.state.simulations.replay(job_id, cursor)
