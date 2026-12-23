from backend.core.exceptions import ConflictError
from backend.schemas.models import ComparisonRequest, ComparisonResult, ComparisonRuns
from backend.services.simulation_service import SimulationService


def compare_runs(body: ComparisonRequest, service: SimulationService) -> ComparisonResult:
    fixed, fixed_output = service.completed(body.fixed_run_id)
    adaptive, adaptive_output = service.completed(body.adaptive_run_id)
    if fixed.controller.kind != "fixed_time" or adaptive.controller.kind != "mamdani":
        raise ConflictError("run_mismatch", "Runs must be fixed-time then Mamdani")
    if (
        fixed.network_id != adaptive.network_id or fixed.demand != adaptive.demand
        or fixed.seed != adaptive.seed or fixed.duration_s != adaptive.duration_s
        or fixed.analysis_job_id != adaptive.analysis_job_id
        or fixed_output.network_hash != adaptive_output.network_hash
        or fixed_output.sumo_version != adaptive_output.sumo_version
        or fixed_output.schedule != adaptive_output.schedule
    ):
        raise ConflictError("run_mismatch", "Runs must match network, demand, seed, duration, analysis source and schedule")
    return ComparisonResult(
        runs=ComparisonRuns(fixed_run_id=body.fixed_run_id, adaptive_run_id=body.adaptive_run_id),
        network_id=fixed.network_id, demand=fixed.demand, duration_s=fixed.duration_s, seed=fixed.seed,
        fixed=fixed_output.metrics, adaptive=adaptive_output.metrics,
    )
