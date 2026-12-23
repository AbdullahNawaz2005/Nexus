"""Admit only evidenced arrival rates from a calibrated video report."""

import math

from backend.core.exceptions import BackendError
from backend.schemas.models import Direction, SimulationRequest, TrafficMeasurementResult

MIN_OBSERVATION_S = 10
MIN_COVERAGE_RATIO = 0.9
MAX_FALLBACK_SAMPLE_FRACTION = 0.05
MIN_APPROACH_CROSSINGS = 2


def assess_demand(duration_s: float, measurements: TrafficMeasurementResult):
    """Return rates and a reason for each omitted direction."""
    seconds = measurements.observation_s
    total_samples = measurements.valid_samples + measurements.invalid_timestamp_samples
    if seconds is None:
        unsuitable = "Reanalyze this clip to measure usable timestamp coverage."
    elif seconds < MIN_OBSERVATION_S:
        unsuitable = "The clip has less than 10 seconds of usable observations."
    elif (
        seconds > duration_s + 1e-6
        or seconds < duration_s * MIN_COVERAGE_RATIO
        or seconds > max(0, measurements.valid_samples - 1) + 1e-6
        or total_samples == 0
        or measurements.invalid_timestamp_samples / total_samples > MAX_FALLBACK_SAMPLE_FRACTION
    ):
        unsuitable = "Timestamp coverage is too incomplete to estimate an arrival rate."
    else:
        unsuitable = None

    rates, exclusions = {}, {}
    for direction in Direction:
        approach = measurements.approaches.get(direction.value.title())
        if unsuitable:
            exclusions[direction] = unsuitable
        elif approach is None:
            exclusions[direction] = "No calibrated observation for this approach."
        elif not approach.observed_tracks:
            exclusions[direction] = "No vehicle tracks were observed in this approach."
        elif approach.inbound_count > approach.observed_tracks:
            exclusions[direction] = "Crossing and track totals are inconsistent."
        elif approach.inbound_count < MIN_APPROACH_CROSSINGS:
            exclusions[direction] = "Fewer than two confirmed inbound crossings."
        else:
            rates[direction] = round(approach.inbound_count * 3600 / seconds, 2)
    return rates, exclusions


def validate_video_demand(request: SimulationRequest, result):
    if result.traffic_measurements is None:
        raise BackendError(
            "uncalibrated_analysis", "The video analysis has no calibrated measurements.", 409,
        )
    rates, _ = assess_demand(result.duration_s, result.traffic_measurements)
    if not rates:
        raise BackendError(
            "insufficient_video_demand",
            "The video has no approach with enough reliable inbound observations. Use manual demand or analyze another clip.",
            409,
        )
    for direction, rate in rates.items():
        if not math.isclose(request.demand.for_direction(direction), rate, rel_tol=0.0, abs_tol=1e-9):
            raise BackendError(
                "video_demand_mismatch",
                f"{direction.value.title()} demand differs from the analyzed rate. Reload the video scenario or select a manual traffic source.",
                422,
            )
