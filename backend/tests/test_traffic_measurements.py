"""Ground-truth geometry and timed track fixtures for Phase 4.2."""

from copy import deepcopy
import json
from pathlib import Path

import pytest

from backend.vision.calibration import parse_calibration, validate_calibration
from backend.vision.measurements import TrafficMeasurements, ground_point
from backend.vision.pipeline import run
from tests.test_video_pipeline import Fake, clip


@pytest.fixture
def calibration():
    def region(approach, x):
        return dict(
            id=approach.lower(), approach=approach,
            polygon=[[x, .1], [x+.15, .1], [x+.15, .9], [x, .9]],
            counting_line=[[x+.01, .45], [x+.14, .45]],
            stop_line=[[x+.01, .65], [x+.14, .65]],
        )
    return dict(
        schema_version=2, coordinate_space="upright_normalized", camera_id="fixture-camera",
        reference=dict(width=80, height=64),
        regions=[region(name, x) for name, x in
                 zip(("North", "South", "East", "West"), (.05, .25, .45, .65))],
        settings=dict(stop_radius=.01, stop_seconds=.4, max_gap_seconds=.75),
    )


@pytest.mark.parametrize("change, message", [
    (lambda c: c.update(reference={"width": True, "height": 64}), "reference"),
    (lambda c: c.update(camera_id=" "), "camera ID"),
    (lambda c: c["settings"].update(stop_radius=True), "stop_radius"),
    (lambda c: c["settings"].update(max_gap_seconds=0), "max_gap_seconds"),
    (lambda c: c["settings"].update(stop_seconds=float("inf")), "stop_seconds"),
    (lambda c: c["regions"][0].update(approach="north"), "distinct North"),
    (lambda c: c["regions"][1].update(approach="North"), "distinct North"),
    (lambda c: c["regions"][1].update(id="north"), "distinct nonempty"),
    (lambda c: c["regions"][1].update(polygon=c["regions"][0]["polygon"]), "gap"),
    (lambda c: c["regions"][0].update(counting_line=[[.1,.4],[.1,.4]]), "counting line"),
    (lambda c: c["regions"][0].update(stop_line=[[.1,.7],[.25,.7]]), "stop line"),
    (lambda c: c["regions"][0].update(stop_line=[[.05,.2],[.05,.8]]), "stop line"),
    (lambda c: c["regions"][0].update(polygon=[[0,0],[.2,.9],[0,.9],[.17,0]]), "crosses"),
    (lambda c: c["regions"][0].update(polygon=[[.05,.1],[.2,.1],[.05,.1],[.05,.9]]), "repeats"),
    (lambda c: c["regions"][0].update(polygon=[[.05,.1],[.2,.1],[.12,.1],[.05,.9]]), "adjacent"),
    (lambda c: c["regions"][0].update(polygon=[[.05,.1],[.2,.1],[.2,1.1]]), "coordinates"),
    (lambda c: c["regions"][0].update(
        polygon=[[.05,.1],[.2,.1],[.2,.9],[.17,.9],[.17,.3],[.1,.3],[.1,.9],[.05,.9]],
        counting_line=[[.07,.45],[.19,.45]]), "counting line"),
])
def test_invalid_geometry(calibration, change, message):
    change(calibration)
    with pytest.raises(ValueError, match=message):
        validate_calibration(calibration)


def test_json_limits_and_reference(calibration):
    assert parse_calibration(json.dumps(calibration)) == calibration
    for raw in ("[]", "{", "[NaN]", " " * 65537):
        with pytest.raises(ValueError):
            parse_calibration(raw)
    with pytest.raises(ValueError, match="aspect ratio"):
        TrafficMeasurements(calibration, 16 / 9)


def test_ground_contact_assignment_and_directional_dedup(calibration):
    measurement = TrafficMeasurements(calibration, 80 / 64)
    assert measurement.approach(ground_point([0, 0, 16, 16], 80, 64)) == "North"
    assert measurement.approach(ground_point([0, 0, 16, 62], 80, 64)) is None
    assert measurement.approach((.05, .45)) == "North"  # boundary
    xs = (.12, .32, .52, .72)
    names = ("North", "South", "East", "West")

    def frame(t, y):
        return measurement.update(t, [(i, (x, y), name) for i, (x, name) in enumerate(zip(xs, names), 1)])

    for t, y in [(0, .55), (.1, .35), (.2, .45), (.3, .4501), (.4, .44)]:
        assert frame(t, y)["counting_events"] == []
    events = frame(.5, .55)["counting_events"]
    assert events == [dict(track_id=i, approach=name, timestamp_s=.5) for i, name in enumerate(names, 1)]
    assert not frame(.6, .35)["counting_events"]
    assert not frame(.7, .55)["counting_events"]
    measurement.update(.8, [(1, (.32, .35), "South")])
    assert not measurement.update(.9, [(1, (.32, .55), "South")])["counting_events"]
    assert all(row["inbound_count"] == 1 for row in measurement.summary()["approaches"].values())


