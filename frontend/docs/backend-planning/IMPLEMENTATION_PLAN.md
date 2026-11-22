# TRAFFIC.AI — Backend Implementation Plan & Engineering Handoff

**Document Version:** 1.0.0  
**Target Audience:** Downstream Engineering Agent (Claude Opus 4.6)  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Target Repository:** `AI project backend/`  
**Frontend Source Repository:** `Ai Project/`  

---

## 1. Executive Summary & Downstream Agent Briefing

This document serves as the implementation-ready blueprint for engineering the TRAFFIC.AI backend in Python using **FastAPI**, **Pydantic v2**, **Eclipse SUMO / TraCI**, **NumPy**, and **Pytest**.

### Confirmed Repository Facts vs. Proposed Architecture Decisions

| Aspect | Confirmed Repository Fact | Proposed Architecture Decision |
|---|---|---|
| **API Endpoints** | 8 endpoints defined in `docs/API_CONTRACT.md` and `src/api/contracts.ts` | Pydantic v2 schemas and custom exception handlers installed in FastAPI. |
| **Data Models** | Zod schemas in `contracts.ts`, JSON schema in `api-schemas.json` | Exact 1:1 mirroring via Pydantic v2 models. |
| **Signal Safety Policy** | Exactly 1 vehicle in conflict zone, yellow 3s, all-red $\ge 2\text{s}$ | TraCI dynamic entry metering + rear-bumper clearance supervisor. |
| **Fuzzy Controller** | Frontend demo uses static demand lookup; requires genuine Mamdani | 27-rule Mamdani FIS using pure NumPy (vectorized, centroid COG defuzzification). |
| **Coordinate System** | Wire contract specifies world meters $(x_m, y_m)$ and heading $[0, 360)$ | SUMO $(0,0)$ Cartesian center mapped directly to API contract; frontend adapts to SVG. |
| **Infrastructure** | Frontend runs locally in Vite without containerization | Python threading + headless SUMO CLI; zero Redis/Celery/Docker dependencies. |

---

## 2. Windows Environment Audit & Prerequisites

### 2.1 Audit Results (Executed 2026-11-22)
- **Host OS:** Windows (x64)
- **Python Version:** Python 3.12.10 (Confirmed installed and available via `python` / `py -0`)
- **SUMO Installation:** **NOT INSTALLED** (`sumo` command not found on PATH; `SUMO_HOME` environment variable not set)
- **TraCI Python Module:** **NOT INSTALLED** (`No module named 'traci'`)
- **FastAPI / Pytest:** **NOT INSTALLED** in active Python environment
- **NumPy / Pydantic:** Installed in global Python (`numpy 2.5.4`, `pydantic 2.14.1`)

---

### 2.2 Prerequisites Setup Instructions for Claude Opus 4.6

Before executing backend tests or starting the FastAPI server, the engineer must perform the following setup:

#### Step 1: Install Eclipse SUMO on Windows
1. Download the official SUMO Windows 64-bit installer (version 1.20.0 or later) from:  
   `https://sumo.dlr.de/docs/Downloads.php` (e.g., `sumo-win64-1.20.0.msi` or zip archive).
2. Install to default directory: `C:\Program Files (x86)\Eclipse\Sumo` (or extract to `C:\sumo`).
3. Set Windows Environment Variables:
   - User or System Variable: `SUMO_HOME = C:\Program Files (x86)\Eclipse\Sumo`
   - Add to `PATH`: `%SUMO_HOME%\bin`
4. Verify from PowerShell:
   ```powershell
   sumo --version
   netconvert --version
   ```

