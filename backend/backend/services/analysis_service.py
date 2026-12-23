"""Single-worker analysis queue. Each job owns an isolated inference subprocess."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import logging
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import RLock
from uuid import uuid4

from backend.core.exceptions import BackendError, NotFoundError
from backend.schemas.models import (
    VideoAnalysisJobQueued,
    VideoAnalysisJobRunning,
    VideoAnalysisJobSucceeded,
    VideoAnalysisJobFailed,
    VideoAnalysisJobCancelled,
    VideoAnalysisResult,
    TrafficMeasurementResult,
    ErrorDetail,
)


from backend.services.video_demand import assess_demand
from backend.vision.engine import DEFAULT_IMAGE_SIZE

logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self):
        self.temp = TemporaryDirectory(prefix="traffic-video-")
        self.root = Path(self.temp.name)
        self.closing = False
        self.jobs = {}
        self.processes = {}
        self.lock = RLock()
        self.pool = ThreadPoolExecutor(1, thread_name_prefix="video")
        self.limit = int(float(os.getenv("TRAFFIC_VIDEO_MAX_MB", "250")) * 1024**2)

    def get(self, key):
        with self.lock:
            return self.jobs.get(key)

    def submit(self, video, calibration=None, output_height=None):
        if os.getenv("TRAFFIC_VISION_ENABLED", "1") == "0":
            raise BackendError(
                "analysis_unavailable",
                "Video analysis is turned off on this hosted version. Run Nexus locally to analyze recordings.",
                503,
            )
        key = uuid4().hex
        directory = self.root / key
        directory.mkdir()
        try:
            size = 0
            with (directory / "input.mp4").open("wb") as f:
                while chunk := video.file.read(1024**2):
                    size += len(chunk)
                    if size > self.limit:
                        raise BackendError(
                            "too_large", "MP4 exceeds configured size limit", 413
                        )
                    f.write(chunk)
            if not size:
                raise BackendError("empty_file", "Uploaded file is empty", 400)
            if Path(video.filename or "").suffix.lower() != ".mp4":
                raise BackendError("unsupported_media", "Choose a recorded MP4", 415)
            if calibration is not None:
                (directory / "calibration.json").write_text(json.dumps(calibration), encoding="utf-8")
            queued = VideoAnalysisJobQueued(id=key)
            with self.lock:
                if self.closing:
                    raise BackendError(
                        "analysis_unavailable", "Analysis service is shutting down", 503
                    )
                self.jobs[key] = queued
                try:
                    self.pool.submit(self._work, key, directory, output_height)
                except RuntimeError:
                    self.jobs.pop(key)
                    raise
            return queued
        except BaseException:
            shutil.rmtree(directory)
            raise

    def _work(self, key, directory, output_height=None):
        final = None
        try:
            with self.lock:
                if self.jobs[key].status == "cancelled":
                    return
                model = Path(os.getenv("TRAFFIC_MODEL", "models/yolo11n.pt")).resolve()
                if not model.is_file():
                    raise FileNotFoundError(
                        "Local checkpoint unavailable; configure TRAFFIC_MODEL"
                    )
                args = [
                    os.getenv("TRAFFIC_VISION_PYTHON", sys.executable),
                    "-m",
                    "backend.vision",
                    "analyze",
                    str(directory / "input.mp4"),
                    str(directory / "result"),
                    "--model",
                    str(model),
                    "--device",
                    os.getenv("TRAFFIC_VISION_DEVICE", "cpu"),
                    "--image-size",
                    os.getenv("TRAFFIC_VISION_IMAGE_SIZE", str(DEFAULT_IMAGE_SIZE)),
                    "--confidence",
                    os.getenv("TRAFFIC_VISION_CONFIDENCE", "0.1"),
                    "--rate",
                    os.getenv("TRAFFIC_VISION_RATE", "5"),
                    "--max-duration",
                    os.getenv("TRAFFIC_VIDEO_MAX_DURATION", "600"),
                    "--max-mb",
                    str(self.limit / 1024**2),
                ]
                output_height = output_height or os.getenv("TRAFFIC_VISION_OUTPUT_HEIGHT")
                if output_height:
                    args.extend(["--output-height", output_height])
                calibration = directory / "calibration.json"
                if calibration.is_file():
                    args.extend(["--calibration", str(calibration)])
                proc = subprocess.Popen(
                    args,
                    cwd=Path(__file__).resolve().parents[2],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf8",
                    errors="replace",
                )
                self.processes[key] = proc
                self.jobs[key] = VideoAnalysisJobRunning(id=key, progress=0.0)
            last = ""
            with proc, proc.stdout:
                for line in proc.stdout:
                    last = line.strip() or last
                    try:
                        progress = json.loads(line)["progress"]
                    except (ValueError, TypeError, KeyError):
                        continue
                    with self.lock:
                        if self.jobs[key].status == "running":
                            self.jobs[key] = VideoAnalysisJobRunning(
                                id=key, progress=progress
                            )
                if proc.wait():
                    raise ValueError(last[-500:] or "Inference worker failed")
            data = json.loads(
                (directory / "result/analysis.json").read_text(encoding="utf8")
            )
            duration = data["video"]["duration_s"]
            measured = data.get("traffic_measurements")
            result_fields = {}
            if measured is not None:
                measurements = TrafficMeasurementResult.model_validate(measured)
                rates, exclusions = assess_demand(duration, measurements)
                result_fields = dict(
                    traffic_measurements=measurements, observed_demand=rates,
                    demand_exclusions=exclusions,
                )
            final = VideoAnalysisJobSucceeded(
                id=key,
                result=VideoAnalysisResult(
                    duration_s=duration,
                    unique_vehicles=data["unique_observed_tracks"],
                    **result_fields,
                ),
            )
        except Exception as exc:
            final = VideoAnalysisJobFailed(
                id=key,
                error=ErrorDetail(
                    code="analysis_unavailable"
                    if isinstance(exc, FileNotFoundError)
                    else "analysis_failed",
                    message=str(exc),
                ),
            )
        finally:
            with self.lock:
                self.processes.pop(key, None)
                (directory / "input.mp4").unlink(missing_ok=True)
                (directory / "calibration.json").unlink(missing_ok=True)
                if final is not None and self.jobs[key].status != "cancelled":
                    self.jobs[key] = final
                if self.jobs[key].status != "succeeded":
                    shutil.rmtree(directory, ignore_errors=True)

    def cancel(self, key):
        with self.lock:
            job = self.jobs.get(key)
            if job is None:
                raise NotFoundError("Analysis job not found")
            if job.status in ("queued", "running"):
                self.jobs[key] = VideoAnalysisJobCancelled(id=key)
                proc = self.processes.get(key)
                if proc and proc.poll() is None:
                    try:
                        proc.terminate()
                    except OSError:
                        if proc.poll() is None:
                            logger.exception("Could not terminate video worker")
                if job.status == "queued":
                    shutil.rmtree(self.root / key, ignore_errors=True)
            return self.jobs[key]

    def shutdown(self):
        with self.lock:
            self.closing = True
            for key in self.jobs:
                self.cancel(key)
        self.pool.shutdown(wait=True)
        self.temp.cleanup()
