"""Thread-safe in-memory simulation jobs and replay pagination."""
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
import logging
from threading import Event, Lock
from uuid import uuid4

from backend.controllers.retention import RULE_SETS
from backend.core.config import settings
from backend.core.exceptions import BackendError, ConflictError, NotFoundError, ValidationError
from backend.schemas.models import (
    Direction, ErrorDetail, ReplayPage, SimulationJobCancelled, SimulationJobFailed,
    SimulationJobQueued, SimulationJobRunning, SimulationJobSucceeded, SimulationRequest,
    SimulationResult, SimulationStatus,
)
from backend.sumo.runner import RunCancelled, RunOutput, SumoStartupError, run_simulation
from backend.traffic.generator import TrafficDemandGenerator

logger = logging.getLogger(__name__)


@dataclass
class SimulationJob:
    request: SimulationRequest
    state: SimulationStatus
    stop: Event = field(default_factory=Event)
    future: Future | None = None
    output: RunOutput | None = None


class SimulationService:
    def __init__(self):
        self._lock = Lock()
        self._jobs: dict[str, SimulationJob] = {}
        self._submissions: dict[str, SimulationJobQueued] = {}
        self._workers = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sumo")
        self._closing = False

    def submit(self, request: SimulationRequest, submission_key: str | None = None) -> SimulationJobQueued:
        if request.network_id != settings.DEFAULT_NETWORK_ID:
            raise ValidationError("invalid_network", "Unknown network_id")
        if request.controller.kind == "fixed_time":
            if request.controller.plan_id != settings.DEFAULT_PLAN_ID:
                raise ValidationError("invalid_controller", "Unknown plan_id")
        elif request.controller.rule_set_id not in RULE_SETS:
            raise ValidationError("invalid_controller", "Unknown rule_set_id")
        if request.duration_s > settings.MAX_SIMULATION_DURATION_S:
            raise ValidationError("invalid_duration", "Duration must be at most 600 seconds")
        expected_arrivals = sum(request.demand.for_direction(d) * (request.duration_s / 3600)
                                for d in Direction)
        if expected_arrivals > 20_000:
            raise ValidationError("invalid_demand", "Expected arrivals must be at most 20,000 per run")
        with self._lock:
            previous = self._submissions.get(submission_key) if submission_key is not None else None
            if previous is not None:
                if self._jobs[previous.id].request != request:
                    raise ConflictError("submission_conflict", "This submission key belongs to a different request.")
                return previous
            if self._closing:
                raise BackendError("service_unavailable", "Simulation service is shutting down", 503)
            if not settings.sumo_available():
                raise BackendError("sumo_unavailable", "SUMO or netconvert is unavailable. Check SUMO_HOME and restart the backend.", 503)
            job_id = uuid4().hex
            queued = SimulationJobQueued(id=job_id)
            job = SimulationJob(request=request, state=queued)
            self._jobs[job_id] = job
            job.future = self._workers.submit(self._run, job_id, job)
            if submission_key is not None:
                self._submissions[submission_key] = queued
        return queued

    def _run(self, job_id: str, job: SimulationJob) -> None:
        with self._lock:
            if job.stop.is_set():
                job.state = SimulationJobCancelled(id=job_id)
                return
            job.state = SimulationJobRunning(id=job_id, progress=0.0)

        def record_progress(progress: float) -> None:
            with self._lock:
                if not job.stop.is_set():
                    job.state = SimulationJobRunning(id=job_id, progress=progress)

        output = None
        try:
            request = job.request
            schedule = TrafficDemandGenerator(request.demand, request.seed, request.duration_s)
            output = run_simulation(request, schedule.generate_schedule(), job.stop, record_progress)
            state = SimulationJobSucceeded(id=job_id, result=SimulationResult(
                request=request, metrics=output.metrics,
            ))
        except RunCancelled:
            state = SimulationJobCancelled(id=job_id)
        except SumoStartupError:
            logger.exception("SUMO startup failed for simulation %s", job_id)
            state = SimulationJobFailed(id=job_id, error=ErrorDetail(
                code="sumo_startup_failed",
                message="SUMO could not start. Check SUMO_HOME and the backend log, then submit a new run.",
            ))
        except Exception:
            logger.exception("Simulation %s failed", job_id)
            state = SimulationJobFailed(id=job_id, error=ErrorDetail(
                code="simulation_failed", message="SUMO simulation failed. See the backend log.",
            ))
        with self._lock:
            if job.stop.is_set():
                job.state = SimulationJobCancelled(id=job_id)
            else:
                job.state = state
                job.output = output if state.status == "succeeded" else None

    def _get(self, job_id: str) -> SimulationJob:
        try:
            return self._jobs[job_id]
        except KeyError:
            raise NotFoundError("Simulation job not found") from None

    def status(self, job_id: str) -> SimulationStatus:
        with self._lock:
            return self._get(job_id).state

    def cancel(self, job_id: str) -> SimulationStatus:
        with self._lock:
            job = self._get(job_id)
            if job.state.status not in ("queued", "running"):
                return job.state
            job.stop.set()
            future = job.future
            if future.cancel():
                job.state = SimulationJobCancelled(id=job_id)
                return job.state
        future.result()
        return self.status(job_id)

    def completed(self, job_id: str) -> tuple[SimulationRequest, RunOutput]:
        with self._lock:
            job = self._get(job_id)
            if job.output is None:
                raise ConflictError("simulation_not_ready", "Simulation has not succeeded")
            return job.request, job.output

    def replay(self, job_id: str, cursor: str | None) -> ReplayPage:
        _, output = self.completed(job_id)
        page_size = settings.PAGE_SIZE_FRAMES
        offset = 0
        if cursor is not None:
            if not (0 < len(cursor) <= 8 and cursor.isascii() and cursor.isdecimal()):
                raise ValidationError("invalid_cursor", "Replay cursor must be a frame offset")
            offset = int(cursor)
            if offset >= len(output.frames):
                raise ValidationError("invalid_cursor", "Replay cursor is outside this run")
        end = offset + page_size
        return ReplayPage(run_id=job_id, frames=output.frames[offset:end],
                          next_cursor=str(end) if end < len(output.frames) else None)

    def shutdown(self) -> None:
        with self._lock:
            self._closing = True
            for job in self._jobs.values():
                if job.state.status in ("queued", "running"):
                    job.stop.set()
                    if job.future.cancel():
                        job.state = SimulationJobCancelled(id=job.state.id)
        self._workers.shutdown(wait=True)
