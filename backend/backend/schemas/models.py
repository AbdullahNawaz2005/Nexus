"""Pydantic v2 schemas matching the frontend wire contracts exactly."""
from __future__ import annotations

from enum import Enum
from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator


# ── Enums ──────────────────────────────────────────────────────────────────

class Direction(str, Enum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"


class TurnType(str, Enum):
    LEFT = "left"
    STRAIGHT = "straight"
    RIGHT = "right"


class SignalColor(str, Enum):
    RED = "red"
    AMBER = "amber"
    GREEN = "green"


# ── Error envelope ─────────────────────────────────────────────────────────

class ErrorDetail(BaseModel):
    code: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class ApiErrorResponse(BaseModel):
    error: ErrorDetail


# ── Traffic demand ─────────────────────────────────────────────────────────

class TrafficDemand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    north: float = Field(..., ge=0.0)
    south: float = Field(..., ge=0.0)
    east: float = Field(..., ge=0.0)
    west: float = Field(..., ge=0.0)

    def for_direction(self, d: Direction) -> float:
        return getattr(self, d.value)


# ── Controller config ──────────────────────────────────────────────────────

class FixedTimeControllerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["fixed_time"]
    plan_id: str = Field(..., min_length=1)


class MamdaniControllerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["mamdani"]
    rule_set_id: str = Field(..., min_length=1)


ControllerConfig = Union[FixedTimeControllerConfig, MamdaniControllerConfig]


# ── Metrics ────────────────────────────────────────────────────────────────

class Metrics(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    mean_stopped_s: Optional[float] = Field(None, ge=0.0)
    mean_queue_vehicles: float = Field(..., ge=0.0)
    exited_vehicles: int = Field(..., ge=0)


# ── Simulation ─────────────────────────────────────────────────────────────

class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    network_id: str = Field(..., min_length=1)
    demand: TrafficDemand
    seed: int = Field(..., ge=0, le=9007199254740991)
    duration_s: float = Field(..., gt=0.0)
    controller: ControllerConfig = Field(..., discriminator="kind")
    analysis_job_id: Optional[str] = Field(..., min_length=1)


class SimulationResult(BaseModel):
    request: SimulationRequest
    metrics: Metrics


class SimulationJobQueued(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["queued"] = "queued"


class SimulationJobRunning(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["running"] = "running"
    progress: Optional[float] = Field(None, ge=0.0, le=1.0)


class SimulationJobSucceeded(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["succeeded"] = "succeeded"
    result: SimulationResult


class SimulationJobCancelled(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["cancelled"] = "cancelled"


class SimulationJobFailed(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["failed"] = "failed"
    error: ErrorDetail


SimulationStatus = Union[
    SimulationJobQueued,
    SimulationJobRunning,
    SimulationJobSucceeded,
    SimulationJobCancelled,
    SimulationJobFailed,
]


# ── Replay ─────────────────────────────────────────────────────────────────

class VehicleTrajectory(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    vehicle_id: str = Field(..., min_length=1)
    approach: Direction
    turn: TurnType
    x_m: float
    y_m: float
    heading_deg: float = Field(..., ge=0.0, lt=360.0)


class ReplayFrame(BaseModel):
    time_s: float = Field(..., ge=0.0, allow_inf_nan=False)
    signals: Dict[Direction, SignalColor]
    vehicles: List[VehicleTrajectory]

    @model_validator(mode="after")
    def check_signals(self) -> "ReplayFrame":
        if self.signals.keys() != set(Direction):
            raise ValueError("All four signal directions are required")
        return self


class ReplayPage(BaseModel):
    source: Literal["backend"] = "backend"
    run_id: str = Field(..., min_length=1)
    next_cursor: Optional[str] = None
    frames: List[ReplayFrame]


# ── Video analysis ─────────────────────────────────────────────────────────

class ApproachMeasurements(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    observed_tracks: int | None = Field(None, ge=0)
    inbound_count: int = Field(ge=0)
    peak_queued_vehicles: int = Field(ge=0)
    peak_stopped_vehicles: int = Field(ge=0)
    waiting_vehicle_seconds: float = Field(ge=0)


class TrafficMeasurementResult(BaseModel):
    valid_samples: int = Field(ge=0)
    invalid_timestamp_samples: int = Field(ge=0)
    approaches: Dict[Literal["North", "South", "East", "West"], ApproachMeasurements]
    observation_s: float | None = Field(None, ge=0, allow_inf_nan=False)


class VideoAnalysisResult(BaseModel):
    duration_s: float = Field(..., gt=0.0, allow_inf_nan=False)
    unique_vehicles: int = Field(..., ge=0)
    observed_demand: Dict[str, float] = Field(default_factory=dict)
    traffic_measurements: Optional[TrafficMeasurementResult] = None
    demand_exclusions: Dict[Direction, str] | None = None

    @model_serializer(mode="wrap")
    def serialize_result(self, handler):
        result = handler(self)
        if self.traffic_measurements is None:
            result.pop("traffic_measurements", None)
        if self.demand_exclusions is None:
            result.pop("demand_exclusions", None)
        return result


class VideoAnalysisJobQueued(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["queued"] = "queued"


class VideoAnalysisJobRunning(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["running"] = "running"
    progress: Optional[float] = Field(None, ge=0.0, le=1.0)


class VideoAnalysisJobSucceeded(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["succeeded"] = "succeeded"
    result: VideoAnalysisResult


class VideoAnalysisJobCancelled(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["cancelled"] = "cancelled"


class VideoAnalysisJobFailed(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)
    status: Literal["failed"] = "failed"
    error: ErrorDetail


VideoAnalysisJob = Union[
    VideoAnalysisJobQueued,
    VideoAnalysisJobRunning,
    VideoAnalysisJobSucceeded,
    VideoAnalysisJobCancelled,
    VideoAnalysisJobFailed,
]


# ── Comparison ─────────────────────────────────────────────────────────────

class ComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixed_run_id: str = Field(..., min_length=1)
    adaptive_run_id: str = Field(..., min_length=1)

    @model_validator(mode="after")
    def check_distinct(self) -> "ComparisonRequest":
        if self.fixed_run_id == self.adaptive_run_id:
            raise ValueError("Two different runs are required")
        return self


class ComparisonRuns(BaseModel):
    fixed_run_id: str = Field(..., min_length=1)
    adaptive_run_id: str = Field(..., min_length=1)


class ComparisonResult(BaseModel):
    source: Literal["backend"] = "backend"
    runs: ComparisonRuns
    network_id: str = Field(..., min_length=1)
    demand: TrafficDemand
    duration_s: float = Field(..., gt=0.0)
    seed: int = Field(..., ge=0)
    fixed: Metrics
    adaptive: Metrics
