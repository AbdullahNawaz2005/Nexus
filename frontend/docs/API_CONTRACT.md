# Traffic API v1

The local FastAPI service implements these routes under `/api/v1`. Real SUMO mode uses simulation, replay and comparison endpoints. Video endpoints return a deferred-feature status, and Demo mode uses local synthetic data. [Wire schemas](../src/api/contracts.ts) specify required fields, enums, units, nullable values and terminal job payloads. [JSON Schema](./api-schemas.json) contains equivalent named schemas for non-TypeScript consumers.

| Method and path | Request | Success payload |
|---|---|---|
| POST /analysis-jobs | multipart/form-data, file field `video` | 202 VideoAnalysisJob |
| GET /analysis-jobs/{id} | — | 200 VideoAnalysisJob |
| POST /analysis-jobs/{id}/cancel | empty | 200 VideoAnalysisJob |
| POST /simulations | SimulationRequest JSON | 202 SimulationStatus |
| GET /simulations/{id} | — | 200 SimulationStatus |
| POST /simulations/{id}/cancel | empty | 200 SimulationStatus |
| GET /simulations/{id}/replay?cursor=… | omit cursor on first page | 200 ReplayPage |
| POST /comparisons | {"fixed_run_id":"run1","adaptive_run_id":"run2"} | 200 ComparisonResult |

Example simulation request:

```json
{"network_id":"junction-v1","seed":42,"duration_s":120,"demand":{"north":300,"south":300,"east":300,"west":300},"controller":{"kind":"fixed_time","plan_id":"plan-v1"},"analysis_job_id":null}
```

The supported IDs are `junction-v1`, `plan-v1` and `ruleset-v1`. An analysis job ID records provenance. Use a null analysis ID for the current manual demand workflow. The explicit demand map is the final input including user edits.

Job creation or polling may return `{"source":"backend","id":"run1","status":"queued"}`. Poll while queued/running, stop at succeeded/failed/cancelled. Running progress is 0–1 or null when unknown. Cancellation is idempotent: return the current authoritative job, including an already finished job if completion won the race. Aborting a browser fetch only stops waiting. Do not retry job creation automatically.

Simulation creation accepts an optional `Idempotency-Key` header of 1–128 characters. Reusing the key with the same request returns the original job ID until server restart. A different request with the same key returns HTTP 409. Use the status endpoint for the job’s current state.

Demand is vehicles/hour. Stopped time counts inbound vehicles at or below 0.1 m/s. Mean stopped time divides stopped vehicle-seconds by scheduled arrivals and is null for zero arrivals. Mean queue uses actual observation seconds as denominator. Exits count SUMO trips completed by the horizon. Comparisons require completed Fixed-Time and Mamdani runs with identical arrivals, turns, network version, seed and observation window. Incompatible runs return HTTP 409. Differences are Mamdani minus Fixed-Time. A zero baseline has no percentage change.

Replay is read after success. Frames have strictly increasing simulation timestamps across pages. Each frame is a full world snapshot. Stable vehicle IDs identify trajectories across samples; heading is degrees clockwise from north. Signals refer to inbound approaches. A null next_cursor ends the stream. Map world coordinates to the drawing using agreed network geometry; demo path distance is not a SUMO world coordinate.

All responses use JSON. HTTP failures use `{"error":{"code":"invalid_demand","message":"North demand must be nonnegative."}}`; use 404 for unknown IDs, 422 for invalid input, 409 for incompatible run state. A failed job is a successful status lookup with status failed and an error field. Configure origin policy, authentication, upload limits and storage lifecycle jointly before deployment.