def test_crossing_requires_finite_gate_and_continuity(calibration):
    measurement = TrafficMeasurements(calibration, 1.25)

    def update(t, x=.12, y=None):
        obs = [] if y is None else [(1, (x, y), "North")]
        return measurement.update(t, obs)

    update(0, .052, .35)
    assert not update(.1, .052, .55)["counting_events"]  # crosses extension only
    update(.2, y=.35)
    update(.3)
    assert not update(.4, y=.55)["counting_events"]
    update(.5, y=.35)
    assert not update(1.4, y=.55)["counting_events"]
    update(1.5, y=.35)
    assert update(None, y=.55) is None
    assert not update(1.7, y=.55)["counting_events"]
    update(1.8, y=.35)
    assert len(update(1.9, y=.55)["counting_events"]) == 1
    assert measurement.summary()["invalid_timestamp_samples"] == 1


def test_reversed_geometry_and_partial_coverage(calibration):
    calibration["regions"] = [calibration["regions"][0]]
    calibration["regions"][0]["counting_line"].reverse()
    calibration["regions"][0]["stop_line"].reverse()
    measurement = TrafficMeasurements(validate_calibration(calibration), 1.25)
    assert measurement.update(None, []) is None
    assert measurement.summary()["approaches"] == {}
    measurement.update(0, [(1, (.12, .72), "North"), (2, (.13, .3), "North")])
    stopped = measurement.update(.45, [(1, (.12, .72), "North"), (2, (.13, .3), "North")])
    assert stopped["approaches"]["North"]["queued_vehicles"] == 1
    crossing = measurement.update(.6, [(1, (.12, .35), "North"), (2, (.13, .72), "North")])
    assert [e["track_id"] for e in crossing["counting_events"]] == [1]
    assert set(crossing["approaches"]) == {"North"}


def test_wait_uses_irregular_time_anchor_and_never_fills_gaps(calibration):
    measurement = TrafficMeasurements(calibration, 1.25)

    def observe(t, x=.12, y=.4, second=True):
        obs = [(1, (x,y), "North")]
        if second:
            obs.append((2, (.14,.72), "North"))
        return measurement.update(t, obs)["approaches"]["North"]

    observe(.07)
    assert observe(.22, x=.121)["waiting_vehicle_seconds"] == 0
    stopped = observe(.53)
    assert stopped["queued_vehicles"] == 1
    assert stopped["stopped_vehicles"] == 2
    assert stopped["waiting_vehicle_seconds"] == pytest.approx(2 * .46)
    assert observe(.66, x=.123)["waiting_vehicle_seconds"] == pytest.approx(2 * .59)
    assert observe(.83, x=.16)["queued_vehicles"] == 0
    assert observe(2, x=.16, second=False)["stopped_vehicles"] == 0
    assert observe(2.44, x=.16, second=False)["queued_vehicles"] == 1
    summary = measurement.summary()
    assert summary["approaches"]["North"]["peak_queued_vehicles"] == 1
    assert summary["approaches"]["North"]["peak_stopped_vehicles"] == 2
    assert summary["waits"] == [
        dict(approach="North", track_id=1, waiting_s=pytest.approx(.59 + .44)),
        dict(approach="North", track_id=2, waiting_s=pytest.approx(.76)),
    ]


def test_anchor_rejects_gradual_drift(calibration):
    measurement = TrafficMeasurements(calibration, 1.25)
    for i in range(7):
        sample = measurement.update(i * .1, [(9, (.08 + i * .007, .4), "North")])
        assert sample["vehicles"][0]["waiting_s"] == 0


def test_pipeline_filters_passes_gate_to_engine_and_preserves_frame_data_across_exports(tmp_path, calibration):
    class Inference(Fake):
        def process(self, image, *, roadway):
            y = [20, 27, 32, 32, 32][self.n]
            self.n += 1
            inside = ([7, 1, 13, y], "bus", .9)
            outside = ([62, 1, 70, y], "car", .9)
            assert roadway(inside[0]) == "North"
            assert roadway(outside[0]) is None
            return [inside, outside], [(*inside, 1), (*outside, 2)]

    movie = clip(tmp_path)
    path = tmp_path / "camera.json"
    path.write_text(json.dumps(calibration))
    outputs = [tmp_path / "default", tmp_path / "original", tmp_path / "scaled"]
    result, original, _ = [
        run(movie, directory, Path("unused"), calibration=path, engine_factory=Inference, **options)
        for directory, options in zip(outputs, ({}, {"output_height": None}, {"output_height": 32}))
    ]
    assert result["video"]["requested_output_height"] == 720
    assert original["video"]["requested_output_height"] is None
    assert len({(directory / "frames.jsonl").read_bytes() for directory in outputs}) == 1
    assert json.loads((outputs[0] / "calibration.json").read_text()) == calibration
    assert result["unique_observed_tracks"] == 1
    assert result["traffic_measurements"]["approaches"]["North"] == dict(
        inbound_count=1, observed_tracks=1, peak_queued_vehicles=1, peak_stopped_vehicles=1,
        waiting_vehicle_seconds=pytest.approx(.4),
    )
    rows = [json.loads(row) for row in (outputs[0] / "frames.jsonl").read_text().splitlines()]
    assert rows[2]["traffic_measurements"]["counting_events"] == [
        dict(track_id=1, approach="North", timestamp_s=.4)
    ]
    assert all([t["track_id"] for t in row["tracks"]] == [1] for row in rows)
    assert all([d["vehicle_class"] for d in row["detections"]] == ["bus"] for row in rows)
    bad = deepcopy(calibration)
    bad["reference"]["height"] = 80
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="aspect ratio"):
        run(movie, tmp_path / "mismatched", Path("unused"), calibration=path, engine_factory=Inference)
    assert not (tmp_path / "mismatched").exists()


