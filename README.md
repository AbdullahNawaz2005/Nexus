# Nexus

Nexus studies how fixed-time and Mamdani traffic signals behave at a simulated four-approach junction. It can build a scenario from manual demand or from inbound crossings measured in a calibrated recording. Both controllers run through the same SUMO network and safety supervisor.

## Install once

Use Python 3.12, Node.js 24, and SUMO with `netconvert` on PATH. The documented controller evaluations used SUMO 1.28.0. On Windows, run these commands from the repository root in PowerShell.

```powershell
cd backend
python -m venv .venv
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python -m pip install -r requirements.txt
& $python -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
& $python -m pip install -r requirements-vision.txt
New-Item -ItemType Directory -Force models | Out-Null
curl.exe --fail --location https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt -o models/yolo11n.pt
(Get-FileHash models/yolo11n.pt -Algorithm SHA256).Hash
sumo --version
netconvert --version
cd ../frontend
npm.cmd ci
```

The YOLO11n checkpoint SHA-256 should be `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`. The app runs locally after setup, including model inference and simulation. The initial dependency and checkpoint downloads require internet access.

## Start locally

From `backend` in one PowerShell terminal:

```powershell
$env:TRAFFIC_MODEL = (Resolve-Path 'models/yolo11n.pt').Path
$env:TRAFFIC_VISION_DEVICE = 'cpu'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

From `frontend` in a second terminal:

```powershell
$env:VITE_TRAFFIC_API_URL = 'http://127.0.0.1:8000/api/v1'
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [Nexus](http://127.0.0.1:5173/). The [API docs](http://127.0.0.1:8000/docs) provide an independent backend check. If SUMO is unavailable, set `SUMO_HOME` to its install directory and restart the backend.

## Deploy

The [Dockerfile](Dockerfile) builds the frontend, installs SUMO 1.28.0, and serves the app and API from one container. [render.yaml](render.yaml) describes it as a free Render web service. Simulation and comparison work there. Video analysis is turned off because inference needs more than the free plan's 512 MB of memory. Free services sleep when idle, and a restart clears stored runs.

## Demonstrate

1. Open **Simulation**, choose **Balanced Traffic**, set seed **42** and duration **120 s**, and select **Compare controllers**. Inspect both replays, then open **Results**. The same generated arrival schedule drives both runs.
2. For the recorded-video path, follow the [verified local video walkthrough](backend/docs/DEMONSTRATION.md). Upload the supplied overhead intersection MP4, import its matching calibration, and analyze it at the default 720p export. Open **Use in simulation** after reviewing the measured and unavailable directions. Explicitly enter manual rates for directions left blank. Run the matched comparison and inspect its provenance and metrics.
3. Switch to a manual preset to show that the manually configured workflow stays available. The app also has a **Demo** mode with clearly labeled sample data.

From `backend`, run `.\.venv\Scripts\python.exe -m pytest -q tests` after installing frontend dependencies. To include the optional pretrained-model smoke test, set `TRAFFIC_MODEL` and set `TRAFFIC_SMOKE_VIDEO` to the absolute path of an MP4 showing tracked vehicles. From `frontend`, run `npm.cmd test` and `npm.cmd run build`.

## Submission references

- [Architecture, algorithms and safety](backend/docs/SYSTEM_ARCHITECTURE.md)
- [Camera measurement and demand eligibility](backend/docs/PHASE_4_2_CAMERA_MEASUREMENT.md)
- [Nighttime measurement validation](backend/docs/NIGHTTIME_VALIDATION.md)
- [Archived Colab CPU and Tesla T4 benchmarks](backend/docs/PHASE_4_1_RECORDED_VIDEO.md)
- [Matched SUMO controller evaluation](backend/docs/evaluation/EVALUATION.md)
- [Viva guide](backend/docs/VIVA_GUIDE.md)
- [Final verification and evidence](backend/docs/VERIFICATION.md)
