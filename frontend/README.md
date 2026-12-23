# Nexus

React and TypeScript frontend for a local FastAPI and SUMO intersection. Use Node.js 24, Python 3.12 in the backend virtual environment, and SUMO and netconvert 1.28.0.

## Start both services

In one PowerShell session:

```powershell
cd backend
$env:SUMO_HOME = 'C:\Program Files (x86)\SUMO'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell session:

```powershell
cd frontend
npm ci
$env:VITE_TRAFFIC_API_URL = 'http://127.0.0.1:8000/api/v1'
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173/`. The live API defaults to `http://127.0.0.1:8000/api/v1`. Vite reads `VITE_TRAFFIC_API_URL` at startup or build time. The backend exposes OpenAPI at `http://127.0.0.1:8000/docs`. Set `TRAFFIC_CORS_ORIGINS` on the backend to add comma-separated exact frontend origins beyond local Vite addresses.

## Run and compare

1. Open **Simulation**. Choose a preset or enter four demand rates. Set the seed, duration and controller.
2. **Run SUMO** submits one controller. **Compare controllers** submits both with the same seed, demand and observation window. Each run uses the same deterministic schedule and turning assignments. The backend rechecks this schedule before returning a comparison.
3. Monitor the jobs from **Simulation** or **Results**. Each active job can be cancelled. **Replay Fixed-Time** and **Replay Mamdani** select the vehicle recordings when both are available.
4. Compare stopped time, mean queue, completed trips and hourly throughput in **Results**. Percentage differences are relative to Fixed-Time. The table omits undefined percentages. The replay controls use recorded SUMO timestamps, and the map focuses on the central intersection.

The tab remembers acknowledged job IDs, submission keys and mode through refresh. It rechecks the server before displaying restored results. Backend restarts clear its in-memory jobs. If a response is lost, **Retry submission** reuses the same key to recover an accepted job without creating a duplicate. Replay pages load on demand and are discarded when leaving Simulation.

**Video Analysis** uploads an MP4 to the local worker for tracking and optional calibrated measurement. Select **Use in simulation** when the report has eligible rates, then fill any blank approaches explicitly. See the [local walkthrough](../backend/docs/DEMONSTRATION.md).

## Verify

```powershell
npm run typecheck
npm test
npm run build
npm exec -- vite preview --host 127.0.0.1 --port 5173
```

See [API contract](docs/API_CONTRACT.md) for wire schemas. To reproduce the multi-seed evaluation, run `.\.venv\Scripts\python.exe -m backend.evaluate --workers 3` from the backend directory. See [evaluation report](../backend/docs/evaluation/EVALUATION.md). Dated Chromium checks and screenshots are under `qa/`.
