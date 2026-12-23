"""Geometry and validation for versioned, fixed-camera calibrations."""

import json
import math

APPROACHES = ("North", "South", "East", "West")
EPS = 1e-9
CALIBRATION_LIMIT = 64 * 1024
DEFAULT_SETTINGS = dict(stop_radius=0.003, stop_seconds=1.0, max_gap_seconds=0.75)


def orient(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def on_segment(a, b, p):
    return abs(orient(a, b, p)) <= EPS and all(
        min(x, y) - EPS <= z <= max(x, y) + EPS for x, y, z in zip(a, b, p)
    )


def side(a, b, p):
    value = orient(a, b, p)
    return 1 if value > EPS else -1 if value < -EPS else 0


def intersects(a, b, c, d):
    return (
        side(a, b, c) * side(a, b, d) < 0
        and side(c, d, a) * side(c, d, b) < 0
    ) or any(
        on_segment(x, y, p) for x, y, p in
        ((a, b, c), (a, b, d), (c, d, a), (c, d, b))
    )


def edges(polygon):
    return zip(polygon, polygon[1:] + polygon[:1])


def contains(polygon, point, *, boundary=True):
    x, y = point
    inside = False
    for a, b in edges(polygon):
        if on_segment(a, b, point):
            return boundary
        if (a[1] > y) != (b[1] > y):
            if x < a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]):
                inside = not inside
    return inside


def midpoint(a, b):
    return tuple((x + y) / 2 for x, y in zip(a, b))


def valid_point(point):
    return isinstance(point, list) and len(point) == 2 and all(
        type(v) in (int, float) and 0 <= v <= 1 for v in point
    )


def segment_in_region(polygon, a, b):
    # Partition the segment at boundary contacts, including concave vertices.
    points = [a, b]
    for c, d in edges(polygon):
        if side(a, b, c) * side(a, b, d) < 0 and intersects(a, b, c, d):
            u, v = orient(c, d, a), orient(c, d, b)
            t = u / (u - v)
            points.append(tuple(x + t * (y - x) for x, y in zip(a, b)))
        points.extend(p for p in (c, d) if on_segment(a, b, p))
    points.sort(key=lambda p: math.dist(a, p))
    return (
        contains(polygon, a)
        and contains(polygon, b)
        and all(contains(polygon, midpoint(c, d)) for c, d in zip(points, points[1:]))
    )


def validate_calibration(data):
    if (
        not isinstance(data, dict)
        or type(data.get("schema_version")) is not int
        or data["schema_version"] not in (1, 2)
        or data.get("coordinate_space") != "upright_normalized"
    ):
        raise ValueError("Expected calibration v1 or v2 in upright_normalized coordinates")
    camera = data.get("camera_id")
    if not isinstance(camera, str) or not camera.strip() or len(camera) > 100 or not camera.isprintable():
        raise ValueError("Enter a camera ID of 1 to 100 printable characters")
    measured = data["schema_version"] == 2
    regions = data.get("regions")
    if not isinstance(regions, list) or not 1 <= len(regions) <= (4 if measured else 64):
        raise ValueError("Calibration requires at least one road region (up to four approaches for v2)")
    names = set()
    approaches = {}
    for region in regions:
        name = region.get("id") if isinstance(region, dict) else None
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("Road regions require distinct nonempty IDs")
        names.add(name)
        polygon = region.get("polygon")
        if not isinstance(polygon, list) or not 3 <= len(polygon) <= 64:
            raise ValueError(f"Road region {name} requires 3 to 64 vertices")
        if not all(map(valid_point, polygon)):
            raise ValueError(f"Road region {name} coordinates must be finite and within [0, 1]")
        if len(set(map(tuple, polygon))) != len(polygon):
            raise ValueError(f"Road region {name} repeats a vertex")
        sides = list(edges(polygon))
        area = math.fsum(orient((0, 0), a, b) for a, b in sides)
        if abs(area) < EPS:
            raise ValueError(f"Road region {name} has zero area")
        for i, (a, b) in enumerate(sides):
            c = polygon[(i + 2) % len(polygon)]
            if on_segment(a, b, c) or on_segment(b, c, a):
                raise ValueError(f"Road region {name} has overlapping adjacent edges")
            for j, (c, d) in enumerate(sides[i + 2:], i + 2):
                if (i != 0 or j != len(sides) - 1) and intersects(a, b, c, d):
                    raise ValueError(f"Road region {name} crosses itself")
        if not measured:
            continue
        direction = region.get("approach")
        if direction not in APPROACHES or direction in approaches:
            raise ValueError("Each road region requires a distinct North, South, East or West approach")
        for other, other_polygon in approaches.items():
            if (
                any(intersects(a, b, c, d) for a, b in sides for c, d in edges(other_polygon))
                or contains(other_polygon, polygon[0])
                or contains(polygon, other_polygon[0])
            ):
                raise ValueError(f"{direction} and {other} road regions must have a gap between them")
        approaches[direction] = polygon
        for field in ("counting_line", "stop_line"):
            line = region.get(field)
            if not isinstance(line, list) or len(line) != 2 or not all(map(valid_point, line)):
                raise ValueError(f"{direction} {field.replace('_', ' ')} requires two points")
            a, b = line
            if (
                math.dist(a, b) < 1e-4
                or not contains(polygon, midpoint(a, b), boundary=False)
                or not segment_in_region(polygon, a, b)
            ):
                raise ValueError(f"{direction} {field.replace('_', ' ')} must run inside its road region")
    if measured:
        reference = data.get("reference")
        if not isinstance(reference, dict) or not all(
            type(reference.get(k)) is int and 1 <= reference[k] <= 16384 for k in ("width", "height")
        ):
            raise ValueError("Calibration requires the upright reference video dimensions")
        settings = data.get("settings", {})
        if not isinstance(settings, dict):
            raise ValueError("Measurement settings must be an object")
        limits = dict(stop_radius=(0.0001, 0.1), stop_seconds=(0.1, 60), max_gap_seconds=(0.05, 10))
        for key, (low, high) in limits.items():
            value = settings.get(key, DEFAULT_SETTINGS[key])
            if type(value) not in (int, float) or not low <= value <= high:
                raise ValueError(f"{key} must be between {low} and {high}")
    return data


def parse_calibration(raw):
    if len(raw.encode("utf-8")) > CALIBRATION_LIMIT:
        raise ValueError("Calibration exceeds 64 KiB")
    try:
        return validate_calibration(json.loads(raw, parse_constant=_invalid_constant))
    except (RecursionError, UnicodeError) as exc:
        raise ValueError("Invalid calibration JSON") from exc


def _invalid_constant(value):
    raise ValueError(f"Invalid JSON number: {value}")


def load_calibration(path):
    if path.stat().st_size > CALIBRATION_LIMIT:
        raise ValueError("Calibration exceeds 64 KiB")
    return parse_calibration(path.read_text(encoding="utf-8-sig"))
