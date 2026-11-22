# TRAFFIC.AI — API Compatibility Audit & Wire Specifications

**Document Version:** 1.0.0  
**Target Audience:** FastAPI Backend Engineering Agent (Claude Opus 4.6), QA Engineers  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Source Files Analyzed:** `Ai Project/docs/API_CONTRACT.md`, `Ai Project/docs/api-schemas.json`, `Ai Project/src/api/contracts.ts`, `Ai Project/src/api/client.ts`, `Ai Project/tests/api.test.mjs`  

---

## 1. Overview of Proposed Traffic API v1

The backend must implement **Proposed Traffic API v1** at base URL `/api/v1`. The API is asynchronous, job-oriented, and provides endpoints for video analysis, simulation execution, cursor-paginated replay retrieval, and matched controller comparison.

All communication is strictly JSON, except the initial video upload which uses `multipart/form-data`.

---

## 2. Exhaustive Endpoint Specifications

### 2.1 Video Analysis Jobs

#### 1. `POST /api/v1/analysis-jobs`
- **Method:** `POST`
- **Content-Type:** `multipart/form-data`
- **Form Field:** `video` (Binary File, non-empty, supported formats: `.mp4`, `.webm`, `.mov`, `.ogv`, `.m4v`)
- **Status Code on Success:** `202 Accepted`
- **Success Response:** `VideoAnalysisJob` (initial state `{"source":"backend", "id":"...", "status":"queued"}`)
- **Error Responses:**
  - `400 Bad Request` (`{"error": {"code": "empty_file", "message": "Uploaded file is empty"}}`)
  - `415 Unsupported Media Type` (`{"error": {"code": "unsupported_media", "message": "Video format not supported"}}`)

#### 2. `GET /api/v1/analysis-jobs/{id}`
- **Method:** `GET`
- **Path Parameter:** `id` (string, URL-encoded)
- **Status Code on Success:** `200 OK`
- **Success Response:** `VideoAnalysisJob` (one of `queued`, `running`, `succeeded`, `cancelled`, `failed`)
- **Error Responses:**
  - `404 Not Found` (`{"error": {"code": "not_found", "message": "Analysis job not found"}}`)

#### 3. `POST /api/v1/analysis-jobs/{id}/cancel`
- **Method:** `POST`
- **Path Parameter:** `id` (string, URL-encoded)
- **Request Body:** Empty
- **Status Code on Success:** `200 OK`
- **Success Response:** `VideoAnalysisJob` (authoritative state, transitioning to `cancelled` if active, or current terminal state)
- **Error Responses:**
  - `404 Not Found` (`{"error": {"code": "not_found", "message": "Analysis job not found"}}`)

---

### 2.2 Simulations

#### 4. `POST /api/v1/simulations`
- **Method:** `POST`
- **Content-Type:** `application/json`
- **Request Body:** `SimulationRequest`
  ```json
  {
    "network_id": "junction-v1",
    "demand": {
      "north": 300.0,
      "south": 300.0,
      "east": 300.0,
      "west": 300.0
    },
    "seed": 42,
    "duration_s": 120.0,
    "controller": {
      "kind": "fixed_time",
      "plan_id": "plan-v1"
    },
    "analysis_job_id": null
  }
  ```
  *(Or with controller kind `"mamdani"` and `"rule_set_id": "ruleset-v1"`)*
- **Status Code on Success:** `202 Accepted`
- **Success Response:** `SimulationStatus` (`{"source":"backend", "id":"...", "status":"queued"}`)
- **Error Responses:**
  - `422 Unprocessable Entity` (`{"error": {"code": "invalid_demand", "message": "Demand values must be non-negative"}}`)
  - `404 Not Found` (`{"error": {"code": "analysis_job_not_found", "message": "Specified analysis_job_id does not exist"}}`)

#### 5. `GET /api/v1/simulations/{id}`
- **Method:** `GET`
- **Path Parameter:** `id` (string, URL-encoded)
- **Status Code on Success:** `200 OK`
- **Success Response:** `SimulationStatus`
  - While running: `{"source":"backend", "id":"...", "status":"running", "progress": 0.45}`
  - When succeeded:
    ```json
    {
      "source": "backend",
      "id": "sim-123",
      "status": "succeeded",
      "result": {
        "request": { ... },
        "metrics": {
          "mean_stopped_s": 4.12,
          "mean_queue_vehicles": 1.45,
          "exited_vehicles": 38
        }
      }
    }
    ```
- **Error Responses:**
  - `404 Not Found` (`{"error": {"code": "not_found", "message": "Simulation not found"}}`)

