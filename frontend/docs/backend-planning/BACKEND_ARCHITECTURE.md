# TRAFFIC.AI — Backend System Architecture

**Document Version:** 1.0.0  
**Target Audience:** Lead Backend Architect, Downstream Engineering Agent (Claude Opus 4.6)  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Tech Stack:** Python 3.12, FastAPI, Pydantic v2, SUMO 1.20+, TraCI, NumPy, Pytest  

---

## 1. Architectural Principles & Constraints

1. **Self-Contained & Laptop-Practical:** Zero external broker or database dependencies (no Celery, Redis, RabbitMQ, Docker, or PostgreSQL). The system runs entirely within Python and SUMO processes on a standard Windows laptop.
2. **Deterministic & Mathematically Fair:** Controllers are evaluated against identical vehicle arrival schedules, turning assignments, and PRNG seeds. Differences in metrics reflect controller efficacy, not traffic variations.
3. **Strict Decoupling of Signal Advisory vs. Safety Enforcement:** The signal controllers (Fixed-Time and Mamdani Fuzzy) produce *advisory requests*. The **Signal Safety Supervisor** strictly enforces physical safety: single-vehicle conflict zone reservation, yellow clearance (3s), and all-red clearance ($\ge 2\text{s}$).
4. **Asynchronous Execution & Responsive Cancellation:** Long-running simulations execute in background worker threads managed by a concurrency-safe job service. Cancellation tokens are polled every 0.1s TraCI step.
5. **Exact Wire Contract Fidelity:** Output serialization strictly adheres to `src/api/contracts.ts` and `docs/api-schemas.json`.

---

## 2. High-Level Component Architecture

```mermaid
flowchart TD
    subgraph Client ["Frontend Client (React 19)"]
        UI["UI Views / client.ts"]
    end

    subgraph API_Gateway ["FastAPI Application (Port 8000)"]
        ExceptionHandlers["Custom ApiError Exception Handlers"]
        CORS["CORS Middleware"]
        RouterSim["/api/v1/simulations"]
        RouterComp["/api/v1/comparisons"]
        RouterReplay["/api/v1/simulations/{id}/replay"]
        RouterAnalysis["/api/v1/analysis-jobs"]
    end

    subgraph Service_Layer ["Application Services"]
        SimService["SimulationService (Job Lifecycle & Registry)"]
        CompService["ComparisonService (Run Matching & Conflict Check)"]
        ReplayService["ReplayService (Cursor Pagination & Frame Cache)"]
        AnalysisService["AnalysisService (Mock/Video Job Tracker)"]
    end

    subgraph Simulation_Engine ["Simulation Execution Subsystem"]
        DemandGen["TrafficDemandGenerator (Poisson / Deterministic Seed)"]
        TraCIRunner["TraCISimulationRunner (0.1s Step Loop)"]
        SafetySup["SignalSafetySupervisor (Exclusive Reservation Lock)"]
        FixedCtrl["FixedTimeController (12s Plan)"]
        FuzzyCtrl["MamdaniFuzzyController (NumPy Inference)"]
        MetricCol["MetricsCollector (Queue & Delay Tracker)"]
    end

    subgraph SUMO_Process ["Eclipse SUMO (sumo.exe / TraCI)"]
        Netconvert["netconvert (Junction Generation)"]
        SumoProc["SUMO Microscopic Engine (Headless CLI)"]
    end

    UI -->|HTTP / JSON| API_Gateway
    API_Gateway --> ExceptionHandlers
    RouterSim --> SimService
    RouterComp --> CompService
    RouterReplay --> ReplayService
    RouterAnalysis --> AnalysisService

    SimService -->|Spawn Thread| TraCIRunner
    TraCIRunner --> DemandGen
    TraCIRunner --> SafetySup
    SafetySup --> FixedCtrl
    SafetySup --> FuzzyCtrl
    TraCIRunner --> SumoProc
    TraCIRunner --> MetricCol
    MetricCol --> SimService
    TraCIRunner --> ReplayService
```

---

## 3. Package Structure (`AI project backend/`)