#### Step 2: Create Python Virtual Environment & Install Dependencies
Navigate to `AI project backend/`:
```powershell
cd "F:\Nust Assignments\Semester 3\AI\AI project backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

#### Step 3: `requirements.txt`
Create and install `requirements.txt`:
```txt
fastapi>=0.115.0,<1.0.0
uvicorn[standard]>=0.30.0,<1.0.0
pydantic>=2.10.0,<3.0.0
pydantic-settings>=2.6.0,<3.0.0
numpy>=2.0.0,<3.0.0
eclipse-sumo>=1.20.0  # Or traci from $SUMO_HOME/tools
pytest>=8.3.0,<9.0.0
pytest-asyncio>=0.24.0,<1.0.0
httpx>=0.28.0,<1.0.0
python-multipart>=0.0.12,<1.0.0
```
Run:
```powershell
pip install -r requirements.txt
```

---

## 3. Phased Implementation Roadmap

```mermaid
flowchart LR
    P0["Phase 0: Env & Repo"] --> P1["Phase 1: Schemas & Errors"]
    P1 --> P2["Phase 2: SUMO Network"]
    P2 --> P3["Phase 3: Demand Generator"]
    P3 --> P4["Phase 4: Safety Supervisor"]
    P4 --> P5["Phase 5: Fuzzy & Fixed Controllers"]
    P5 --> P6["Phase 6: TraCI Runner & Metrics"]
    P6 --> P7["Phase 7: Services & Lifecycle"]
    P7 --> P8["Phase 8: FastAPI Routers"]
    P8 --> P9["Phase 9: Pytest Suite & QA"]
```

---

### Phase 1: Core Framework, Schemas, and Error Handlers
- **Target Files:**
  - `backend/core/config.py`
  - `backend/schemas/common.py`
  - `backend/schemas/demand.py`
  - `backend/schemas/simulation.py`
  - `backend/schemas/replay.py`
  - `backend/schemas/comparison.py`
  - `backend/schemas/analysis.py`
  - `backend/main.py` (FastAPI app factory and error handlers)
- **Key Deliverables:**
  - Pydantic models matching `docs/api-schemas.json` and `src/api/contracts.ts` verbatim.
  - Custom exception handlers ensuring all 422, 404, 409 errors return `{"error": {"code": "...", "message": "..."}}`.
- **Verification:** Unit tests in `tests/test_contracts.py` testing serialization and error envelope formatting.

---

### Phase 2: SUMO Network & Procedural Generation
- **Target Files:**
  - `backend/sumo/network_generator.py`
  - `backend/sumo/assets/junction.nod.xml`
  - `backend/sumo/assets/junction.edg.xml`
  - `backend/sumo/assets/junction.con.xml`
- **Key Deliverables:**
  - Single-lane 4-way intersection geometry ($100\text{m}$ legs, $3.5\text{m}$ width, right-hand drive).
  - Procedural generation script calling `netconvert` to compile `junction.net.xml`.
- **Verification:** Automated test ensuring `netconvert` produces valid `junction.net.xml` with 4 approaches and 12 distinct turn connections.

---

### Phase 3: Traffic Demand Generator
- **Target Files:**
  - `backend/traffic/generator.py`
  - `backend/traffic/models.py`
- **Key Deliverables:**
  - Class `TrafficDemandGenerator(demand: TrafficDemand, seed: int, duration_s: float)`.
  - Deterministic Poisson arrival times per approach:
    $$\Delta t_k = -\frac{3600}{D_{\text{veh/h}}} \ln(U_k), \quad U_k \sim \text{Uniform}(0, 1)$$
  - Cyclic turn sequence assignment matching frontend: `[straight, right, left, straight, left, right]`.
- **Verification:** Test in `tests/test_demand_generator.py` asserting that identical seeds generate byte-for-byte identical arrival times and turns across runs.

---

### Phase 4: Signal Safety Supervisor
- **Target Files:**
  - `backend/controllers/safety_supervisor.py`
- **Key Deliverables:**
  - Single-vehicle conflict zone reservation interlock (`active_reservation_vehicle_id`).
  - Rear-bumper clearance verification before release.
  - Phase transition state machine: Green $\to$ Amber (3.0s) $\to$ All-Red ($\ge 2.0\text{s}$, held until zone is clear).
- **Verification:** Pytest test cases in `tests/test_safety_supervisor.py`:
  1. Never more than 1 vehicle in conflict zone.
  2. Next vehicle on same green approach held until leader clears.
  3. All-red extended if vehicle lingers in zone.

---

### Phase 5: Signal Controllers (Fixed-Time & Mamdani Fuzzy)
- **Target Files:**
  - `backend/controllers/base.py`
  - `backend/controllers/fixed_time.py`
  - `backend/controllers/fuzzy.py`
- **Key Deliverables:**
  - `FixedTimeController`: Sequential cyclic scheduling, $12\text{s}$ green per approach.
  - `MamdaniFuzzyController`: Pure NumPy 27-rule Mamdani FIS with Centroid defuzzification ($Q_{\text{active}}$, $Q_{\text{competing}}$, $W_{\text{max}} \to \Delta G$).
  - Urgency score and 45-second starvation override.
- **Verification:** Test suite in `tests/test_fuzzy_engine.py` verifying extreme cases (e.g., zero traffic $\to \Delta G = 0\text{s}$; high active + zero competing $\to \Delta G = 16\text{s}$; high competing wait $\to \Delta G = 0\text{s}$).

---

### Phase 6: TraCI Microscopic Runner & Metrics Collector
- **Target Files:**
  - `backend/sumo/runner.py`
  - `backend/metrics/collector.py`
- **Key Deliverables:**
  - `TraCISimulationRunner` operating at $\Delta t = 0.1\text{s}$ (10 Hz).
  - Trajectory extraction: $(x_m, y_m)$, $\text{heading\_deg}$, $\text{turn}$, $\text{approach}$.
  - Queue tracking (speed $\le 0.1\text{ m/s}$ behind stop line).
  - Stop delay and exit throughput collection.
- **Verification:** End-to-end simulation run producing 1,201 frames and validated `Metrics`.

---

### Phase 7: Service Layer & Background Job Execution
- **Target Files:**
  - `backend/services/job_repository.py`
  - `backend/services/simulation_service.py`
  - `backend/services/replay_service.py`
  - `backend/services/comparison_service.py`
- **Key Deliverables:**
  - Thread-safe job state machine: `queued` $\to$ `running` (with `progress`) $\to$ `succeeded` / `cancelled` / `failed`.
  - Idempotent cancellation handler polling `cancel_event` on each simulation step.
  - Cursor-based replay pagination ($100\text{ frames/page}$, zero-based frame index cursor).
  - Comparison service enforcing strict equality on network, duration, seed, and demand, returning HTTP 409 on mismatch.
- **Verification:** Test suite in `tests/test_comparison_service.py` verifying 409 conflict detection.

---

### Phase 8: FastAPI API Endpoints
- **Target Files:**
  - `backend/api/routers/simulations.py`
  - `backend/api/routers/replay.py`
  - `backend/api/routers/comparisons.py`
  - `backend/api/routers/analysis.py`
  - `backend/main.py`
- **Key Deliverables:**
  - All 8 REST endpoints mounted under `/api/v1`.
  - CORS middleware allowing `http://localhost:5173` (Vite dev server) and wildcard local origins.
