"""Track-based observations in image space, independent of signal control."""

from dataclasses import dataclass
import math

from .calibration import (
    APPROACHES, DEFAULT_SETTINGS, contains, intersects, orient, segment_in_region,
)


def ground_point(box, width, height):
    left = max(0, min(width, box[0]))
    right = max(0, min(width, box[2]))
    return ((left + right) / (2 * width), max(0, min(height, box[3])) / height)


def frame_metrics():
    return dict(inbound_count=0, queued_vehicles=0, stopped_vehicles=0, waiting_vehicle_seconds=0.0)


@dataclass
class Sighting:
    approach: str
    point: tuple
    time: float
    anchor: tuple
    stationary_since: float
    armed: bool = False
    crossed_line: bool = False
    stopped: bool = False


class TrafficMeasurements:
    def __init__(self, calibration, display_aspect):
        ref = calibration["reference"]
        if abs(display_aspect / (ref["width"] / ref["height"]) - 1) > 0.01:
            raise ValueError("Recording aspect ratio differs from the calibration reference")
        self.settings = DEFAULT_SETTINGS | {
            key: value for key, value in calibration.get("settings", {}).items()
            if key in DEFAULT_SETTINGS
        }
        self.regions = {r["approach"]: r for r in calibration["regions"]}
        self.regions = {name: self.regions[name] for name in APPROACHES if name in self.regions}
        diagonal = math.hypot(display_aspect, 1)
        self.scale = (display_aspect / diagonal, 1 / diagonal)
        self.previous = {}
        self.counted = set()
        self.totals = {
            name: dict(inbound_count=0, peak_queued_vehicles=0, peak_stopped_vehicles=0,
                       waiting_vehicle_seconds=0.0)
            for name in self.regions
        }
        self.waits = {}
        self.valid_samples = self.invalid_samples = 0
        self.observation_s = 0.0
        self.last_sample_s = None
        self.observed = {name: set() for name in self.regions}
        self.gate_gap_s = min(1.0, self.settings["max_gap_seconds"])

    def approach(self, point):
        return next(
            (name for name, region in self.regions.items() if contains(region["polygon"], point)),
            None,
        )

    def image_point(self, point):
        return tuple(coordinate * factor for coordinate, factor in zip(point, self.scale))

    def break_continuity(self):
        self.previous.clear()
        self.last_sample_s = None

    def update(self, now, sightings):
        if now is None:
            self.break_continuity()
            self.invalid_samples += 1
            return None
        if self.last_sample_s is not None:
            gap = now - self.last_sample_s
            if 0 < gap <= self.gate_gap_s + 1e-9:
                self.observation_s += gap
        self.last_sample_s = now
        self.valid_samples += 1
        current = {}
        approaches = {name: frame_metrics() for name in self.regions}
        events, vehicles = [], []
        for track_id, point, name in sightings:
            if track_id in current:
                continue
            self.observed[name].add(track_id)
            region = self.regions[name]
            totals = self.totals[name]
            metrics = approaches[name]
            previous = self.previous.get(track_id)
            if previous is not None and (
                previous.approach != name
                or not 0 < now - previous.time <= self.settings["max_gap_seconds"] + 1e-9
                or not segment_in_region(region["polygon"], previous.point, point)
            ):
                previous = None

            state = Sighting(name, point, now, point, now)
            current[track_id] = state
            a, b = region["counting_line"]
            image_a, image_b = self.image_point(a), self.image_point(b)
            line_length = math.dist(image_a, image_b)
            distance = orient(image_a, image_b, self.image_point(point)) / line_length
            # Preserve a small deadband even when the operator tunes the stop threshold.
            margin = min(0.001, line_length / 20)
            if distance < -margin:
                state.armed = True
            elif previous is not None and now - previous.time <= self.gate_gap_s + 1e-9:
                state.armed = previous.armed
                old_side = orient(a, b, previous.point)
                new_side = orient(a, b, point)
                state.crossed_line = previous.crossed_line and new_side >= 0
                if old_side <= 0 <= new_side and old_side < new_side:
                    state.crossed_line |= intersects(previous.point, point, a, b)
                if state.armed and state.crossed_line and distance > margin:
                    state.armed = state.crossed_line = False
                    if track_id not in self.counted:
                        self.counted.add(track_id)
                        totals["inbound_count"] += 1
                        events.append(dict(track_id=track_id, approach=name, timestamp_s=now))

            # Stationarity is bounded displacement from an anchor, avoiding slow drift.
            stationary_s = 0.0
            if previous is not None and math.dist(
                self.image_point(previous.anchor), self.image_point(point)
            ) <= self.settings["stop_radius"]:
                state.anchor = previous.anchor
                state.stationary_since = previous.stationary_since
                stationary_s = now - state.stationary_since
                state.stopped = stationary_s + 1e-9 >= self.settings["stop_seconds"]
                if state.stopped:
                    elapsed = now - previous.time if previous.stopped else stationary_s
                    key = (name, track_id)
                    self.waits[key] = self.waits.get(key, 0.0) + elapsed
                    totals["waiting_vehicle_seconds"] += elapsed
            queued = state.stopped and orient(*region["stop_line"], point) < -1e-9
            metrics["stopped_vehicles"] += state.stopped
            metrics["queued_vehicles"] += queued
            vehicles.append(dict(
                track_id=track_id, approach=name, ground_point=point, stopped=state.stopped, queued=queued,
                waiting_s=self.waits.get((name, track_id), 0.0),
            ))

        self.previous = current
        for name, metrics in approaches.items():
            totals = self.totals[name]
            metrics.update(
                inbound_count=totals["inbound_count"],
                observed_tracks=len(self.observed[name]),
                waiting_vehicle_seconds=totals["waiting_vehicle_seconds"],
            )
            for key in ("queued_vehicles", "stopped_vehicles"):
                peak = "peak_" + key
                totals[peak] = max(totals[peak], metrics[key])
        return dict(approaches=approaches, counting_events=events, vehicles=vehicles)

    def summary(self):
        return dict(
            schema_version=2,
            settings=self.settings,
            valid_samples=self.valid_samples,
            invalid_timestamp_samples=self.invalid_samples,
            observation_s=self.observation_s,
            approaches={
                name: dict(totals, observed_tracks=len(self.observed[name]))
                for name, totals in self.totals.items()
            } if self.valid_samples else {},
            waits=[
                dict(approach=approach, track_id=track_id, waiting_s=seconds)
                for (approach, track_id), seconds in self.waits.items()
            ],
        )
