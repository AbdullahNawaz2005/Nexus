"""Decode, sample and annotate one MP4, atomically publishing a new directory."""

import json
import math
import platform
import shutil
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction
from itertools import chain
from pathlib import Path

from .calibration import load_calibration
from .engine import CLASSES, DEFAULT_IMAGE_SIZE, Engine, roadway_crops
from .measurements import TrafficMeasurements, ground_point
from .overlays import draw_traffic

CLOCK = Fraction(1, 90000)


def timestamp(raw, origin, previous, fps):
    valid = raw is not None and math.isfinite(raw)
    if previous is None:
        return 0.0, raw if valid else None, not valid
    expected = previous + 1 / fps
    if valid and origin is None:
        origin = raw - expected
    if valid and raw - origin > previous:
        return raw - origin, origin, False
    return expected, origin, True


def observation(box, label, confidence, width, height):
    if (
        label not in CLASSES
        or not 0 <= confidence <= 1
        or not all(map(math.isfinite, box))
    ):
        return None
    x, y, r, b = [
        max(0.0, min(float(v), limit))
        for v, limit in zip(box, (width, height, width, height))
    ]
    if r <= x or b <= y:
        return None
    return dict(vehicle_class=label, confidence=confidence, xyxy=[x, y, r, b])


@contextmanager
def source(path, max_bytes, max_duration):
    import av

    if path.suffix.lower() != ".mp4" or not 0 < path.stat().st_size <= max_bytes:
        raise ValueError("Expected nonempty MP4 within configured size limit")
    with path.open("rb") as f:
        header = f.read(12)
        if header[4:8] != b"ftyp" or header[8:12] == b"qt  ":
            raise ValueError("Expected an MP4 file-type header")
        with av.open(
            f, format="mov", options={"enable_drefs": "0", "use_absolute_path": "0"}
        ) as container:
            if not container.streams.video:
                raise ValueError("MP4 contains no video stream")
            stream = container.streams.video[0]
            w, h = stream.width, stream.height
            fps = float(stream.average_rate or 0)
            duration = (
                float(stream.duration * stream.time_base) if stream.duration else None
            )
            if not (
                0 < w <= 4096
                and 0 < h <= 4096
                and w * h <= 4096 * 2160
                and 0 < fps <= 240
            ):
                raise ValueError("Unsupported video dimensions or frame rate")
            if duration is not None and not 0 < duration <= max_duration:
                raise ValueError("Video duration outside configured limit")
            yield (
                container,
                stream,
                dict(width=w, height=h, fps=fps, declared_duration_s=duration),
            )


def export_geometry(width, height, sar, output_height):
    """Fit to the height cap without upscaling, preserving display aspect ratio."""
    if output_height is None or height <= output_height:
        return width, height, sar
    output_width = max(2, 2 * round(width * output_height / (2 * height)))
    return (
        output_width,
        output_height,
        sar * Fraction(width * output_height, height * output_width),
    )


def decoded_frames(decoder, stages):
    while True:
        started = time.perf_counter()
        frame = next(decoder, None)
        stages["decode_s"] += time.perf_counter() - started
        if frame is None:
            return
        yield frame


