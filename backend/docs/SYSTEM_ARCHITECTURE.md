# Nexus system architecture

```mermaid
flowchart LR
    UI[React workspace] --> API[FastAPI]
    API --> V[Local MP4 worker]
    V --> Y[YOLO11n and ByteTrack]
    Y --> M[Calibrated tracks and timestamps]
    M --> A[Demand assessment]
    A --> D[Four directional rates]
    UI -->|Manual rates| D
    D --> G[Seeded arrival schedule]
    G --> S[SUMO via TraCI]
    S --> C[Fixed-Time or Mamdani]
    C --> H[Safety supervisor]
    H --> S
    S --> R[Replay and matched results]
    R --> UI
```

FastAPI keeps independent single-worker queues for recorded-video jobs and SUMO runs. The video worker runs in an isolated subprocess and publishes the verified MP4 and JSON artifacts together. Completed job records and browser-downloadable artifacts live for the server session. Browser storage holds the calibration and session selections. Saved JSON and video downloads are portable.

## Video and demand

The worker decodes upright video with PyAV and samples presentation timestamps, using 5 samples/s by default. Pretrained YOLO11n supplies car, motorcycle, bus and truck detections. The default inference size is 640. With suitable roadway polygons, the worker batches padded roadway crops and projects boxes back to source pixels. Uncalibrated or large-area layouts use full-frame inference. The box bottom center determines which polygon owns a detection before ByteTrack associates it. Track admission keeps its confidence tiers. Association uses predicted box overlap, and IDs are local to a video job. The default 720p export changes the annotated pixels. Calibrated geometry uses the upright source coordinates.

Counting uses the negative-to-positive crossing of a finite line, a jitter margin and one credited crossing per track ID. Stopped time uses an image-space stationary anchor, a configurable radius and a minimum observed dwell. A stopped track upstream of the stop line contributes to the queue. Timestamp gaps and missing observations end an episode. Queue length is reported in vehicle units and cumulative waiting is in vehicle-seconds. Projected image movement cannot establish physical speeds.

The demand adapter uses only directions that pass the timestamp and crossing thresholds. The estimate is crossings × 3,600 / usable seconds, expressed in vehicles/hour. The browser requires manual completion for directions with inadequate evidence. The simulation admission path recomputes the approved rates and rejects attempted edits to video-derived values. Video queues and waits remain display measurements.

## Simulation and controllers

Traffic generation uses exponential inter-arrival times per approach, which model a constant-rate Poisson arrival process. Each approach has a reproducible random stream derived from the submitted seed. A deterministic turn cycle supplies left, straight and right movements. This deliberately models a standard junction and turn assumptions. It does not replay individual observed vehicles, queues, or turning proportions.

Fixed-Time follows its configured approach order. The browser's Mamdani controller uses `ruleset-v1`. It evaluates the current queue, maximum competing queue, and longest competing consecutive stop time. Triangular and trapezoidal memberships allow a measurement to belong to more than one linguistic set. The 27 green-extension rules use minimum for conjunction and implication, maximum for aggregation, and centroid defuzzification to calculate an extension from 0 to 16 seconds. This is added to an 8-second base green with a 24-second maximum for the request. Nine separate fuzzy priority rules rank the alternatives by queue and wait. Ties follow the established compass order.

Examples include:

| Active queue | Competing queue | Competing wait | Extension |
|---|---|---|---|
| Low | High | Long | Zero |
| Medium | Medium | Short | Medium |
| High | Low | Short | Long |

All rule labels and membership breakpoints are in [fuzzy.py](../backend/controllers/fuzzy.py). Existing experimental retention and fairness variants and their independent evidence are documented in [Phase 3.2A](PHASE_3_2A_RETENTION.md) and [Phase 3.2B](PHASE_3_2B_FAIR_SELECTION.md).

## Safety and comparison

Both controllers ask the same supervisor for transitions. It permits one authorized approach, enforces 3 seconds of amber and at least 2 seconds of all-red, and holds all-red while the conflict zone or its reservation is occupied. Each admission needs the single-vehicle reservation. SUMO observations drive these guards. Camera measurements feed the offline scenario's arrival rates only.

A comparison requires matching network, demand, seed, duration, video provenance, SUMO version, network hash and arrival schedule. Results include inbound stopped seconds per scheduled arrival, mean stopped queue, completed trips, and completed trips per simulation hour. An undefined denominator is shown as unavailable. The [matched SUMO study](evaluation/EVALUATION.md) documents 82 historical pairs and their scope. The [Colab benchmark](PHASE_4_1_RECORDED_VIDEO.md) reports observed media runtimes separately from traffic model evaluation.
