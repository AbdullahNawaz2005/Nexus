# TRAFFIC.AI — Backend Implementation Recovery & Audit Report

**Document Version:** 1.0.0  
**Target Audience:** Claude Opus 4.6, Engineering Team, Lead Architect  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Context:** Interruption recovery following usage limit exhaustion during initial backend implementation.

---

## 1. Executive Status Summary

| System Component | Status | Operational Capability | Key Defect / Blocker |
|---|---|---|---|
| **Python Virtual Environment** | **Created & Populated** | Python 3.12.10, FastAPI 0.165, Pydantic 2.14, NumPy 2.5, Pytest 8.4 | Working, but `PYTHONPATH` must include backend root |
| **SUMO & netconvert Binaries** | **MISSING** | 0% (Executables absent from host OS) | `sumo` and `netconvert` not installed; `$env:SUMO_HOME` empty |
| **TraCI Python Client** | **MISSING** | 0% (ImportError) | `traci` and `sumolib` not installed in virtual environment |
| **FastAPI Backend Server** | **INCOMPLETE (Cannot Start)** | 0% (`backend/main.py` missing) | Routers, services, and application entry point not implemented |
| **Mamdani Fuzzy Controller** | **PARTIAL (Severe Defects)** | Mathematical calculation broken | `_trapmf` corner bug corrupts MFs; approach selection is non-fuzzy heuristic |
| **Signal Safety Supervisor** | **PARTIAL (Design Flaw)** | Logic present, TOCTOU risk | Lacks atomic pre-admission gate; detects intrusion post-facto |
| **SUMO Network Generator** | **PARTIAL (Runtime Crash)** | Cannot compile | Attribute name mismatch with `VehicleSpawn` (`.direction` vs `.approach`) |
| **Traffic Demand Generator** | **COMPLETE & VERIFIED** | 100% (Deterministic, Poisson) | Verified with seed reproducibility |
| **Automated Test Suite** | **MISSING** | 0 tests executed | Only `tests/__init__.py` exists |

---

## 2. Exhaustive File & Module Inventory

### 2.1 Implemented Files in `AI project backend/`

| File Path | Lines | Syntax / Import Status | Implemented Functionality & Assessment |
|---|---|---|---|
| `backend/core/config.py` | 27 | **PASS** | `Settings` class defining port, default network IDs, file paths, and `sumo_available()` helper. |
| `backend/core/exceptions.py` | 26 | **PASS** | `BackendError`, `NotFoundError` (404), `ConflictError` (409), `ValidationError` (422). |
| `backend/schemas/models.py` | 235 | **PASS** | Complete Pydantic v2 schemas: `Direction`, `TurnType`, `SignalColor`, `TrafficDemand`, `ControllerConfig`, `Metrics`, `SimulationRequest`, `SimulationStatus` variants (`queued`, `running`, `succeeded`, `cancelled`, `failed`), `ReplayFrame`, `ReplayPage`, `VideoAnalysisJob` variants, `ComparisonResult`. Matches frontend wire schemas. |
| `backend/traffic/generator.py` | 61 | **PASS** | `VehicleSpawn` dataclass, `TrafficDemandGenerator` with seeded Poisson arrivals, deterministic sub-RNGs (`seed * 4 + dir_idx`), and turn sequence `[straight, right, left, straight, left, right]`. **Verified deterministic**. |
| `backend/controllers/base.py` | 15 | **PASS** | `BaseSignalController` abstract base class defining `get_next_approach` and `get_green_duration`. |
| `backend/controllers/fixed_time.py` | 16 | **PASS** | `FixedTimeController` inheriting from `BaseSignalController`. Implements cyclic N→S→E→W progression and fixed 12.0s green duration. |
| `backend/controllers/fuzzy.py` | 239 | **FAIL (Defective)** | Pure-NumPy Mamdani FIS for green extension. **Defects:** Does not inherit from `BaseSignalController`; `_trapmf` has a fatal bug causing `LOW` queue and `SHORT` wait to evaluate to 1.0 for large values; approach selection is an ad-hoc linear heuristic. |
| `backend/controllers/safety_supervisor.py` | 135 | **FAIL (Defective)** | `SafetySupervisor` state machine (Green → Yellow 3s → All-Red ≥2s). **Defects:** Does not enforce approach authorization in `can_vehicle_enter()`; reservation is post-entry rather than pre-admission gate. |
| `backend/metrics/collector.py` | 26 | **PASS** | `MetricsCollector` calculating `mean_stopped_s`, `mean_queue_vehicles`, and `exited_vehicles`. Matches wire contract equations. |
| `backend/sumo/network.py` | 257 | **FAIL (Runtime Crash)** | Procedural XML generation for nodes, edges, connections. **Defect:** `write_routes_file` accesses `spawn.direction` and `spawn.depart_time` instead of `spawn.approach` and `spawn.spawn_time_s`. Also missing explicit `linkIndex` in `junction.con.xml`. |