- **Verification:** Integration tests using `httpx.AsyncClient` validating HTTP status codes, payloads, and cancellation.

---

### Phase 9: Automated Verification & Test Matrix
Run full verification suite:
```powershell
pytest -v --asyncio-mode=auto tests/
```
Ensure all test categories pass:
1. `test_contracts.py` (Wire schema conformance)
2. `test_safety_supervisor.py` (Conflict zone reservation & signal clearances)
3. `test_fuzzy_engine.py` (Fuzzy math, rule coverage, defuzzification)
4. `test_demand_generator.py` (Arrival schedules and determinism)
5. `test_comparison_service.py` (Equivalence and 409 rejections)
6. `test_api_integration.py` (HTTP client end-to-end flows)

---

## 4. Definition of Done for Claude Opus 4.6

The backend implementation is considered complete when:
1. `uvicorn backend.main:app --host 127.0.0.1 --port 8000` boots cleanly.
2. `POST /api/v1/simulations` accepts a `SimulationRequest`, runs SUMO TraCI, and succeeds.
3. `GET /api/v1/simulations/{id}/replay` returns all 1,201 frames paginated across 13 pages.
4. `POST /api/v1/comparisons` compares fixed vs. fuzzy runs and computes correct delta metrics.
5. All pytest suites pass with 100% green status.
6. The frontend in `Ai Project/` connects to `http://localhost:8000/api/v1` via `src/api/client.ts` with zero contract errors.
