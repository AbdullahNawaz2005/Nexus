import json
import os
from pathlib import Path

import pytest

from backend.vision.engine import select_device
from backend.vision.pipeline import observation, run, timestamp


def test_timestamp_fallback_and_boxes():
    assert timestamp(10, None, None, 10) == (0, 10, False)
    assert timestamp(10, 10, 0.1, 10) == (0.2, 10, True)
    assert timestamp(None, None, None, 10) == (0, None, True)
    assert timestamp(15, None, 0, 10)[0] == pytest.approx(0.1)
    assert observation([-1, 0, 25, 12], "bus", 0.5, 20, 10)["xyxy"] == [0, 0, 20, 10]
    for box, cls in [
        ([4, 0, 1, 2], "bus"),
        ([0, 0, 2, 2], "person"),
        ([0, 0, float("nan"), 2], "truck"),
    ]:
        assert observation(box, cls, 0.6, 20, 10) is None


def test_device_probe_fallback():
    calls = []

    def probe(d):
        calls.append(d)
        if d.startswith("cuda"):
            raise RuntimeError("unsupported kernel")

    warnings = []
    assert select_device("cuda", probe, warnings) == "cpu"
    assert calls == ["cuda:0", "cpu"] and "unsupported kernel" in warnings[0]


def test_bytetrack_confirms_a_dim_vehicle_after_first_frame():
    from types import SimpleNamespace

    np = pytest.importorskip("numpy")
    pytest.importorskip("ultralytics")
    from ultralytics.engine.results import Boxes
    from ultralytics.trackers.byte_tracker import BYTETracker

    from backend.vision.engine import TRACKER

    def sightings(tracker):
        def update(rows):
            boxes = np.asarray(rows, dtype=np.float32).reshape(-1, 6)
            return tracker.update(Boxes(boxes, (200, 200)))

        assert not len(update([]))
        assert not len(update([[10, 10, 110, 80, 0.28, 2]]))
        return (
            update([[27, 10, 127, 80, 0.28, 2]]),
            update([[44, 10, 144, 80, 0.28, 2]]),
        )

    legacy = BYTETracker(SimpleNamespace(**(TRACKER | {"fuse_score": True})), frame_rate=5)
    assert all(len(rows) == 0 for rows in sightings(legacy))
    confirmed, next_frame = sightings(BYTETracker(SimpleNamespace(**TRACKER), frame_rate=5))
    assert len(confirmed) == len(next_frame) == 1
    assert confirmed[0, 4] == next_frame[0, 4]


def test_roadway_crops_include_polygons_share_dimensions_and_fall_back_for_large_regions():
    from backend.vision.engine import roadway_crops

    regions = {
        "North": {"polygon": [[0.0, 0.0], [0.25, 0.0], [0.2, 0.25]]},
        "South": {"polygon": [[0.75, 0.75], [1.0, 0.85], [1.0, 1.0]]},
    }
    crops = roadway_crops(regions, 1920, 1080)
    assert len(crops) == 2
    assert len({(right - left, bottom - top) for _, left, top, right, bottom in crops}) == 1
    for approach, left, top, right, bottom in crops:
        assert 0 <= left < right <= 1920 and 0 <= top < bottom <= 1080
        assert all(left <= x * 1920 <= right and top <= y * 1080 <= bottom
                   for x, y in regions[approach]["polygon"])
    assert roadway_crops({"East": {"polygon": [[0, 0], [1, 0], [1, 1]]}}, 1920, 1080) == ()


def test_cropped_batch_projects_boxes_and_keeps_only_the_owning_approach():
    from types import SimpleNamespace

    np = pytest.importorskip("numpy")
    pytest.importorskip("ultralytics")
    from ultralytics.engine.results import Boxes

    from backend.vision.engine import Engine

    class Detector:
        def predict(self, images, **settings):
            assert settings["rect"] is True
            assert [image.shape for image in images] == [(90, 120, 3)] * 2
            return [
                SimpleNamespace(boxes=Boxes(np.array([
                    [60 - offset, 20, 82 - offset, 50, 0.70, 2],
                    [85 - offset, 25, 108 - offset, 55, 0.80, 2],
                ], dtype=np.float32), (90, 120)))
                for offset in (0, 50)
            ]

    engine = object.__new__(Engine)
    engine.model = Detector()
    engine.device = "cpu"
    engine.settings = {"rect": False}
    image = np.zeros((130, 210, 3), dtype=np.uint8)
    crops = (("West", 0, 10, 120, 100), ("East", 50, 10, 170, 100))
    detections = engine.detect(image, lambda box: "West" if box[0] < 70 else "East", crops)
    assert detections.xyxy.tolist() == [[60, 30, 82, 60], [85, 35, 108, 65]]


