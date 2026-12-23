# Traffic API v1

The local FastAPI service implements these routes under `/api/v1`. Simulation, replay and comparison use the SUMO backend. Video endpoints run local recorded-video analysis. [Wire schemas](../src/api/contracts.ts) specify required fields, enums, units, nullable values and terminal job payloads. [JSON Schema](./api-schemas.json) contains equivalent named schemas for non-TypeScript consumers.

| Method and path | Request | Success payload |
|---|---|---|
| POST /analysis-jobs | Multipart file `video`, optional JSON string `calibration`, optional `output_height` (720 or original) | 202 VideoAnalysisJob |
| POST /analysis-jobs/calibration/validate | Form field `calibration` with the JSON string | 200 `{"valid":true}` |
| GET /analysis-jobs/{id}/artifacts/{name} | Optional `inline=true` for preview | 200 completed run artifact |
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

The supported IDs are `junction-v1`, `plan-v1` and `ruleset-v1`. Use a null analysis ID for manual demand. To use video demand, pass the successful `analysis_job_id`, copy each rate in `result.observed_demand` unchanged, and explicitly provide nonnegative rates for every omitted direction. Unsupported or insufficient analyses return HTTP 409. A changed video-derived rate returns HTTP 422.

Calibrated video jobs add `result.traffic_measurements` with usable timestamp coverage and per-approach track and inbound counts, peak queued vehicles, peak stopped vehicles, and observed waiting vehicle-seconds. The measurement result omits unconfigured approaches. The optional `demand_exclusions` map explains each omitted direction, including coverage failures, with operator-readable text. The `calibration.json` artifact is available for jobs with calibration. See the [measurement contract](../../backend/docs/PHASE_4_2_CAMERA_MEASUREMENT.md).

Job creation or polling may return `{"source":"backend","id":"run1","status":"queued"}`. Poll while queued/running, stop at succeeded/failed/cancelled. Running progress is 0–1 or null when unknown. Cancellation is idempotent: return the current authoritative job, including an already finished job if completion won the race. Aborting a browser fetch only stops waiting. Do not retry job creation automatically.

Simulation creation accepts an optional `Idempotency-Key` header of 1–128 characters. Reusing the key with the same request returns the original job ID until server restart. A different request with the same key returns HTTP 409. Use the status endpoint for the job’s current state.

Demand is vehicles/hour. Stopped time counts inbound vehicles at or below 0.1 m/s. Mean stopped time divides stopped vehicle-seconds by scheduled arrivals and is null for zero arrivals. Mean queue uses actual observation seconds as denominator. Exits count SUMO trips completed by the horizon. Comparisons require completed Fixed-Time and Mamdani runs with identical arrivals, turns, network version, seed, video provenance and observation window. Incompatible runs return HTTP 409. Differences are Mamdani minus Fixed-Time. A zero baseline has no percentage change.

Replay is read after success. Frames have strictly increasing simulation timestamps across pages. Each frame is a full world snapshot. Stable vehicle IDs identify trajectories across samples; heading is degrees clockwise from north. Signals refer to inbound approaches. A null next_cursor ends the stream. Map world coordinates to the drawing using agreed network geometry; demo path distance is not a SUMO world coordinate.

All responses use JSON. HTTP failures use `{"error":{"code":"invalid_demand","message":"North demand must be nonnegative."}}`; use 404 for unknown IDs, 422 for invalid input, 409 for incompatible run state. A failed job is a successful status lookup with status failed and an error field. Configure origin policy, authentication, upload limits and storage lifecycle jointly before deployment.
