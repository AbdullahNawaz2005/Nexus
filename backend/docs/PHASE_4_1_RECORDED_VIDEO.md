# Phase 4.1 recorded-video vehicle tracking

## Architecture

FastAPI starts one analysis queue alongside the established SUMO service. The existing upload, status, and cancel routes expose the existing job states. Each job copies its MP4 to a UUID-named temporary directory and starts the same CLI used locally and in Colab. The subprocess owns its detector, tracker, decoder, and encoder. Failed and cancelled jobs release their files. Completed API artifacts live until server shutdown. Use the CLI for persistent output.

PyAV decodes the first video stream. YOLO filters for the four road vehicle classes and ByteTrack updates on selected frames. Frame observations stream to JSON Lines. The H.264 export is completely decoded and checked before a staged output directory is published. The browser analysis screen submits and polls jobs and links to their files. The server is intended for trusted local demonstrations.

The public result still contains `duration_s`, `unique_vehicles`, and `observed_demand`. The legacy `unique_vehicles` field carries the number of observed track IDs. Phase 4.1 left `observed_demand` empty. The [current adapter](PHASE_4_2_CAMERA_MEASUREMENT.md) supplies eligible rates for calibrated analyses. Manual and demo simulations use their established inputs.

## Setup

Use a separate Python 3.12 environment for vision. From the backend directory, the following PowerShell commands install an example CPU torch pair explicitly. Validate the pair on the demonstration host with preflight.

```powershell
$visionDir = Join-Path $env:LOCALAPPDATA 'nexus/vision-venv'
py -3.12 -m venv $visionDir
$visionPython = Join-Path $visionDir 'Scripts/python.exe'
& $visionPython -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
& $visionPython -m pip install -r requirements-vision.txt
New-Item -ItemType Directory -Force models | Out-Null
curl.exe --fail --location https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt -o models/yolo11n.pt
(Get-FileHash models/yolo11n.pt -Algorithm SHA256).Hash
```

The released YOLO11 nano detection checkpoint is `yolo11n.pt` from v8.3.0. Its downloaded 5,613,764-byte file was verified as SHA-256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`. Use trusted checkpoints. The implementation selects by the loaded model's labels. The official COCO mapping is car 2, motorcycle 3, bus 5, and truck 7. [Checkpoint release](https://github.com/ultralytics/assets/releases/tag/v8.3.0) · [COCO class map](https://github.com/ultralytics/ultralytics/blob/v8.3.230/ultralytics/cfg/datasets/coco.yaml)

Ultralytics 8.3.230 and the media and tracker dependencies are pinned in `requirements-vision.txt`. Artifact metadata records the package versions, checkpoint hash, and class mapping used in the run. Ultralytics publishes the implementation under AGPL-3.0 and offers Enterprise licensing. Review the pretrained model and distribution terms before shipping. [Source license](https://github.com/ultralytics/ultralytics/blob/v8.3.230/LICENSE) · [Licensing terms](https://www.ultralytics.com/license)

## Local and offline commands

Run from backend with a trusted local checkpoint and new output paths.

```powershell
& $visionPython -m backend.vision preflight recording.mp4 vision-output/preflight --model models/yolo11n.pt --device cpu
& $visionPython -m backend.vision analyze recording.mp4 vision-output/demo --model models/yolo11n.pt --device cpu --image-size 416 --confidence 0.10 --rate 5
& $visionPython -m backend.vision benchmark recording.mp4 vision-output/bench-source --model models/yolo11n.pt --device cpu --image-size 416 --confidence 0.10 --rate 5 --output-height original
& $visionPython -m backend.vision benchmark recording.mp4 vision-output/bench-720p --model models/yolo11n.pt --device cpu --image-size 416 --confidence 0.10 --rate 5 --output-height 720
```

Preflight checks dependencies, destination writability, the first decoded frame, encoder availability, checkpoint labels, and a model forward pass. A complete run checks the whole clip. After setup the worker uses local assets with Ultralytics online mode and automatic package installation disabled.

To use the browser, start the existing backend with the environment below and open the frontend's Video Analysis page.

```powershell
$env:TRAFFIC_VISION_PYTHON = $visionPython
$env:TRAFFIC_MODEL = (Resolve-Path models/yolo11n.pt).Path
$env:TRAFFIC_VISION_DEVICE = 'cpu'
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Optional worker settings are `TRAFFIC_VISION_IMAGE_SIZE`, `TRAFFIC_VISION_CONFIDENCE`, `TRAFFIC_VISION_RATE`, `TRAFFIC_VIDEO_MAX_MB`, and `TRAFFIC_VIDEO_MAX_DURATION`. The historical phase used 416 square pixels. Current defaults are 640 inference size, 0.10 confidence, 5 samples/s, 250 MiB, and 600 seconds. The upload copy checks the byte limit after multipart reception. The source must have an MP4 file-type header and a video stream with a valid average rate up to 240 FPS. The largest supported pixel area is 4096 × 2160. The worker uses fixed paths and disables external MP4 data references. The [nighttime validation](NIGHTTIME_VALIDATION.md) documents the current inference and association settings.