#### 6. `POST /api/v1/simulations/{id}/cancel`
- **Method:** `POST`
- **Path Parameter:** `id` (string, URL-encoded)
- **Request Body:** Empty
- **Status Code on Success:** `200 OK`
- **Success Response:** `SimulationStatus` (authoritative state, `cancelled` if active, or previous terminal state)
- **Error Responses:**
  - `404 Not Found` (`{"error": {"code": "not_found", "message": "Simulation not found"}}`)

#### 7. `GET /api/v1/simulations/{id}/replay`
- **Method:** `GET`
- **Path Parameter:** `id` (string, URL-encoded)
- **Query Parameter:** `cursor` (string, optional, omitted for page 1)
- **Status Code on Success:** `200 OK`
- **Success Response:** `ReplayPage`
  ```json
  {
    "source": "backend",
    "run_id": "sim-123",
    "next_cursor": "100",
    "frames": [
      {
        "time_s": 0.0,
        "signals": {
          "north": "green",
          "south": "red",
          "east": "red",
          "west": "red"
        },
        "vehicles": [
          {
            "vehicle_id": "veh_0",
            "approach": "north",
            "turn": "straight",
            "x_m": -1.75,
            "y_m": 45.2,
            "heading_deg": 180.0
          }
        ]
      }
    ]
  }
  ```
  *(Note: `next_cursor` is `null` on the final page)*
- **Error Responses:**
  - `404 Not Found` (`{"error": {"code": "not_found", "message": "Simulation not found"}}`)
  - `409 Conflict` (`{"error": {"code": "simulation_not_ready", "message": "Replay is only available after simulation succeeds"}}`)

---

### 2.3 Matched Comparisons

#### 8. `POST /api/v1/comparisons`
- **Method:** `POST`
- **Content-Type:** `application/json`
- **Request Body:** `ComparisonRequest`
  ```json
  {
    "fixed_run_id": "sim-fixed-42",
    "adaptive_run_id": "sim-fuzzy-42"
  }
  ```
- **Validation Rules:**
  - `fixed_run_id` must NOT equal `adaptive_run_id`.
  - Both runs must exist and have status `succeeded`.
  - `fixed_run_id` must have controller `kind == "fixed_time"`.
  - `adaptive_run_id` must have controller `kind == "mamdani"`.
  - Both runs must have **identical**:
    - `network_id`
    - `duration_s`
    - `seed`
    - `demand` (all 4 directional values exactly equal)
- **Status Code on Success:** `200 OK`
- **Success Response:** `ComparisonResult`
  ```json
  {
    "source": "backend",
    "runs": {
      "fixed_run_id": "sim-fixed-42",
      "adaptive_run_id": "sim-fuzzy-42"
    },
    "network_id": "junction-v1",
    "demand": {
      "north": 300.0,
      "south": 300.0,
      "east": 300.0,
      "west": 300.0
    },
    "duration_s": 120.0,
    "seed": 42,
    "fixed": {
      "mean_stopped_s": 5.4,
      "mean_queue_vehicles": 1.8,
      "exited_vehicles": 35
    },
    "adaptive": {
      "mean_stopped_s": 3.8,
      "mean_queue_vehicles": 1.2,
      "exited_vehicles": 39
    }
  }
  ```
- **Error Responses:**
  - `404 Not Found` (`{"error": {"code": "not_found", "message": "One or both simulation runs not found"}}`)
  - `409 Conflict` (`{"error": {"code": "run_mismatch", "message": "Runs must have identical network, duration, seed, and demand"}}`)
  - `422 Unprocessable Entity` (`{"error": {"code": "invalid_comparison", "message": "Fixed and adaptive run IDs must be distinct"}}`)

---

## 3. Discrepancy & Ambiguity Audit: Critical Resolutions

### 3.1 Error Response Envelope Mismatch (FastAPI vs. Frontend)
- **Finding:** FastAPI automatically returns HTTP 422 for pydantic validation errors using the envelope `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`.
- **Frontend Expectation:** `src/api/contracts.ts` (line 50) and `src/api/client.ts` (lines 13, 20) strictly expect:
  ```json
  {
    "error": {
      "code": "string",
      "message": "string"
    }
  }
  ```
- **Engineering Resolution:** The FastAPI backend MUST install custom exception handlers for:
  1. `fastapi.exceptions.RequestValidationError`
  2. `starlette.exceptions.HTTPException`
  3. Generic unhandled exceptions `Exception`
  Each handler will format errors into the canonical `ApiError` envelope.