@pytest.mark.parametrize("bad_time", [0.1, 0.2])
def test_pipeline_breaks_continuity_on_sampled_and_unsampled_timestamp_fallback(
    monkeypatch, tmp_path, calibration, bad_time
):
    from backend.vision import pipeline

    timestamp = pipeline.timestamp

    def intermittent(raw, origin, previous, fps):
        now, origin, fallback = timestamp(raw, origin, previous, fps)
        return now, origin, fallback or now == pytest.approx(bad_time)

    class Crossing(Fake):
        def process(self, image, *, roadway):
            y = 20 if not self.n else 35
            self.n += 1
            detection = ([7, 1, 13, y], "bus", 0.9)
            return [detection], [(*detection, 1)]

    monkeypatch.setattr(pipeline, "timestamp", intermittent)
    movie = clip(tmp_path)
    path = tmp_path / "camera.json"
    path.write_text(json.dumps(calibration))
    output = tmp_path / "measured"
    result = run(movie, output, Path("unused"), engine_factory=Crossing, calibration=path)
    rows = [json.loads(line) for line in (output / "frames.jsonl").read_text().splitlines()]
    assert (rows[1]["traffic_measurements"] is None) == (bad_time == 0.2)
    assert result["warnings"] == ["Nominal timestamp fallback on 1 frames"]
    metrics = result["traffic_measurements"]
    assert metrics["invalid_timestamp_samples"] == int(bad_time == 0.2)
    assert metrics["approaches"]["North"]["inbound_count"] == 0


def test_traffic_overlay_marks_only_fresh_ground_points(calibration):
    from backend.vision.overlays import draw_traffic

    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    measured = TrafficMeasurements(calibration, 1.25)
    sample = measured.update(0.0, [(1, (.12, .55), "North")])
    first = np.zeros((360, 450, 3), np.uint8)
    held = first.copy()
    draw_traffic(cv2, first, measured.regions, sample, 0.0, fresh=True)
    draw_traffic(cv2, held, measured.regions, sample, 0.0, fresh=False)
    assert tuple(first[197, 54]) == (255, 255, 255)
    assert not held[197, 54].any()
    assert held[162, 54].any()  # configured counting segment


def test_unobserved_track_summary_and_valid_time_exclude_broken_intervals(calibration):
    measurement = TrafficMeasurements(calibration, 1.25)
    measurement.update(0, [(1, (.12, .3), "North")])
    measurement.update(.2, [])
    measurement.break_continuity()  # A fallback on an unsampled decoded frame.
    measurement.update(.4, [])
    measurement.update(.6, [])
    measurement.update(None, [])
    measurement.update(1, [])
    measurement.update(2, [])  # Longer than the calibrated maximum.
    measurement.update(2.2, [])
    report = measurement.summary()
    assert report["observation_s"] == pytest.approx(.6)
    assert report["approaches"]["North"]["observed_tracks"] == 1
    assert report["approaches"]["West"]["observed_tracks"] == 0


def test_archived_near_line_west_candidate_has_no_confirmed_arrival(calibration):
    west = dict(
        id="west", approach="West",
        polygon=[[.02,.67],[.34,.53],[.36,.65],[.02,.79]],
        counting_line=[[.15,.73],[.13,.63]], stop_line=[[.34,.64],[.32,.54]],
    )
    measurement = TrafficMeasurements(validate_calibration(dict(
        calibration, regions=[west], reference={"width":3840,"height":2160},
    )), 16 / 9)
    # Rounded sightings from the archived near-line track and its missed sample.
    for timestamp, point in [
        (12.638, (.1337,.6488)), (12.804, (.1343,.6492)), (13.013, None),
        (13.222, (.1355,.6485)), (13.430, (.1345,.649)), (13.639, (.1345,.6479)),
    ]:
        sample = measurement.update(timestamp, [(181, point, "West")] if point else [])
        assert sample["counting_events"] == []
    assert measurement.summary()["approaches"]["West"]["observed_tracks"] == 1