Annotated export defaults to a 720-pixel height cap. Choose **Original resolution** in Video Analysis or pass `--output-height original` on the CLI. The CLI also accepts even heights from 2 to 4096. FastAPI uses `TRAFFIC_VISION_OUTPUT_HEIGHT` for clients that omit the export choice. Scaling uses the upright image, never upscales a smaller recording, and preserves display aspect ratio. A 16:9 4K landscape recording exports at 1280 × 720. Portrait footage keeps its portrait proportions.

## Timestamps, tracking, and artifacts

Elapsed time comes from presentation timestamps normalized to the first frame. Missing, nonfinite, repeated, or backward timestamps advance by one nominal frame interval. The summary counts fallbacks. The export keeps the video frame sequence and aspect ratio, applies right-angle display rotations to the pixels, and omits audio. Boxes appear on sampled frames. The running count and timestamp appear throughout. Odd-size exports can require an H.264 player that supports yuv444p.

Sampling takes the first available frame at or after each requested interval and caps the rate at nominal input FPS. ByteTrack advances once per sampled frame, including empty detections. The high, low, new, and matching thresholds are 0.25, 0.10, 0.25, and 0.8. The archived benchmark used score fusion. The current tracker keeps confidence tiers for admission and uses overlap-only association. The 30-frame buffer is defined at 30 FPS and scales to five lost updates at 5 samples/s. With irregularly spaced frames its elapsed-time lifespan is approximate. Occlusion, camera angle, lighting, small objects, and sparse sampling can lose or switch IDs. IDs are scoped to one analysis, and one physical vehicle can produce multiple IDs. Observed IDs alone cannot establish an arrivals-per-hour estimate.

| File | Content |
|---|---|
| `analysis.json` | Schema version, video metadata, model and tracker parameters, environment, device, warnings, benchmark, track counts, and final track lifetimes |
| `frames.jsonl` | One object per sampled frame, with zero-based frame index, elapsed time, detections, and track observations |
| `annotated.mp4` | Verified H.264 video with vehicle class, box, track ID, running count, and timestamp overlays |

This example shows one detection and its matching track.

```json
{"frame_index":5,"timestamp_s":0.2,"detections":[{"vehicle_class":"car","confidence":0.87,"xyxy":[12,19,119,81]}],"tracks":[{"track_id":1,"vehicle_class":"car","confidence":0.87,"xyxy":[12,19,119,81],"first_s":0.2,"last_s":0.2}]}
```

Boxes are in upright source pixels. `observation_width` and `observation_height` define their coordinate space. The output dimensions are recorded separately. A scaled export resizes the overlays for display, and the sampled frames still reach inference at the original upright size. A frame's `last_s` records the current sighting. The summary reports each ID's final sighting and assigns each ID to its first observed class.

## Hardware and benchmarking

The Quadro M1200 may lack support in recent PyTorch CUDA wheels. Start with CPU on the Dell. Both auto and CUDA selection run an actual YOLO forward pass and synchronize the device before choosing CUDA. Unsupported initialization is reported and falls back to CPU. A failure later during processing fails the job.

The [Colab notebook](PHASE_4_1_COLAB.ipynb) uses the same CLI. Open it in Colab and upload the Phase 4.1 source ZIP or use a mounted checkout. It keeps the runtime's torch and torchvision pair, verifies the checkpoint, runs preflight, and exports the annotated video and JSON. Select a GPU runtime if available. Each measurement reports the device actually selected.

For repeatability retain the input, model hash, settings and runtime versions, and run three fresh output directories. Effective FPS divides processed frames by wall time including initialization, decode, encode and export verification. Mean detection latency includes the detector call and transferring results to the host. Mean tracking latency includes detection filtering and ByteTrack. Device memory is peak allocated PyTorch CUDA tensor memory. It excludes driver and other-process memory. Process memory includes sampled RSS and the OS high-water mark where measurable.

### Stage profiling and the first Colab run

The supplied Colab CPU run processed 69 samples and observed 45 track IDs in a 13.81-second 4K clip. The wall time was 185.46 seconds, about 0.37 processed samples/s. Detection averaged 104.90 ms and tracking 4.14 ms, accounting for approximately 7.24 and 0.29 seconds. The resulting 177.94 seconds, about 96% of wall time, were outside those two timers. The former pipeline converted, annotated, encoded, and verified every output frame at source size. Decode, pixel conversion, encoding, and re-decoding are therefore candidates to measure. The old result cannot establish their individual costs.

