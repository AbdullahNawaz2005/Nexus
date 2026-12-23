# Nexus Backend

FastAPI backend for the Nexus intersection. Simulation, metrics and replay
come from SUMO over TraCI. The existing frontend demo can run independently.

## Start

```powershell
cd backend
$env:SUMO_HOME = 'C:\Program Files (x86)\SUMO'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Use SUMO and netconvert 1.28.0. If the existing virtual environment needs its
dependencies restored, run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
OpenAPI is at `http://127.0.0.1:8000/docs`. The API prefix is `/api/v1`.
Local Vite origins are allowed. Set `TRAFFIC_CORS_ORIGINS` to a comma-separated list of any additional exact origins.
See the [installation and demonstration walkthrough](../README.md) for the complete application at `http://127.0.0.1:5173/`.

| Method | Path under `/api/v1` | Result |
|---|---|---|
| POST | `/simulations` | 202 queued |
| GET | `/simulations/{job_id}` | Current job state |
| POST | `/simulations/{job_id}/cancel` | Final state after cancellation or completion |
| GET | `/simulations/{job_id}/replay?cursor=…` | Up to 100 full snapshots from a successful run |
| POST | `/comparisons` | Metrics from matched fixed-time and Mamdani runs |
| POST | `/analysis-jobs` | 202 job ID for a valid upload |
| POST | `/analysis-jobs/calibration/validate` | Validate a saved calibration before upload |
| GET | `/analysis-jobs/{job_id}` | Analysis state and progress |
| POST | `/analysis-jobs/{job_id}/cancel` | Cancel queued or running analysis |
| GET | `/analysis-jobs/{job_id}/artifacts/{name}` | Download a successful analysis artifact |

Send `junction-v1` with `fixed_time` and `plan-v1`, or `mamdani` and `ruleset-v1`.
Use `"analysis_job_id": null` for manual demand, or supply a successful calibrated analysis ID and its accepted rates. Enter explicit demand for unsupported directions. See the [measurement contract](docs/PHASE_4_2_CAMERA_MEASUREMENT.md). Jobs
run one at a time and job results and replay frames live in server memory until
restart. Each run uses a temporary directory that is removed after SUMO exits.
Requests are limited to 600 seconds and 20,000 expected arrivals. Use a single
Uvicorn worker for the in-memory registry. See [recorded video tracking](docs/PHASE_4_1_RECORDED_VIDEO.md) for optional inference setup.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest -q -s -p no:cacheprovider tests
```

The HTTP contract tests use Node.js with TypeScript stripping support and the
existing frontend project's installed dependencies. The SUMO tests compile the
junction and launch SUMO directly. See [implementation and measured results](docs/backend-planning/SUMO_VERIFICATION.md).

## Reproduce the scientific evaluation

```powershell
.\.venv\Scripts\python.exe -m backend.evaluate --workers 3
```

This runs matched schedules at 120 and 300 seconds across four nonzero demand
patterns and ten deterministic seeds, plus zero-demand controls. It writes
[evaluation.json](docs/evaluation/evaluation.json) and the
[evaluation report](docs/evaluation/EVALUATION.md). The same control and safety
loops execute with replay retention disabled for this command.