```
AI project backend/
├── pyproject.toml                       # Build system & metadata
├── requirements.txt                     # Pinned dependencies
├── README.md                            # Setup & developer runbook
├── backend/
│   ├── __init__.py
│   ├── main.py                          # FastAPI factory, lifespan, CORS, error handlers
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                    # App settings (Pydantic BaseSettings)
│   │   └── exceptions.py                # Base backend exceptions & HTTP mapping
│   ├── schemas/                         # Canonical Pydantic v2 schemas
│   │   ├── __init__.py
│   │   ├── common.py                    # Direction, Turn, SignalColor, ErrorDetail
│   │   ├── demand.py                    # TrafficDemand, ControllerConfig
│   │   ├── simulation.py                # SimulationRequest, SimulationStatus, Metrics
│   │   ├── replay.py                    # VehicleTrajectory, ReplayFrame, ReplayPage
│   │   ├── comparison.py                # ComparisonRequest, ComparisonResult
│   │   └── analysis.py                  # VideoAnalysisJob, VideoAnalysisResult
│   ├── traffic/
│   │   ├── __init__.py
│   │   ├── generator.py                 # Deterministic arrival & route schedule generator
│   │   └── models.py                    # ArrivalSchedule, VehicleSpawnSpec
│   ├── sumo/
│   │   ├── __init__.py
│   │   ├── network_generator.py         # Procedural .nod, .edg, .con, .net XML generation
│   │   ├── runner.py                    # TraCI connection manager & step execution loop
│   │   ├── coordinator.py               # World coordinates (m) & heading transformation
│   │   └── assets/                      # Base templates for 4-way intersection
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── base.py                      # Abstract BaseSignalController
│   │   ├── fixed_time.py                # 12s Cyclic Fixed-Time Controller
│   │   ├── fuzzy.py                     # Genuine Mamdani Fuzzy Inference Engine (NumPy)
│   │   └── safety_supervisor.py         # Single-vehicle conflict reservation supervisor
│   ├── metrics/
│   │   ├── __init__.py
│   │   └── collector.py                 # Stopped-delay, queue tracking, throughput
│   ├── services/
│   │   ├── __init__.py
│   │   ├── job_repository.py            # Thread-safe in-memory job state store
│   │   ├── simulation_service.py        # Background thread orchestration & cancel token
│   │   ├── replay_service.py            # Frame caching & cursor pagination
│   │   └── comparison_service.py        # Equivalence validation & 409 conflict checks
│   └── api/
│       ├── __init__.py
│       └── routers/
│           ├── __init__.py
│           ├── simulations.py           # POST/GET /simulations, POST /cancel
│           ├── replay.py                # GET /simulations/{id}/replay
│           ├── comparisons.py           # POST /comparisons
│           └── analysis.py              # POST/GET /analysis-jobs, POST /cancel
└── tests/
    ├── conftest.py                      # Test client fixtures & mock TraCI
    ├── test_contracts.py                # Pydantic schema validation & error formatting
    ├── test_fuzzy_engine.py             # Mamdani inference, rules, and defuzzification tests
    ├── test_safety_supervisor.py        # Reservation lock & yellow/all-red invariant tests
    ├── test_demand_generator.py         # Seed determinism & arrival Poisson validation
    ├── test_metrics_collector.py        # Delay, queue, and throughput calculation tests
    ├── test_comparison_service.py       # Matched run validation & 409 rejection tests
    └── test_api_integration.py          # End-to-end FastAPI endpoint tests
```

---

## 4. Detailed Module Specifications & Interfaces

### 4.1 Configuration (`backend/core/config.py`)
```python
from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "TRAFFIC.AI Backend"
    SUMO_BINARY: str = "sumo"              # Headless executable (or sumo-gui if debugging)
    SUMO_STEP_LENGTH: float = 0.1          # 10 Hz sampling (100 ms)
    DEFAULT_NETWORK_ID: str = "junction-v1"
    MAX_SIMULATION_DURATION_S: float = 600.0
    PAGE_SIZE_FRAMES: int = 100            # 10 seconds of replay per page
    STORAGE_DIR: Path = Path("temp_simulations")
    
    class Config:
        env_file = ".env"

settings = Settings()
```

---

### 4.2 Traffic Demand Generator (`backend/traffic/generator.py`)
Generates an exact scheduled queue of vehicle arrivals and turns for each approach.