`benchmark.stage_wall_s` now reports source open, decode and demux, model and encoder availability setup, pixel conversion and rotation, sampled output resizing, inference, tracking, annotation, frame JSON writing, encode and mux including encoder flush, and full export verification. On unsampled frames the reduced-size conversion includes resizing in `pixel_conversion_s`. Detector time includes retrieving boxes on the host. `unattributed_s` is the residual inside the reported wall interval. The interval excludes final summary publication and subprocess startup, and the stage figures describe elapsed wall time spent in those calls.

In Colab, upload the updated notebook and ZIP and use the original clip, CPU, checkpoint, image size, confidence, and sampling rate. Run at least three paired source-size and 720p exports in the same runtime. The notebook alternates their order across repeats. Compare total time, stage totals, and RAM. Check processed frame counts, exact frame observations when reproducible, track IDs, overlay alignment, and MP4 duration. Changes in observed track counts are not accuracy measurements. If testing CUDA, report it as a separate experiment and record the actual selected device.

A local profiling check used a 12-frame 3840 × 2160 synthetic clip at 10 fps, fake inference, and one run per output size in source-first order. The source-size run reported 1.54 seconds wall and 1.15 seconds in encode/mux. The 720p run reported 0.46 seconds wall and 0.16 seconds in encode/mux. The exported frame observations matched byte-for-byte. This check demonstrates the instrumentation and geometry on that fixture. It establishes no real-model speedup, accuracy change, or Dell GPU result.

### Verified Colab GPU benchmark

Google Colab ran one paired export benchmark on an **NVIDIA Tesla T4**. The workspace archive `traffic-run-36a767c0.zip` contains both GPU runs. The earlier 4K CPU run in `traffic-run-883bbfd8.zip` is a historical baseline.

| Run | Wall time | Mean detection | Encode/mux |
|---|---:|---:|---:|
| Original CPU 4K | 185.46 s | 104.90 ms | Uninstrumented |
| Tesla T4, original 4K export | 162.62 s | 14.40 ms | 129.91 s |
| Tesla T4, 720p export | 41.27 s | 14.23 ms | 13.10 s |

Both GPU runs processed **69 frames** and reported **45 observed track IDs**. The two `frames.jsonl` files matched byte-for-byte and shared SHA-256 `5b7b8a6a616587f47c2cafb5ec51a80b06de8e63b0a3ea14cd80c63e4cbd9c71`. Both GPU runs completed with **zero runtime warnings**. The historical CPU run recorded a CUDA-unavailable fallback.

This is a single paired GPU observation. The data does not establish repeatability, variance, or an accuracy estimate. The CPU and GPU wall times come from separate runs.

### Road-region calibration for Phase 4.2

The CLI accepts `--calibration road.json`. It validates and attaches the metadata to preflight and `analysis.json`. Version 1 files are metadata-only. [Phase 4.2](PHASE_4_2_CAMERA_MEASUREMENT.md) supports version 2 files for calibrated measurement. Coordinates use the same upright source reference as the exported observations, normalized by width and height. Draw regions against a reference image from the exact fixed camera setup. Include the camera identity and use distinct local region IDs.

```json
{
  "schema_version": 1,
  "coordinate_space": "upright_normalized",
  "camera_id": "example-camera",
  "regions": [
    {"id": "example-road", "polygon": [[0.15, 0.45], [0.8, 0.45], [0.95, 0.9], [0.1, 0.9]]}
  ]
}
```

This is an illustrative region, not a calibration for a real camera. Use simple, non-self-crossing polygons and verify them visually. Phase 4.2 provides a fixed-camera reference-frame workflow. Labeled evaluation under occlusion and perspective changes is still pending.

## Testing and Phase 4.2

Local verification on 2026-11-23 used the existing backend environment with media packages loaded from a separate interpreter environment. The full backend run recorded 102 passes, one skipped real-model smoke test, and one Starlette deprecation warning. The frontend build and 24 tests passed. Chromium exercised the real missing-checkpoint response and fixture-backed success, download links and cancellation. The 390 × 844 layout fit the viewport.

From backend, run the core suite in the established backend environment and the media tests with the vision interpreter. Install pytest explicitly in the vision environment if needed. The optional smoke test needs a clip with visible vehicles in successive sampled frames.

```powershell
python -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP/traffic-core-$PID" tests
& $visionPython -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP/traffic-media-$PID" tests/test_video_pipeline.py
$env:TRAFFIC_MODEL = (Resolve-Path models/yolo11n.pt).Path
$env:TRAFFIC_SMOKE_VIDEO = (Resolve-Path recording.mp4).Path
& $visionPython -m pytest -q -k real_vehicle_smoke tests/test_video_pipeline.py
```

See [Phase 4.2 camera calibration and traffic measurement](PHASE_4_2_CAMERA_MEASUREMENT.md) for the implemented measurement workflow and the next Colab validation.