def clip(tmp):
    av = pytest.importorskip("av")
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    p = tmp / "recording.mp4"
    with av.open(str(p), "w") as f:
        stream = f.add_stream("libx264", rate=10)
        stream.width, stream.height = 80, 64
        stream.pix_fmt = "yuv420p"
        for _ in range(10):
            frame = av.VideoFrame.from_ndarray(
                np.zeros((64, 80, 3), np.uint8), format="bgr24"
            )
            for packet in stream.encode(frame):
                f.mux(packet)
        for packet in stream.encode():
            f.mux(packet)
    return p


class Fake:
    def __init__(self, *args):
        self.metadata = {"device": "cpu", "checkpoint_sha256": "fixture"}
        self.warnings = []
        self.inference_s = self.tracking_s = 0.0
        self.n = 0

    def gpu_peak(self):
        return None

    def process(self, image):
        self.n += 1
        if self.n == 2:
            return [], []
        value = ([10, 10, 60, 40], "bus", 0.9)
        return [value], [(*value, 7)]


def test_export_occlusion_and_sampling(tmp_path):
    path = clip(tmp_path)
    out = tmp_path / "out"
    summary = run(path, out, Path("unused"), rate=5, engine_factory=Fake)
    assert json.loads((out / "analysis.json").read_text()) == summary
    rows = [
        json.loads(line) for line in (out / "frames.jsonl").read_text().splitlines()
    ]
    assert [r["frame_index"] for r in rows] == [0, 2, 4, 6, 8]
    assert not rows[1]["tracks"] and rows[2]["tracks"][0]["track_id"] == 7
    assert summary["unique_observed_tracks"] == 1 and summary["class_counts"] == {
        "bus": 1
    }
    assert summary["tracks"][0]["last_s"] == pytest.approx(0.8)
    assert summary["video"]["duration_s"] == pytest.approx(1.0)
    assert summary["environment"]["checkpoint_sha256"] == "fixture"


@pytest.mark.parametrize(
    "failure", ["cancel", "corrupt", "oversize", "duration", "empty", "inference"]
)
def test_cleanup(tmp_path, failure):
    p = clip(tmp_path)
    if failure == "corrupt":
        p.write_bytes(b"bad")
    if failure == "empty":
        p.write_bytes(b"")

    class Broken(Fake):
        def process(self, image):
            raise RuntimeError("detector failed")

    with pytest.raises((ValueError, InterruptedError, RuntimeError)):
        run(
            p,
            tmp_path / "out",
            Path("unused"),
            engine_factory=Broken if failure == "inference" else Fake,
            cancelled=lambda: failure == "cancel",
            max_bytes=1 if failure == "oversize" else 100000,
            max_duration=0.2 if failure == "duration" else 10,
        )
    assert list(tmp_path.iterdir()) == [p]


def test_real_vehicle_smoke(tmp_path):
    video = os.getenv("TRAFFIC_SMOKE_VIDEO")
    model = os.getenv("TRAFFIC_MODEL")
    if not video or not model:
        pytest.skip("requires local checkpoint and vehicle clip")
    summary = run(Path(video), tmp_path / "real", Path(model))
    assert summary["unique_observed_tracks"] >= 1
    assert any(t["last_s"] > t["first_s"] for t in summary["tracks"])


def test_empty_scene(tmp_path):
    class NoObjects(Fake):
        def process(self, image):
            return [], []

    summary = run(
        clip(tmp_path), tmp_path / "clear", Path("unused"), engine_factory=NoObjects
    )
    assert summary["unique_observed_tracks"] == 0 and summary["class_counts"] == {}


def test_variable_frame_timestamps_drive_export(tmp_path):
    from fractions import Fraction

    av = pytest.importorskip("av")
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    src = tmp_path / "variable.mp4"
    clock = Fraction(1, 100)
    with av.open(str(src), "w") as mux:
        stream = mux.add_stream("libx264", rate=10)
        stream.width, stream.height = 80, 64
        stream.pix_fmt = "yuv420p"
        stream.codec_context.time_base = clock
        for tick in (0, 7, 23, 34, 41, 69):
            frame = av.VideoFrame.from_ndarray(
                np.zeros((64, 80, 3), np.uint8), format="bgr24"
            )
            frame.pts, frame.time_base = tick, clock
            for packet in stream.encode(frame):
                mux.mux(packet)
        for packet in stream.encode():
            mux.mux(packet)
    output = tmp_path / "export"
    summary = run(src, output, Path("unused"), engine_factory=Fake, rate=5)
    rows = [
        json.loads(row) for row in (output / "frames.jsonl").read_text().splitlines()
    ]
    assert [row["timestamp_s"] for row in rows] == pytest.approx([0, 0.23, 0.41, 0.69])
    assert summary["video"]["total_frames"] == 6
    assert summary["warnings"] == []


