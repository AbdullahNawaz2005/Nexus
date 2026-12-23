# Phase 4.2 camera calibration and traffic measurement

## Run from the browser

1. Open Video Analysis and choose an MP4 from a fixed camera. Seek to a clear preview frame and open **Camera calibration**.
2. Enter a camera ID and select **Capture preview frame**. Select the compass approach that vehicles enter from. Add polygon vertices around its inbound roadway in perimeter order. Leave a small gap between approaches and exclude outgoing lanes from each polygon. Set at least one approach. Repeat for each observable approach.
3. Add two points across the intended counting location and two across the stop location. Each segment must run inside its polygon. The arrows point inbound, toward the junction. Use **Reverse direction** to flip an arrow. Queue membership uses the upstream side of the stop line.
4. Select **Validate and save**. Geometry is stored in the current browser for that backend address. Use **Download saved calibration** to keep a portable copy. Import it on another device or after clearing storage. Confirm the clip uses the same camera, crop, orientation and view before enabling reuse. The pipeline checks display aspect ratio within 1% and relies on the operator to verify registration.
5. Select **Analyze MP4**. The annotated export defaults to 720p and never upscales a smaller source. **Original resolution** is available in the export selector. Review the annotated video and the per-approach result table, then download the run artifacts.

The point controls also work without the frame pointer. Enter normalized X and Y to add a point or select a numbered point to move it. The browser saves the most recently validated calibration. Export JSON to archive separate camera setups. Version 1 road polygons remain readable by the CLI as metadata.

## Measurement contract

- Geometry uses normalized coordinates of the upright displayed source. Inference uses upright source pixels independent of the export height. YOLO detections are filtered before ByteTrack, and exported tracks outside the valid regions are excluded. The assignment uses the bottom center of the clipped box as an estimated ground-contact point.
- Inbound counting requires observed movement across the **finite** counting segment, from its negative to its positive side. An image-space deadband handles line jitter. A track ID can contribute one inbound event per run. The event timestamp is the observed confirmation sample. Reverse movement, crossing the line extension, and tracks first observed downstream add no count. Track ID switches and fragmentation can still affect physical-vehicle counts.
- A track is stopped after its ground-contact point stays within the configured radius of its stationary anchor for at least the configured duration. Defaults are 0.3% of the display diagonal, 1 second, and a 0.75-second maximum gap. The anchor prevents small sustained changes from being treated as a stationary observation indefinitely.
- A queued vehicle is an observed stopped track on the upstream side of its stop line within the approach polygon. Queue length is a vehicle count. Peak queue and peak stopped count are maxima over valid sampled instants. The full set of stopped tracks can include stopped tracks downstream of the line.
- Waiting time accrues from actual presentation timestamp differences. Once a stop is confirmed, its observed interval is credited back to its anchor. Missing track observations, invalid timestamps, oversized time gaps, and exits from the calibrated region break continuity. Previously credited waiting time stays in the total. No time is imputed through gaps or after the final sighting. The total is in vehicle-seconds and per-track waits are in seconds.
- The video can still export using its existing nominal timestamp fallback. Measurement rows on fallback-timestamp samples are null and fallbacks between samples also break measurement continuity. Annotated frames show the latest measurement sample and label its timestamp.
- **analysis.json** contains the calibration snapshot, timestamp coverage, approach totals and per-track waits. **frames.jsonl** contains sampled observations, time series, vehicle states and crossing events. **calibration.json** saves the exact run calibration. **annotated.mp4** shows polygons, arrows, sampled ground-contact points and per-approach measurements. Unconfigured approaches are omitted from the measurement JSON. The review labels them separately from configured regions that produced no tracks. The report preserves the number of tracks per configured approach.
- These are fixed-camera image-space estimates of counts and time. Camera measurements supply possible scenario arrival rates. SUMO supplies the runtime queue, wait and occupancy inputs used by Mamdani and the safety supervisor.

## Why the archived run counted zero

The original calibration and outputs are preserved in `traffic-run-e635b446.zip` (SHA-256 `624f3086460cc18991d2c2be062ce87a87cb3fafd3ad657b663f223665b1d5a3`). The report contains 69 valid samples over a 13.805-second recording and 34 track IDs. Replaying the archived ground-contact paths gave zero in all four directions with the archived gates.

- North and South contained no tracked ground-contact observations, even when replaying the uncalibrated Phase 4.1 tracks through those polygons. Frames show vehicles, so this is missing tracking evidence.
- East had 417 sightings across 18 tracks. Their sampled paths stayed on one side of the gate.
- West had 189 sightings across 16 tracks. Track 181 changed sides of the finite line at about 12.64–12.80 seconds. Its first sighting was only about 0.000048 display diagonals upstream, inside the 0.001 diagonal jitter margin. A missed sample separated its later downstream confirmation. There is insufficient evidence to credit an inbound event under the count rule.