```python
from dataclasses import dataclass
from typing import List, Dict
import numpy as np
from backend.schemas.common import Direction, Turn
from backend.schemas.demand import TrafficDemand

@dataclass(frozen=True)
class VehicleSpawn:
    vehicle_id: str
    approach: Direction
    turn: Turn
    spawn_time_s: float
    depart_speed_mps: float = 11.11  # ~40 km/h

class TrafficDemandGenerator:
    """
    Deterministic arrival generator using seed-based pseudorandom Poisson arrivals
    and cyclic turn assignment matching the frontend intention pattern.
    """
    TURN_SEQUENCE = [
        Turn.STRAIGHT, Turn.RIGHT, Turn.LEFT,
        Turn.STRAIGHT, Turn.LEFT, Turn.RIGHT
    ]

    def __init__(self, demand: TrafficDemand, seed: int, duration_s: float):
        self.demand = demand
        self.seed = seed
        self.duration_s = duration_s

    def generate_schedule(self) -> Dict[Direction, List[VehicleSpawn]]:
        """
        Produces deterministic arrivals. For reproducibility across controllers,
        each direction derives its sub-seed from the master seed:
        seed_dir = hash((seed, direction)) % 2**32.
        """
        ...
```

---

### 4.3 Signal Safety Supervisor (`backend/controllers/safety_supervisor.py`)
Enforces the mandatory university project safety policy:
- Exactly **one authorized approach** at a time.
- At most **one vehicle inside the central conflict zone**.
- A reservation held until the vehicle's rear clears the zone.
- Strict yellow (3s) and all-red ($\ge 2\text{s}$) intervals.

```python
from typing import Optional, Dict
from backend.schemas.common import Direction, SignalColor

class SignalSafetySupervisor:
    YELLOW_DURATION_S: float = 3.0
    MIN_ALL_RED_DURATION_S: float = 2.0

    def __init__(self):
        self.authorized_approach: Optional[Direction] = Direction.NORTH
        self.signal_states: Dict[Direction, SignalColor] = {
            d: SignalColor.RED for d in Direction
        }
        self.signal_states[Direction.NORTH] = SignalColor.GREEN
        
        # Conflict zone reservation state
        self.active_reservation_vehicle_id: Optional[str] = None
        
        # Phase transition timers
        self.in_transition: bool = False
        self.transition_phase: str = "GREEN"  # "GREEN", "YELLOW", "ALL_RED"
        self.transition_timer_s: float = 0.0
        self.target_approach: Optional[Direction] = None

    def request_phase_change(self, target_approach: Direction) -> bool:
        """Called by controller to request next green approach."""
        ...

    def update_tick(
        self,
        dt_s: float,
        vehicles_in_conflict_zone: List[str],
        vehicles_at_stop_line: Dict[Direction, List[str]]
    ) -> Dict[Direction, SignalColor]:
        """
        Advances clearance timers, tracks vehicle rear clearance,
        and regulates entry signals.
        """
        ...
```

---

### 4.4 Simulation Runner (`backend/sumo/runner.py`)
Wraps TraCI Microscopic execution at 0.1s intervals.

```python
import threading
from typing import Callable, Optional
from backend.schemas.simulation import SimulationRequest, Metrics
from backend.schemas.replay import ReplayFrame

class TraCISimulationRunner:
    def __init__(
        self,
        request: SimulationRequest,
        cancel_event: threading.Event,
        progress_callback: Optional[Callable[[float], None]] = None
    ):
        self.request = request
        self.cancel_event = cancel_event
        self.progress_callback = progress_callback
        self.frames: List[ReplayFrame] = []
        self.metrics: Optional[Metrics] = None

    def run(self) -> Metrics:
        """
        Executes SUMO headless via TraCI.
        Polls cancel_event at each 0.1s step.
        Returns final Metrics object upon completion.
        """
        ...
```

---

### 4.5 Metrics Collector (`backend/metrics/collector.py`)
Accumulates queue lengths, stopped delay, and vehicle exits.

```python
class MetricsCollector:
    SPEED_THRESHOLD_MPS: float = 0.1  # Stopped definition <= 0.1 m/s

    def __init__(self, duration_s: float, scheduled_arrivals_count: int):
        self.duration_s = duration_s
        self.scheduled_arrivals = scheduled_arrivals_count
        self.stopped_ticks_total: int = 0
        self.exited_vehicles_count: int = 0
        self.tick_count: int = 0

    def record_step(self, queued_vehicles_count: int, newly_exited_count: int):
        self.stopped_ticks_total += queued_vehicles_count
        self.exited_vehicles_count += newly_exited_count
        self.tick_count += 1

    def compute_metrics(self) -> Metrics:
        mean_stopped = (
            (self.stopped_ticks_total * 0.1) / self.scheduled_arrivals
            if self.scheduled_arrivals > 0
            else None
        )
        mean_queue = (self.stopped_ticks_total * 0.1) / self.duration_s
        return Metrics(
            mean_stopped_s=round(mean_stopped, 4) if mean_stopped is not None else None,
            mean_queue_vehicles=round(mean_queue, 4),
            exited_vehicles=self.exited_vehicles_count
        )
```