### 3.2 Coordinate Systems (World Meters vs. SVG Drawing Canvas)
- **Frontend SVG Canvas:**
  - Dimensions: $300 \times 300$ plan units.
  - Origin $(0, 0)$ at Top-Left, Center at $(150, 150)$.
  - $+x$ points East, $+y$ points South.
  - Headings: Rotated SVG angles where $0^\circ$ points South along the $-y$ axis in plan coordinates.
- **Backend TraCI / API Contract (`contracts.ts` line 41):**
  - "World meters relative to junction center, $+x$ east, $+y$ north."
  - Origin $(0, 0)$ is the exact center of the 4-way intersection conflict zone.
  - $+x$ points East (meters), $+y$ points North (meters).
  - Heading: $0^\circ$ = North, $90^\circ$ = East, $180^\circ$ = South, $270^\circ$ = West (clockwise degrees).
- **Geometric Bridge Formulation:**
  For an intersection with lane width $W = 3.5\text{m}$, the SVG junction box is 62 units wide, giving scale $S \approx 3.0\text{ units/meter}$ (or $1\text{ unit} \approx 0.333\text{m}$):
  $$x_{\text{svg}} = 150.0 + x_m \cdot S$$
  $$y_{\text{svg}} = 150.0 - y_m \cdot S$$
  $$\text{angle}_{\text{svg}} = \text{heading\_deg}$$
  *Notice:* The backend outputs pure Cartesian world meters $(x_m, y_m)$ and clockwise headings. The frontend coordinate adapter maps them into SVG space.

### 3.3 Replay Pagination Semantics
- **Contract:** `GET /simulations/{id}/replay?cursor=...` returns `ReplayPage` with `next_cursor: string | null`.
- **Resolution:**
  - `page_size`: Exactly **100 frames** (equivalent to 10.0 seconds of simulation time at 10 Hz).
  - A 120-second simulation produces 1,201 frames (ticks 0 to 1200).
  - Pages 1 to 12 return 100 frames each; Page 13 returns the final 1 frame (`time_s: 120.0`).
  - `cursor`: Zero-based frame offset integer formatted as string (e.g., `"0"`, `"100"`, `"200"`).
  - When the final page is reached, `next_cursor` is explicitly set to `null`.
  - Frames within each page are sorted in strictly increasing `time_s`.

### 3.4 Job Cancellation Concurrency & Idempotency
- **Requirement:** `API_CONTRACT.md` line 24 specifies: "Cancellation is idempotent: return the current authoritative job, including an already finished job if completion won the race."
- **Resolution:**
  - If status is `queued`: transition immediately to `cancelled`.
  - If status is `running`: set threading cancellation event; TraCI runner terminates on next simulation tick; job status updates to `cancelled`.
  - If status is already `succeeded`, `failed`, or `cancelled`: return the existing terminal status object without modifying it and without raising an error.

---

## 4. Canonical Pydantic v2 Models

The following Python code represents the exact Pydantic v2 schemas required to maintain 100% compatibility with `src/api/contracts.ts` and `docs/api-schemas.json`.

