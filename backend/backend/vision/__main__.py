import argparse
import json
import os
from pathlib import Path

from .engine import DEFAULT_IMAGE_SIZE
from .pipeline import run


def export_height(value):
    return None if value == "original" else int(value)


def main():
    parser = argparse.ArgumentParser(
        description="Offline recorded MP4 vehicle analysis"
    )
    parser.add_argument("mode", choices=["preflight", "analyze", "benchmark"])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--model",
        type=Path,
        default=Path(os.getenv("TRAFFIC_MODEL", "models/yolo11n.pt")),
    )
    parser.add_argument("--device", choices=["cpu", "auto", "cuda"], default="cpu")
    parser.add_argument("--image-size", type=int, default=DEFAULT_IMAGE_SIZE)
    parser.add_argument("--confidence", type=float, default=0.1)
    parser.add_argument("--rate", type=float, default=5)
    parser.add_argument(
        "--output-height",
        type=export_height,
        default=720,
        help="Export height cap in pixels (default 720), or 'original'.",
    )
    parser.add_argument(
        "--calibration", type=Path, help="Optional fixed-camera calibration JSON"
    )
    parser.add_argument("--max-mb", type=float, default=250)
    parser.add_argument("--max-duration", type=float, default=600)
    args = parser.parse_args()
    try:
        summary = run(
            args.input,
            args.output,
            args.model,
            mode=args.mode,
            device=args.device,
            size=args.image_size,
            confidence=args.confidence,
            rate=args.rate,
            output_height=args.output_height,
            calibration=args.calibration,
            max_bytes=int(args.max_mb * 1024**2),
            max_duration=args.max_duration,
            progress=lambda p: print(json.dumps({"progress": p}), flush=True),
        )
        report = {key: value for key, value in summary.items() if key != "tracks"}
        print(json.dumps(report))
    except Exception as exc:
        parser.exit(1, f"{type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