### 2.2 Completely Missing Files Required for Operation

1. `backend/main.py`: FastAPI application factory, CORS middleware, lifespan events, and error envelope exception handlers.
2. `backend/sumo/runner.py`: TraCI simulation runner or headless discrete simulation engine.
3. `backend/services/simulation_service.py`: Thread-safe job registry, async thread pool execution, cancellation coordination.
4. `backend/services/comparison_service.py`: Matched run validation and comparative delta metric calculation.
5. `backend/api/routers/simulations.py`: `POST /simulations`, `GET /simulations/{id}`, `POST /simulations/{id}/cancel`.
6. `backend/api/routers/replay.py`: `GET /simulations/{id}/replay?cursor=...`.
7. `backend/api/routers/comparisons.py`: `POST /comparisons`.
8. `backend/api/routers/analysis.py`: `POST /analysis-jobs`, `GET /analysis-jobs/{id}`, `POST /analysis-jobs/{id}/cancel` (stub for future YOLO phase).
9. `tests/`: All unit, contract, and integration tests (`test_contracts.py`, `test_fuzzy.py`, `test_safety.py`, `test_api.py`, etc.).

---

## 3. Audit Findings & Required Corrections

### 3.1 Mamdani Controller Defects & Genuine Fuzzy Approach Selection

#### Defect A: Corrupted Trapezoidal Membership Function (`_trapmf`)
In `backend/controllers/fuzzy.py` lines 20–42:
```python
# BROKEN ORIGINAL
def _trapmf(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    result = np.zeros_like(x, dtype=np.float64)
    if b != a:
        idx = (x >= a) & (x <= b)
        result[idx] = (x[idx] - a) / (b - a)
    else:
        result[x >= a] = 1.0  # <-- CATASTROPHIC BUG: Sets result to 1.0 for ALL x >= a!

    idx = (x >= b) & (x <= c)
    result[idx] = 1.0

    if d != c:
        idx = (x > c) & (x <= d)
        result[idx] = (d - x[idx]) / (d - c)  # <-- Never zeroes out x > d!
```
**Empirical Proof of Failure:**
Evaluating `_trapmf(x, 0, 0, 2, 5)` (LOW queue) returned:
- $x = 0 \to 1.0$
- $x = 5 \to 0.0$
- $x = 10 \to 1.0$
- $x = 15 \to 1.0$
- $x = 20 \to 1.0$

**Required Fix:**
```python
def _trapmf(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    """Correct piecewise linear trapezoidal membership function."""
    y = np.zeros_like(x, dtype=np.float64)
    # Rising edge
    if b > a:
        idx = (x >= a) & (x < b)
        y[idx] = (x[idx] - a) / (b - a)
    # Plateau
    idx = (x >= b) & (x <= c)
    y[idx] = 1.0
    # Falling edge
    if d > c:
        idx = (x > c) & (x <= d)
        y[idx] = (d - x[idx]) / (d - c)
    return y
```

#### Defect B: Non-Fuzzy Approach Selection Heuristic
In `backend/controllers/fuzzy.py`, `select_next_approach()` used:
$$\text{Urgency} = \text{queue\_length} + 0.25 \times \text{wait\_time}$$
This is an arbitrary linear scoring function with a hardcoded `wait >= 45.0` check, **not fuzzy inference**.

#### Proposed Genuinely Fuzzy Approach Selection Design:
Evaluate a candidate approach's priority through an explicit Mamdani FIS:
1. **Inputs for each candidate approach $i \in \{\text{North, South, East, West}\} \setminus \{\text{current}\}$:**
   - $Q_i$: Queue length on approach $i \in [0, 20]$ (`LOW`, `MED`, `HIGH`).
   - $W_i$: Max waiting time on approach $i \in [0, 60]$ (`SHORT`, `MOD`, `LONG`).
