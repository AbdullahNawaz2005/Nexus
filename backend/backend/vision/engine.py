"""Local checkpoints only. Optional dependencies are imported inside the worker."""

import hashlib
import math
import os
import time
from types import SimpleNamespace
from importlib.metadata import version

CLASSES = {"car", "motorcycle", "bus", "truck"}
DEFAULT_IMAGE_SIZE = 640
TRACKER = dict(
    track_high_thresh=0.25,
    track_low_thresh=0.1,
    new_track_thresh=0.25,
    track_buffer=30,
    match_thresh=0.8,
    # Keep ByteTrack's confidence tiers for admission. Using confidence again
    # in the overlap cost can make a dim track mathematically unconfirmable.
    fuse_score=False,
)


def roadway_crops(regions, width, height):
    """Use one padded, equal-size crop per approach so YOLO can batch them."""
    if not regions:
        return ()
    bounds = []
    for name, region in regions.items():
        xs, ys = zip(*region["polygon"])
        bounds.append((
            name, math.floor(min(xs) * width), math.floor(min(ys) * height),
            math.ceil(max(xs) * width), math.ceil(max(ys) * height),
        ))
    padding = 2 * max(8, round(0.025 * max(width, height)))
    crop_width = min(width, max(right - left for _, left, _, right, _ in bounds) + padding)
    crop_height = min(height, max(bottom - top for _, _, top, _, bottom in bounds) + padding)
    if (max(crop_width, crop_height) >= 0.8 * max(width, height)
            or len(bounds) * crop_width * crop_height >= width * height):
        return ()
    crops = []
    for name, left, top, right, bottom in bounds:
        x = max(0, min(width - crop_width, (left + right - crop_width) // 2))
        y = max(0, min(height - crop_height, (top + bottom - crop_height) // 2))
        crops.append((name, x, y, x + crop_width, y + crop_height))
    return tuple(crops)


def select_device(requested, probe, warnings):
    if requested != "cpu":
        try:
            probe("cuda:0")
            return "cuda:0"
        except (RuntimeError, AssertionError, ValueError, OSError) as exc:
            warnings.append(f"CUDA probe failed ({exc}); using CPU")
    probe("cpu")
    return "cpu"


class Engine:
    def __init__(self, checkpoint, device, size, confidence, rate):
        if not checkpoint.is_file() or checkpoint.suffix.lower() != ".pt":
            raise ValueError(
                "Local .pt checkpoint required; install it before offline use"
            )
        os.environ["YOLO_OFFLINE"] = "true"
        os.environ["YOLO_AUTOINSTALL"] = "false"
        import numpy as np
        import torch
        from ultralytics import YOLO
        from ultralytics.trackers.byte_tracker import BYTETracker

        local_checkpoint = str(checkpoint.resolve())
        self.model = YOLO(local_checkpoint, task="detect")
        self.names = self.model.names
        self.ids = [i for i, name in self.names.items() if name in CLASSES]
        if {self.names[i] for i in self.ids} != CLASSES:
            raise ValueError("Checkpoint lacks required COCO vehicle labels")
        self.settings = dict(
            imgsz=size,
            conf=confidence,
            classes=self.ids,
            verbose=False,
            save=False,
            half=False,
            rect=False,
        )
        self.warnings = []

        def probe(target):
            if target.startswith("cuda") and not torch.cuda.is_available():
                raise RuntimeError("CUDA unavailable")
            try:
                self.model.predict(
                    np.zeros((size, size, 3), dtype=np.uint8),
                    device=target,
                    **self.settings,
                )
                if target.startswith("cuda"):
                    from torchvision.ops import nms

                    # Blank input can skip NMS. Exercise its CUDA kernel separately.
                    nms(
                        torch.tensor(
                            [[0.0, 0.0, 4.0, 4.0], [1.0, 1.0, 3.0, 3.0]], device=target
                        ),
                        torch.tensor([0.9, 0.75], device=target),
                        0.5,
                    )
                    torch.cuda.synchronize()
            except (RuntimeError, AssertionError, ValueError, OSError):
                if target.startswith("cuda"):
                    # A setup failure can leave the cached predictor on CUDA.
                    self.model = YOLO(local_checkpoint, task="detect")
                raise

        self.device = select_device(device, probe, self.warnings)
        if self.device.startswith("cuda"):
            torch.cuda.reset_peak_memory_stats()
        self.tracker = BYTETracker(SimpleNamespace(**TRACKER), frame_rate=rate)
        with checkpoint.open("rb") as f:
            checksum = hashlib.file_digest(f, "sha256").hexdigest()
        self.metadata = dict(
            model=checkpoint.name,
            checkpoint_sha256=checksum,
            device=self.device,
            accelerator=torch.cuda.get_device_name()
            if self.device.startswith("cuda")
            else None,
            requested_device=device,
            image_size=size,
            confidence=confidence,
            class_mapping={i: self.names[i] for i in self.ids},
            tracker="ByteTrack",
            tracker_config=TRACKER,
            tracking_rate=rate,
            max_lost_updates=self.tracker.max_time_lost,
            torch_cuda_build=torch.version.cuda,
            versions={
                k: version(k)
                for k in (
                    "torch",
                    "torchvision",
                    "ultralytics",
                    "av",
                    "opencv-python",
                    "numpy",
                    "lap",
                    "psutil",
                )
            },
        )
        self.inference_s = self.tracking_s = 0.0

    def detect(self, image, roadway, crops):
        if not crops:
            return self.model.predict(image, device=self.device, **self.settings)[0].boxes.cpu().numpy()

        import numpy as np
        from ultralytics.engine.results import Boxes

        inputs = [image[top:bottom, left:right] for _, left, top, right, bottom in crops]
        results = self.model.predict(inputs, device=self.device, **(self.settings | {"rect": True}))
        boxes = []
        for (approach, left, top, _, _), result in zip(crops, results, strict=True):
            rows = result.boxes.cpu().numpy().data.copy()
            # Map back to source pixels before assigning the approach. Overlapping
            # crops can see the same box, but only the owning approach keeps it.
            rows[:, :4] += (left, top, left, top)
            keep = np.array([roadway(row[:4]) == approach for row in rows], dtype=bool)
            boxes.append(rows[keep])
        return Boxes(np.concatenate(boxes), image.shape[:2])

    def process(self, image, *, roadway=None, crops=()):
        import numpy as np

        start = time.perf_counter()
        boxes = self.detect(image, roadway, crops)
        self.inference_s += time.perf_counter() - start
        start = time.perf_counter()
        xyxy = boxes.xyxy
        valid = (
            np.isfinite(boxes.data).all(axis=1)
            & (xyxy[:, 2] > xyxy[:, 0])
            & (xyxy[:, 3] > xyxy[:, 1])
            & np.isin(boxes.cls, self.ids)
            & (boxes.conf >= 0)
            & (boxes.conf <= 1)
        )
        boxes = boxes[valid]
        if roadway is not None and not crops:
            boxes = boxes[np.array([roadway(box) is not None for box in boxes.xyxy], dtype=bool)]
        tracks = self.tracker.update(boxes, image)
        self.tracking_s += time.perf_counter() - start
        return (
            [
                (b, self.names[int(c)], float(p))
                for b, c, p in zip(boxes.xyxy, boxes.cls, boxes.conf)
            ],
            [(r[:4], self.names[int(r[6])], float(r[5]), int(r[4])) for r in tracks],
        )

    def gpu_peak(self):
        if self.device.startswith("cuda"):
            import torch

            return torch.cuda.max_memory_allocated()
        return None