def test_profile_and_scaled_export_preserve_observation_coordinates(tmp_path):
    av = pytest.importorskip("av")

    path = clip(tmp_path)
    ref = tmp_path / "source-size"
    scaled = tmp_path / "scaled"
    summary = run(path, ref, Path("unused"), engine_factory=Fake)
    smaller = run(path, scaled, Path("unused"), engine_factory=Fake, output_height=32)
    assert (ref / "frames.jsonl").read_bytes() == (scaled / "frames.jsonl").read_bytes()
    assert smaller["tracks"] == summary["tracks"]
    assert smaller["video"]["observation_width"] == 80
    assert smaller["video"]["observation_height"] == 64
    assert smaller["video"]["output_width"] == 40
    assert smaller["video"]["output_height"] == 32
    with av.open(str(scaled / "annotated.mp4")) as media:
        frames = list(media.decode(video=0))
        assert [(frame.width, frame.height) for frame in frames] == [(40, 32)] * 10
        assert [frame.time for frame in frames] == pytest.approx(
            [i / 10 for i in range(10)]
        )
    for result in (summary, smaller):
        benchmark = result["benchmark"]
        stages = benchmark["stage_wall_s"]
        for key in (
            "decode_s",
            "pixel_conversion_s",
            "annotation_s",
            "encode_mux_s",
            "export_verification_s",
        ):
            assert stages[key] > 0
        assert all(value >= 0 for value in stages.values())
        assert sum(stages.values()) == pytest.approx(benchmark["wall_s"])
        assert stages["inference_s"] == benchmark["inference_s"]
        assert stages["tracking_s"] == benchmark["tracking_s"]
    assert smaller["benchmark"]["stage_wall_s"]["output_resize_s"] > 0


def test_720p_geometry_preserves_aspect_and_avoids_upscale():
    from fractions import Fraction
    from backend.vision.pipeline import export_geometry

    assert export_geometry(3840, 2160, Fraction(1), 720) == (1280, 720, 1)
    assert export_geometry(640, 480, Fraction(1), 720) == (640, 480, 1)
    w, h, sar = export_geometry(1080, 1920, Fraction(1), 720)
    assert w % 2 == 0
    assert w * sar / h == Fraction(1080, 1920)


@pytest.fixture
def road_calibration(tmp_path):
    path = tmp_path / "road.json"
    payload = {
        "schema_version": 1,
        "coordinate_space": "upright_normalized",
        "camera_id": "fixture",
        "regions": [
            {
                "id": "approach-a",
                "polygon": [[0.1, 0.1], [0.8, 0.2], [0.8, 0.9], [0.1, 0.9]],
            }
        ],
    }
    path.write_text(json.dumps(payload))
    return path, payload


def test_calibration_is_metadata_only(tmp_path, road_calibration):
    path, expected = road_calibration
    movie = clip(tmp_path)
    result = run(
        movie, tmp_path / "out", Path("unused"), calibration=path, engine_factory=Fake
    )
    baseline = run(movie, tmp_path / "baseline", Path("unused"), engine_factory=Fake)
    assert result["road_region_calibration"] == expected
    assert result["tracks"] == baseline["tracks"]
    assert (tmp_path / "out/frames.jsonl").read_bytes() == (
        tmp_path / "baseline/frames.jsonl"
    ).read_bytes()


@pytest.mark.parametrize(
    "polygon",
    [
        [[0, 0], [0.5, 0.5], [1, 1]],
        [[0, 0], [1.1, 0], [0, 1]],
        [[0, 0], [1, 0], [0, 1], [0, 0]],
        [[0, 0], [float("nan"), 0], [0, 1]],
    ],
)
def test_rejects_bad_calibration_polygon(road_calibration, polygon):
    from backend.vision.calibration import load_calibration

    path, content = road_calibration
    content["regions"][0]["polygon"] = polygon
    path.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="Road region|Invalid JSON number"):
        load_calibration(path)