---

### 4.6 Concurrency & Job Management (`backend/services/simulation_service.py`)
Maintains an in-memory thread-safe registry of all simulations.

```python
import uuid
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Optional
from backend.schemas.simulation import (
    SimulationRequest, SimulationStatus,
    SimulationJobQueued, SimulationJobRunning,
    SimulationJobSucceeded, SimulationJobCancelled, SimulationJobFailed
)

class SimulationJobContext:
    def __init__(self, request: SimulationRequest):
        self.id = f"sim-{uuid.uuid4().hex[:8]}"
        self.request = request
        self.status: SimulationStatus = SimulationJobQueued(id=self.id)
        self.cancel_event = threading.Event()
        self.frames: List[ReplayFrame] = []
        self.lock = threading.Lock()

class SimulationService:
    def __init__(self, max_workers: int = 4):
        self._jobs: Dict[str, SimulationJobContext] = {}
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = threading.Lock()

    def create_simulation(self, request: SimulationRequest) -> SimulationStatus:
        ctx = SimulationJobContext(request)
        with self._lock:
            self._jobs[ctx.id] = ctx
        self._executor.submit(self._execute_job, ctx)
        return ctx.status

    def get_simulation(self, run_id: str) -> Optional[SimulationStatus]:
        with self._lock:
            ctx = self._jobs.get(run_id)
            return ctx.status if ctx else None

    def cancel_simulation(self, run_id: str) -> Optional[SimulationStatus]:
        with self._lock:
            ctx = self._jobs.get(run_id)
            if not ctx:
                return None
        with ctx.lock:
            if ctx.status.status in ("queued", "running"):
                ctx.cancel_event.set()
                ctx.status = SimulationJobCancelled(id=ctx.id)
            return ctx.status
```

---

## 5. Matched Controller Comparison Service (`backend/services/comparison_service.py`)

The comparison service enforces the strict scientific invariants demanded by `docs/API_CONTRACT.md: line 26`:

1. **Validation Checks:**
   - Both `fixed_run_id` and `adaptive_run_id` exist.
   - Status of both runs is `succeeded`.
   - `fixed_run.request.controller.kind == "fixed_time"` and `adaptive_run.request.controller.kind == "mamdani"`.
   - Invariant Matching:
     - `fixed_run.request.network_id == adaptive_run.request.network_id`
     - `fixed_run.request.duration_s == adaptive_run.request.duration_s`
     - `fixed_run.request.seed == adaptive_run.request.seed`
     - `fixed_run.request.demand == adaptive_run.request.demand`
2. **Rejection Handling:**
   - If any invariant fails to match, return `HTTP 409 Conflict` with code `"run_mismatch"`.
3. **Difference Calculation:**
   - Absolute differences: $\Delta = \text{adaptive} - \text{fixed}$.
   - Percentage differences: $\frac{\Delta}{\text{fixed}} \times 100\%$ (omitted or null if baseline is zero).

---

## 6. Error Handling & HTTP Status Code Mapping

The backend installs custom handlers on the FastAPI app instance:

```python
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse
from backend.schemas.common import ApiErrorResponse, ErrorDetail

def install_error_handlers(app: FastAPI):
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        first_err = exc.errors()[0]
        field_name = ".".join(str(x) for x in first_err.get("loc", []))
        msg = f"Invalid input for {field_name}: {first_err.get('msg')}"
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ApiErrorResponse(error=ErrorDetail(code="validation_error", message=msg)).model_dump()
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        code = "error"
        if exc.status_code == 404:
            code = "not_found"
        elif exc.status_code == 409:
            code = "conflict"
        elif exc.status_code == 422:
            code = "unprocessable_entity"
        return JSONResponse(
            status_code=exc.status_code,
            content=ApiErrorResponse(error=ErrorDetail(code=code, message=str(exc.detail))).model_dump()
        )
```