2. **Output:**
   - $P_i$: Approach Priority / Urgency Score $\in [0, 100]$ (`VERY_LOW`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`).
3. **Fuzzy Rule Base (9 rules evaluated per candidate):**
   | Rule | $Q_i$ (Queue) | $W_i$ (Wait) | $P_i$ (Priority Output) |
   |---|---|---|---|
   | 1 | LOW | SHORT | VERY_LOW |
   | 2 | LOW | MOD | LOW |
   | 3 | LOW | LONG | HIGH |
   | 4 | MED | SHORT | LOW |
   | 5 | MED | MOD | MEDIUM |
   | 6 | MED | LONG | HIGH |
   | 7 | HIGH | SHORT | MEDIUM |
   | 8 | HIGH | MOD | HIGH |
   | 9 | HIGH | LONG | CRITICAL |
4. **Defuzzification:**
   Centroid defuzzification over $P_i \in [0, 100]$ yields a crisp score $S_i$.
   The controller selects:
   $$\text{Next Approach} = \arg\max_{i \neq \text{current}} S_i$$
   Ties broken deterministically by standard compass priority: North $\to$ South $\to$ East $\to$ West.
5. **Controller Interface Unification:**
   `MamdaniFuzzyController` must inherit from `BaseSignalController` and implement:
   - `get_next_approach(queue_lengths, wait_times, current_approach) -> Direction`
   - `get_green_duration(approach, queue_lengths, wait_times) -> float`

---

### 3.2 SUMO Network Geometry & Turning Map Audit

#### Movement Map Verification
Cross-referencing `backend/sumo/network.py` with `Ai Project/tests/trace.test.mjs`:
- Driving on right, entering toward center $(0,0)$:
  - **North approach** (enters heading South $-y$):
    - Straight $\to$ South (`edge_S_out`)
    - Left Turn $\to$ East (`edge_E_out`)
    - Right Turn $\to$ West (`edge_W_out`)
  - **South approach** (enters heading North $+y$):
    - Straight $\to$ North (`edge_N_out`)
    - Left Turn $\to$ West (`edge_W_out`)
    - Right Turn $\to$ East (`edge_E_out`)
  - **East approach** (enters heading West $-x$):
    - Straight $\to$ West (`edge_W_out`)
    - Left Turn $\to$ South (`edge_S_out`)
    - Right Turn $\to$ North (`edge_N_out`)
  - **West approach** (enters heading East $+x$):
    - Straight $\to$ East (`edge_E_out`)
    - Left Turn $\to$ North (`edge_N_out`)
    - Right Turn $\to$ South (`edge_S_out`)

The edge pairings in `_ROUTE_MAP` are geometrically correct.

#### Network Generator Defects
1. **Attribute Name Bug in `write_routes_file`:**
   ```python
   # Lines 243-248 in backend/sumo/network.py:
   sorted_spawns = sorted(spawns, key=lambda s: s.depart_time) # CRASH: VehicleSpawn has spawn_time_s
   for spawn in sorted_spawns:
       rname = _route_name(spawn.direction, spawn.turn)       # CRASH: VehicleSpawn has approach
   ```
   **Fix:** Use `s.spawn_time_s` and `spawn.approach`.

2. **Unspecified Signal Link Indices in `intersection.con.xml`:**
   In SUMO, omitting `linkIndex` causes `netconvert` to assign traffic light link indices based on internal geometry sorting. This risks decoupling the controller's signal state string from actual link movements. Explicit `linkIndex="0"` through `"11"` should be specified.

---

### 3.3 Conflict-Zone Reservation & Safety Supervisor Audit

#### The Flaw with Post-Entry Reservation
In `backend/controllers/safety_supervisor.py`:
- `can_vehicle_enter()` only checks `self.phase == Phase.GREEN` and `self.active_reservation_vehicle_id is None`.
- The vehicle is only registered *after* entry via `vehicle_entered_zone(veh_id)`.
- **Failure Mode 1 (Platoon Inflow):** If an approach signal is green, following vehicles travel at up to $11.11\text{ m/s}$ with $2.0\text{m}$ minGap. If vehicle 1 enters at $t=10.0\text{s}$, vehicle 2 is only $0.3\text{s}$ behind. By the time vehicle 1 is detected inside the conflict zone, vehicle 2 cannot physically stop before the stop line ($93\text{m}$) without emergency deceleration or overshooting.
- **Failure Mode 2 (TOCTOU Race Condition):** Multiple vehicles querying `can_vehicle_enter()` at the same simulation step both receive `True` before either records entry.

#### Robust Pre-Admission Gatekeeper Architecture
To strictly preserve the invariant *"At most ONE vehicle in the central conflict zone at any instant"*:
1. **Atomic Admission Grant:**
   ```python
   def try_grant_admission(self, vehicle_id: str, approach: Direction) -> bool:
       """Atomically grant conflict zone reservation to lead vehicle."""
       if self.phase != Phase.GREEN or approach != self.authorized_approach:
           return False
       if self.active_reservation_vehicle_id is not None:
           return False
       self.active_reservation_vehicle_id = vehicle_id
       return True
   ```
2. **Signal Metering:**
   The traffic signal for the authorized approach shows **GREEN only when granting admission to a single vehicle**. Once a vehicle is admitted, the signal immediately transitions to **RED** (or TraCI holds following vehicles with `traci.vehicle.setStop(pos=93.0)`) until the admitted vehicle has completely cleared into an outbound edge.
3. **Rear Bumper Clearance:**
   The reservation is released if and only if:
   $$\text{lane\_id} \in \{\text{edge\_N\_out}, \text{edge\_S\_out}, \text{edge\_E\_out}, \text{edge\_W\_out}\} \quad \text{AND} \quad \text{lane\_pos} \ge L_{\text{vehicle}}\ (4.5\text{m})$$
4. **All-Red Clearance Guarantee:**
   Phase transition from Yellow ($3.0\text{s}$) to All-Red ($\ge 2.0\text{s}$) must NOT transition to next Green while `active_reservation_vehicle_id is not None`.

---

### 3.4 Missing FastAPI Endpoints & Contract Compliance

The backend must provide exactly 8 endpoints matching `Ai Project/src/api/contracts.ts`:

1. `POST /api/v1/analysis-jobs` (multipart/form-data with `video` file $\to$ HTTP 202 `VideoAnalysisJobQueued`)
2. `GET /api/v1/analysis-jobs/{id}` ($\to$ HTTP 200 `VideoAnalysisJob`)
3. `POST /api/v1/analysis-jobs/{id}/cancel` ($\to$ HTTP 200 `VideoAnalysisJob`)
4. `POST /api/v1/simulations` (JSON `SimulationRequest` $\to$ HTTP 202 `SimulationJobQueued`)
5. `GET /api/v1/simulations/{id}` ($\to$ HTTP 200 `SimulationStatus`)
6. `POST /api/v1/simulations/{id}/cancel` ($\to$ HTTP 200 `SimulationStatus`)
7. `GET /api/v1/simulations/{id}/replay?cursor=...` ($\to$ HTTP 200 `ReplayPage`)
8. `POST /api/v1/comparisons` (JSON `ComparisonRequest` $\to$ HTTP 200 `ComparisonResult`)

#### Mandatory Error Envelope
FastAPI defaults to `{"detail": [...]}` on validation errors. The frontend wire contract strictly enforces:
```json
{
  "error": {
    "code": "invalid_demand",
    "message": "Detailed human-readable error description"
  }
}
```
Custom exception handlers in `backend/main.py` for `RequestValidationError`, `StarletteHTTPException`, and `BackendError` must intercept and format all responses into this exact structure.

---

## 4. Prioritized Implementation Roadmap for Claude Opus 4.6

### Phase 1: Core Controller & Network Fixes (Immediate)
- [ ] Fix `_trapmf` corner condition in `backend/controllers/fuzzy.py`.
- [ ] Implement genuine 9-rule Mamdani approach-selection FIS in `backend/controllers/fuzzy.py`.
- [ ] Update `MamdaniFuzzyController` to inherit from `BaseSignalController`.
- [ ] Fix `backend/sumo/network.py` attribute references (`spawn.approach`, `spawn.spawn_time_s`).
- [ ] Update `backend/controllers/safety_supervisor.py` to implement atomic pre-admission (`try_grant_admission`).

### Phase 2: Simulation Runner & Execution Strategy
- [ ] **SUMO Contingency Architecture:**
  Since SUMO binaries are not installed on the host, implement a dual-mode `SimulationRunner`:
  1. *Mode A (SUMO/TraCI):* Engaged if `settings.sumo_available()` is True.
  2. *Mode B (Deterministic Headless Trajectory Engine):* A pure-Python fallback simulating kinematics, queues, and conflict-zone single-vehicle occupancy identical to `src/demo.ts` and `routes.ts`. This allows the API, playback scrubbing, and matched comparisons to run cleanly even without SUMO binary installation.

### Phase 3: Services & FastAPI Layer
- [ ] Implement `backend/services/simulation_service.py` with in-memory job registry and thread execution.
- [ ] Implement `backend/services/comparison_service.py` with 409 validation logic.
- [ ] Implement `backend/api/routers/simulations.py`, `replay.py`, `comparisons.py`, and `analysis.py`.
- [ ] Implement `backend/main.py` with CORS, error handlers, and router mounting.

### Phase 4: Test Suite & Verification
- [ ] Write `tests/test_contracts.py` (validate serialization against wire schemas).
- [ ] Write `tests/test_fuzzy.py` (test MFs, rule firing, defuzzification, approach selection).
- [ ] Write `tests/test_safety.py` (test atomic reservation and clearance).
- [ ] Write `tests/test_api.py` (end-to-end endpoint testing with `httpx.AsyncClient`).
- [ ] Verify test suite passes 100% with `pytest`.