```python
from __future__ import annotations
from enum import Enum
from typing import Annotated, Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Core Enums & Scalars
# ---------------------------------------------------------------------------

class Direction(str, Enum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"

class Turn(str, Enum):
    LEFT = "left"
    STRAIGHT = "straight"
    RIGHT = "right"

class SignalColor(str, Enum):
    RED = "red"
    AMBER = "amber"
    GREEN = "green"

class ControllerKind(str, Enum):
    FIXED_TIME = "fixed_time"
    MAMDANI = "mamdani"

class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    CANCELLED = "cancelled"
    FAILED = "failed"

# ---------------------------------------------------------------------------
# Error Envelope
# ---------------------------------------------------------------------------

class ErrorDetail(BaseModel):
    code: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)

class ApiErrorResponse(BaseModel):
    error: ErrorDetail

# ---------------------------------------------------------------------------
# Controller Configurations
# ---------------------------------------------------------------------------

class FixedTimeControllerConfig(BaseModel):
    kind: Literal["fixed_time"]
    plan_id: str = Field(..., min_length=1)

class MamdaniControllerConfig(BaseModel):
    kind: Literal["mamdani"]
    rule_set_id: str = Field(..., min_length=1)

ControllerConfig = Annotated[
    Union[FixedTimeControllerConfig, MamdaniControllerConfig],
    Field(discriminator="kind")
]

# ---------------------------------------------------------------------------
# Traffic Demand & Metrics
# ---------------------------------------------------------------------------

class TrafficDemand(BaseModel):
    north: float = Field(..., ge=0.0)
    south: float = Field(..., ge=0.0)
    east: float = Field(..., ge=0.0)
    west: float = Field(..., ge=0.0)

class Metrics(BaseModel):
    mean_stopped_s: Optional[float] = Field(None, ge=0.0)
    mean_queue_vehicles: float = Field(..., ge=0.0)
    exited_vehicles: int = Field(..., ge=0)

# ---------------------------------------------------------------------------
# Simulation Schemas
# ---------------------------------------------------------------------------

class SimulationRequest(BaseModel):
    network_id: str = Field(..., min_length=1)
    demand: TrafficDemand
    seed: int = Field(..., ge=0)
    duration_s: float = Field(..., gt=0.0)
    controller: ControllerConfig
    analysis_job_id: Optional[str] = None

class SimulationResult(BaseModel):
    request: SimulationRequest
    metrics: Metrics

class SimulationJobBase(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)

class SimulationJobQueued(SimulationJobBase):
    status: Literal["queued"] = "queued"

class SimulationJobRunning(SimulationJobBase):
    status: Literal["running"] = "running"
    progress: Optional[float] = Field(None, ge=0.0, le=1.0)

class SimulationJobSucceeded(SimulationJobBase):
    status: Literal["succeeded"] = "succeeded"
    result: SimulationResult

class SimulationJobCancelled(SimulationJobBase):
    status: Literal["cancelled"] = "cancelled"

class SimulationJobFailed(SimulationJobBase):
    status: Literal["failed"] = "failed"
    error: ErrorDetail

SimulationStatus = Annotated[
    Union[
        SimulationJobQueued,
        SimulationJobRunning,
        SimulationJobSucceeded,
        SimulationJobCancelled,
        SimulationJobFailed
    ],
    Field(discriminator="status")
]

# ---------------------------------------------------------------------------
# Replay Schemas
# ---------------------------------------------------------------------------

class VehicleTrajectory(BaseModel):
    vehicle_id: str = Field(..., min_length=1)
    approach: Direction
    turn: Turn
    x_m: float
    y_m: float
    heading_deg: float = Field(..., ge=0.0, lt=360.0)

class ReplayFrame(BaseModel):
    time_s: float = Field(..., ge=0.0)
    signals: Dict[Direction, SignalColor]
    vehicles: List[VehicleTrajectory]

class ReplayPage(BaseModel):
    source: Literal["backend"] = "backend"
    run_id: str = Field(..., min_length=1)
    next_cursor: Optional[str] = None
    frames: List[ReplayFrame]

# ---------------------------------------------------------------------------
# Video Analysis Schemas
# ---------------------------------------------------------------------------

class VideoAnalysisResult(BaseModel):
    duration_s: float = Field(..., gt=0.0)
    unique_vehicles: int = Field(..., ge=0)
    observed_demand: Dict[Direction, float] = Field(default_factory=dict)

class VideoAnalysisJobBase(BaseModel):
    source: Literal["backend"] = "backend"
    id: str = Field(..., min_length=1)

class VideoAnalysisJobQueued(VideoAnalysisJobBase):
    status: Literal["queued"] = "queued"

class VideoAnalysisJobRunning(VideoAnalysisJobBase):
    status: Literal["running"] = "running"
    progress: Optional[float] = Field(None, ge=0.0, le=1.0)

class VideoAnalysisJobSucceeded(VideoAnalysisJobBase):
    status: Literal["succeeded"] = "succeeded"
    result: VideoAnalysisResult

class VideoAnalysisJobCancelled(VideoAnalysisJobBase):
    status: Literal["cancelled"] = "cancelled"

class VideoAnalysisJobFailed(VideoAnalysisJobBase):
    status: Literal["failed"] = "failed"
    error: ErrorDetail

VideoAnalysisJob = Annotated[
    Union[
        VideoAnalysisJobQueued,
        VideoAnalysisJobRunning,
        VideoAnalysisJobSucceeded,
        VideoAnalysisJobCancelled,
        VideoAnalysisJobFailed
    ],
    Field(discriminator="status")
]

# ---------------------------------------------------------------------------
# Comparison Schemas
# ---------------------------------------------------------------------------

class ComparisonRequest(BaseModel):
    fixed_run_id: str = Field(..., min_length=1)
    adaptive_run_id: str = Field(..., min_length=1)

    @model_validator(mode="after")
    def check_runs_distinct(self) -> ComparisonRequest:
        if self.fixed_run_id == self.adaptive_run_id:
            raise ValueError("Two different runs are required for comparison")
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
```