The underlying limitation is detector coverage, gate placement and clip timing. The reporting defect was that a region with zero track sightings appeared as four measured zeros. The revised review and overlay show it as unobserved. The pipeline also records actual usable timestamp intervals, skipping longer gaps and fallback boundaries before fitting demand. The original benchmark records retain their original values.

## Video demand eligibility

A clip needs at least 10 usable seconds and at least 90% usable coverage of the clip duration. At most 5% of sampled timestamps may be invalid. Usable time sums positive differences between successive valid samples, each at most the smaller of one second and the configured gap. A timestamp fallback breaks the interval even if it occurred on a frame that was not sampled. Each accepted direction needs at least two confirmed inbound track crossings and a consistent track count. Rates are crossings × 3,600 / usable seconds, rounded to two decimals.

These thresholds are project admission rules for illustrative scenarios. They do not establish accuracy. Missing directions and observed zeros have no inferred rate. Enter explicit manual values for those directions, or choose a wholly manual scenario. Queue and wait estimates are useful for footage review. The simulator creates a new deterministic scenario and computes its own queue and wait observations. See the [local demonstration](DEMONSTRATION.md) for verified settings.

## Phase 4.2 implementation verification

On 2026-11-27 the full backend suite passed 136 tests and skipped the optional real-model smoke test. Coverage includes invalid geometry, all four approaches, reverse and repeated crossings, line extensions, out-of-region filtering, stop and queue state, irregular and fallback timestamps, and identical fixture observations across export resolutions. The worker test also confirmed that calibrated results cannot supply simulation demand.

All 25 frontend tests passed and the production build succeeded. Chromium exercised the calibration editor at 1440 × 900 and 390 × 844 and played a verified annotated export produced by the real media worker with deterministic test detections. The browser run verified the editor and artifact workflow. Ground-truth accuracy on recorded traffic requires the Colab validation below.

## Next Colab validation

1. Upload `traffic-ai-final-vision-source.zip` to the updated [Colab notebook](PHASE_4_1_COLAB.ipynb), or point `BACKEND_DIR` to the backend directory in a mounted checkout. Select a Tesla T4 runtime and run the dependency and checkpoint cells. Use an actual fixed-camera clip with visible inbound crossings and stop episodes. Use the original Phase 4.1 clip for benchmark repeatability, and use it for measurement validation only if its view meets those conditions.
2. Draw and export a v2 calibration against that clip before uploading it. Save manual labels independently of the output. Record inbound direction and crossing times per vehicle, per-approach queue counts at chosen timestamps, and observed stop start/end times. Include a reverse crossing, a roadway-edge case and occlusion if the footage contains them. Preserve trackable and ambiguous labels so they can be reviewed separately.
3. Set `DEVICE = 'cuda'`, `CALIBRATION_JSON` to the uploaded JSON path, and `RUNS = 3` for repeated pairs. The notebook runs preflight, alternates the export order and bundles the results. The equivalent commands below use fresh output paths from the directory containing the Python `backend` package. Adjust the input and model paths for your session.

   ```bash
   python -m backend.vision preflight recording.mp4 runs/preflight --model models/yolo11n.pt --device cuda --calibration calibration.json
   python -m backend.vision analyze recording.mp4 runs/720p --model models/yolo11n.pt --device cuda --calibration calibration.json --image-size 416 --confidence 0.10 --rate 5
   python -m backend.vision analyze recording.mp4 runs/original --model models/yolo11n.pt --device cuda --calibration calibration.json --image-size 416 --confidence 0.10 --rate 5 --output-height original
   sha256sum recording.mp4 calibration.json runs/{720p,original}/frames.jsonl
   cmp runs/720p/frames.jsonl runs/original/frames.jsonl
   ```

4. Confirm `analysis.json` reports `cuda:0`, Tesla T4, the expected model hash and the chosen calibration. Record warnings and timestamp coverage. Review line arrows, ground-contact assignments and overlay alignment in both exports. If frame observations differ, inspect the first differing sample and retain both outputs.
5. Compare to manual labels. Report counts and absolute count error by approach, crossing matches/misses/extras with a stated timestamp tolerance, mean absolute queue error at the labeled sample times, and absolute waiting error for matched tracks with sufficient visibility. Record the number of observations in each comparison and describe ambiguous matches. A clip with no events or no stops cannot validate the corresponding measure. Archive labels, calibration, outputs, environment and commands together. Run at least three separately timed pairs in alternating order before making a repeatability claim.

The Phase 4.1 Tesla T4 result is documented separately. The final local demonstration verifies the software path. Labeled evaluation is still needed to quantify camera measurement accuracy.