def run(
    path,
    output,
    checkpoint,
    *,
    device="cpu",
    size=DEFAULT_IMAGE_SIZE,
    confidence=0.1,
    rate=5.0,
    output_height=720,
    calibration=None,
    max_bytes=250 * 1024**2,
    max_duration=600.0,
    mode="analyze",
    engine_factory=Engine,
    progress=lambda _: None,
    cancelled=lambda: False,
):
    import av
    import cv2
    import psutil

    if not (
        32 <= size <= 1280
        and size % 32 == 0
        and 0 < confidence <= 1
        and 0 < rate <= 240
        and device in ("cpu", "auto", "cuda")
        and 0 < max_duration < math.inf
        and max_bytes > 0
    ):
        raise ValueError("Invalid inference configuration")
    if output_height is not None and (
        type(output_height) is not int
        or not 2 <= output_height <= 4096
        or output_height % 2
    ):
        raise ValueError("Output height must be an even integer from 2 to 4096")
    regions = load_calibration(calibration) if calibration is not None else None
    if output.exists():
        raise ValueError("Output directory must be new")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".analysis-", dir=output.parent))
    start = time.perf_counter()
    process = psutil.Process()
    peak = 0
    stages = dict.fromkeys(
        (
            "source_open_s",
            "decode_s",
            "model_setup_s",
            "pixel_conversion_s",
            "output_resize_s",
            "annotation_s",
            "frame_json_s",
            "encode_mux_s",
            "export_verification_s",
        ),
        0.0,
    )
    try:
        opened = time.perf_counter()
        with source(path, max_bytes, max_duration) as (container, stream, meta):
            stages["source_open_s"] = time.perf_counter() - opened
            fps = meta["fps"]
            effective = min(fps, rate)
            duration_hint = meta["declared_duration_s"]
            decoder = decoded_frames(container.decode(stream), stages)
            first = next(decoder, None)
            if first is None or first.is_corrupt:
                raise ValueError("Video contains no decodable first frame")
            rotation = first.rotation % 360
            if rotation % 90:
                raise ValueError(
                    "Video display rotation must be a multiple of 90 degrees"
                )
            rotation_code = {
                90: cv2.ROTATE_90_COUNTERCLOCKWISE,
                180: cv2.ROTATE_180,
                270: cv2.ROTATE_90_CLOCKWISE,
            }.get(rotation)
            width, height = meta["width"], meta["height"]
            sar = stream.sample_aspect_ratio or Fraction(1)
            if rotation in (90, 270):
                width, height = height, width
                sar = 1 / sar
            upright_width, upright_height = width, height
            measurement = (
                TrafficMeasurements(regions, upright_width * float(sar) / upright_height)
                if regions is not None and regions["schema_version"] == 2
                else None
            )
            crops = (
                roadway_crops(measurement.regions, upright_width, upright_height)
                if measurement is not None else ()
            )

            def locate(box):
                return measurement.approach(ground_point(box, upright_width, upright_height))

            inference_options = {"roadway": locate} if measurement is not None else {}
            if crops:
                inference_options["crops"] = crops

            width, height, sar = export_geometry(width, height, sar, output_height)
            resize = (width, height) != (upright_width, upright_height)
            meta.update(
                observation_width=upright_width,
                observation_height=upright_height,
                requested_output_height=output_height,
                rotation_ccw=rotation,
                output_width=width,
                output_height=height,
                output_sample_aspect_ratio=str(sar),
            )
            started = time.perf_counter()
            av.codec.Codec("libx264", "w")
            engine = engine_factory(checkpoint, device, size, confidence, effective)
            engine.metadata["inference_layout"] = "roadway_crops" if crops else "full_frame"
            if crops:
                engine.metadata["inference_crops"] = {
                    name: [left, top, right, bottom]
                    for name, left, top, right, bottom in crops
                }
            stages["model_setup_s"] = time.perf_counter() - started
            if mode == "preflight":
                return dict(
                    video=meta,
                    environment=engine.metadata,
                    warnings=engine.warnings,
                    **(
                        {"road_region_calibration": regions}
                        if regions is not None
                        else {}
                    ),
                )
            tracks = {}
            count = processed = fallbacks = 0
            previous = origin = None
            due = 0.0
            sample = sampled_at = None
            video = stage / "annotated.mp4"
            started = time.perf_counter()
            with (
                (stage / "frames.jsonl").open("w", encoding="utf8") as rows,
                av.open(str(video), "w") as mux,
            ):
                writer = mux.add_stream(
                    "libx264", rate=Fraction(fps).limit_denominator(100000)
                )
                writer.width, writer.height = width, height
                writer.pix_fmt = (
                    "yuv420p" if not (width % 2 or height % 2) else "yuv444p"
                )
                writer.codec_context.time_base = CLOCK
                writer.codec_context.sample_aspect_ratio = sar
                writer.options = {"preset": "fast"}
                stages["encode_mux_s"] += time.perf_counter() - started
                for frame in chain((first,), decoder):
                    if cancelled():
                        raise InterruptedError("Analysis cancelled")
                    if frame.is_corrupt or (frame.width, frame.height) != (
                        meta["width"],
                        meta["height"],
                    ):
                        raise ValueError("Corrupt frame or changing video dimensions")
                    now, origin, used = timestamp(frame.time, origin, previous, fps)
                    previous = now
                    fallbacks += used
                    if measurement is not None and used:
                        measurement.break_continuity()
                        sample = None
                    if now >= max_duration:
                        raise ValueError("Decoded duration exceeds configured limit")
                    sampled = now + 1e-8 >= due
                    # Keep original pixels for inference. Unsampled frames can be
                    # resized by FFmpeg before materializing a BGR array.
                    started = time.perf_counter()
                    if resize and not sampled:
                        native_size = (
                            (height, width)
                            if rotation in (90, 270)
                            else (width, height)
                        )
                        image = frame.reformat(
                            width=native_size[0], height=native_size[1], format="bgr24"
                        ).to_ndarray()
                    else:
                        image = frame.to_ndarray(format="bgr24")
                    if rotation_code is not None:
                        image = cv2.rotate(image, rotation_code)
                    stages["pixel_conversion_s"] += time.perf_counter() - started
                    if sampled:
                        due = (math.floor((now + 1e-8) * effective) + 1) / effective
                        raw, tracked = engine.process(image, **inference_options)
                        if resize:
                            started = time.perf_counter()
                            image = cv2.resize(
                                image, (width, height), interpolation=cv2.INTER_AREA
                            )
                            stages["output_resize_s"] += time.perf_counter() - started
                        started = time.perf_counter()
                        det = []
                        objects = []
                        sightings = []
                        for box, label, score in raw:
                            obs = observation(
                                box, label, score, upright_width, upright_height
                            )
                            if obs and (measurement is None or locate(obs['xyxy'])):
                                det.append(obs)
                                x, y, r, b = (
                                    int(v * out / src)
                                    for v, out, src in zip(
                                        obs["xyxy"],
                                        (width, height) * 2,
                                        (upright_width, upright_height) * 2,
                                    )
                                )
                                cv2.rectangle(image, (x, y), (r, b), (150, 145, 50), 1)
                                cv2.putText(
                                    image,
                                    label,
                                    (x, min(writer.height - 2, b)),
                                    0,
                                    0.45,
                                    (150, 145, 50),
                                    1,
                                )
                        for box, label, score, tid in tracked:
                            obs = observation(
                                box, label, score, upright_width, upright_height
                            )
                            if not obs or tid <= 0:
                                continue
                            if measurement is not None:
                                name = locate(obs["xyxy"])
                                if name is None:
                                    continue
                                sightings.append((tid, ground_point(obs["xyxy"], upright_width, upright_height), name))
                            entry = tracks.setdefault(
                                tid,
                                dict(track_id=tid, vehicle_class=label, first_s=now),
                            )
                            entry["last_s"] = now
                            objects.append(
                                dict(
                                    **obs,
                                    track_id=tid,
                                    first_s=entry["first_s"],
                                    last_s=now,
                                )
                            )
                            x, y, r, b = (
                                int(v * out / src)
                                for v, out, src in zip(
                                    obs["xyxy"],
                                    (width, height) * 2,
                                    (upright_width, upright_height) * 2,
                                )
                            )
                            cv2.rectangle(image, (x, y), (r, b), (50, 210, 90), 2)
                            cv2.putText(
                                image,
                                f"{label} #{tid}",
                                (x, max(16, y - 3)),
                                0,
                                0.55,
                                (50, 210, 90),
                                2,
                            )
                        if measurement is not None:
                            sample = measurement.update(None if used else now, sightings)
                            sampled_at = now
                        stages["annotation_s"] += time.perf_counter() - started
                        started = time.perf_counter()
                        rows.write(
                            json.dumps(
                                dict(
                                    frame_index=count,
                                    timestamp_s=now,
                                    detections=det,
                                    tracks=objects,
                                    **({"traffic_measurements": sample} if measurement is not None else {}),
                                ),
                                allow_nan=False,
                            )
                            + "\n"
                        )
                        stages["frame_json_s"] += time.perf_counter() - started
                        processed += 1
                    started = time.perf_counter()
                    cv2.putText(
                        image,
                        f"{now:.2f}s   tracks {len(tracks)}",
                        (8, 24),
                        0,
                        0.6,
                        (0, 0, 0),
                        4,
                    )
                    cv2.putText(
                        image,
                        f"{now:.2f}s   tracks {len(tracks)}",
                        (8, 24),
                        0,
                        0.6,
                        (255, 255, 255),
                        1,
                    )
                    if measurement is not None:
                        draw_traffic(cv2, image, measurement.regions, sample, sampled_at, fresh=sampled)
                    stages["annotation_s"] += time.perf_counter() - started
                    started = time.perf_counter()
                    out = av.VideoFrame.from_ndarray(image, format="bgr24")
                    out.pts = round(now / CLOCK)
                    out.time_base = CLOCK
                    for packet in writer.encode(out):
                        mux.mux(packet)
                    stages["encode_mux_s"] += time.perf_counter() - started
                    count += 1
                    peak = max(peak, process.memory_info().rss)
                    if count % 10 == 1:
                        progress(
                            min(
                                0.99,
                                now / (duration_hint or max_duration),
                            )
                        )
                started = time.perf_counter()
                for packet in writer.encode():
                    mux.mux(packet)
            stages["encode_mux_s"] += time.perf_counter() - started
            tail = (
                float(frame.duration * frame.time_base)
                if frame.duration and frame.time_base
                else 1 / fps
            )
            duration = previous + tail
            if duration > max_duration + 1e-6 or (
                stream.frames and count != stream.frames
            ):
                raise ValueError("Incomplete video or excessive duration")
        started = time.perf_counter()
        with av.open(str(video)) as check:
            checked_stream = check.streams.video[0]
            out_duration = float(checked_stream.duration * checked_stream.time_base)
            decoded = 0
            for frame in check.decode(video=0):
                if cancelled():
                    raise InterruptedError("Analysis cancelled")
                decoded += 1
            tolerance = max(0.05, 1 / fps)
            if (
                decoded != count
                or abs(float(frame.time) - previous) > tolerance
                or abs(out_duration - duration) > tolerance
            ):
                raise ValueError("Annotated MP4 verification failed")
        stages["export_verification_s"] = time.perf_counter() - started
        peak = max(peak, process.memory_info().rss)
        os_peak = getattr(process.memory_info(), "peak_wset", None)
        if sys.platform == "linux":
            import resource

            os_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        elapsed = time.perf_counter() - start
        stages.update(inference_s=engine.inference_s, tracking_s=engine.tracking_s)
        stages["unattributed_s"] = max(0.0, elapsed - sum(stages.values()))
        summary = dict(
            schema_version=1,
            video=dict(
                **meta,
                duration_s=duration,
                total_frames=count,
                annotated_duration_s=out_duration,
            ),
            environment=dict(
                **engine.metadata,
                platform=platform.platform(),
                cpu=platform.processor(),
                ffmpeg_libraries={
                    name: ".".join(map(str, version))
                    for name, version in av.library_versions.items()
                },
                python=sys.version.split()[0],
            ),
            frames="frames.jsonl",
            annotated_video="annotated.mp4",
            processed_frames=processed,
            unique_observed_tracks=len(tracks),
            tracks=list(tracks.values()),
            class_counts=dict(Counter(t["vehicle_class"] for t in tracks.values())),
            benchmark=dict(
                wall_s=elapsed,
                stage_wall_s=stages,
                inference_s=engine.inference_s,
                tracking_s=engine.tracking_s,
                mean_detection_ms=1000 * engine.inference_s / processed,
                mean_tracking_ms=1000 * engine.tracking_s / processed,
                effective_processed_fps=processed / elapsed,
                peak_sampled_rss_bytes=peak,
                peak_process_rss_bytes=os_peak,
                peak_cuda_allocated_bytes=engine.gpu_peak(),
            ),
            warnings=engine.warnings
            + (
                [f"Nominal timestamp fallback on {fallbacks} frames"]
                if fallbacks
                else []
            ),
            limitations=[
                "IDs are local to one analysis; occlusion can split or switch IDs.",
                "Uncalibrated footage supplies no directional arrival rates.",
            ],
        )
        if regions is not None:
            summary["road_region_calibration"] = regions
            (stage / "calibration.json").write_text(json.dumps(regions, allow_nan=False), encoding="utf8")
        if measurement is not None:
            summary["traffic_measurements"] = measurement.summary()
            summary["limitations"].append("Queue length is estimated in vehicles. Stationarity is an image-space estimate.")
        (stage / "analysis.json").write_text(
            json.dumps(summary, allow_nan=False), encoding="utf8"
        )
        if cancelled():
            raise InterruptedError("Analysis cancelled")
        stage.rename(output)
        return summary
    finally:
        if stage.exists():
            shutil.rmtree(stage)
