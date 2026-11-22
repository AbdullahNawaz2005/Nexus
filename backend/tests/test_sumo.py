import math
from pathlib import Path
from threading import Event
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pytest

from backend.controllers.fuzzy import MamdaniFuzzyController
from backend.schemas.models import Direction, SignalColor, SimulationRequest, TurnType
from backend.sumo.network import NetworkGenerator
from backend.sumo.runner import run_simulation
from backend.traffic.generator import TrafficDemandGenerator, VehicleSpawn


SCENARIOS = {
    "balanced": (300, 300, 300, 300),
    "NS-heavy": (600, 540, 180, 180),
    "EW-heavy": (180, 180, 540, 600),
    "zero": (0, 0, 0, 0),
}
# Independent expected outbound legs, indexed by right, straight, left.
DESTINATIONS = {"N": "WSE", "S": "ENW", "E": "NWS", "W": "SEN"}
TURNS = (TurnType.RIGHT, TurnType.STRAIGHT, TurnType.LEFT)


def make_request(rates=(300, 300, 300, 300), *, adaptive=False, duration=120, seed=42):
    return SimulationRequest(
        network_id="junction-v1", demand=dict(zip(Direction, rates)), seed=seed,
        duration_s=duration, analysis_job_id=None,
        controller=(dict(kind="mamdani", rule_set_id="ruleset-v1") if adaptive
                    else dict(kind="fixed_time", plan_id="plan-v1")),
    )


@pytest.fixture(scope="module")
def compiled_net():
    with TemporaryDirectory(prefix="traffic-ai-routes-") as path:
        yield NetworkGenerator(Path(path)).generate()


@pytest.mark.parametrize(("direction", "turn"), [(d, t) for d in Direction for t in TURNS])
def test_compiled_route(compiled_net, direction, turn):
    source = direction.value[0].upper()
    target = DESTINATIONS[source][TURNS.index(turn)]
    links = ET.parse(compiled_net).findall("./connection[@tl='center']")
    assert len(links) == 12
    assert len({link.get("linkIndex") for link in links}) == 12
    link, = [link for link in links if (link.get("from"), link.get("to"))
             == (f"edge_{source}_in", f"edge_{target}_out")]
    assert link.get("dir") == turn.value[0]
    spawn = VehicleSpawn("route_test", direction, turn, 0.1525)
    routes = ET.parse(NetworkGenerator(Path(compiled_net).parent).write_routes_file([spawn]))
    vehicle = routes.find("vehicle")
    assert float(vehicle.get("depart")) == pytest.approx(spawn.spawn_time_s)
    route = routes.find(f"./route[@id='{vehicle.get('route')}']")
    assert route.get("edges") == f"edge_{source}_in edge_{target}_out"
    stop = vehicle.find("stop")
    lane = ET.parse(compiled_net).find(f"./edge[@id='edge_{source}_in']/lane")
    assert stop.get("lane") == lane.get("id")
    assert float(stop.get("endPos")) < float(lane.get("length"))


def assert_trajectory_safety(output):
    """Independently audit replay car envelopes and signal clearance at 10 Hz."""
    amber_since = all_red_since = None
    previous = None
    occupied_frames = 0
    for frame in output.frames:
        active = [(direction, color) for direction, color in frame.signals.items()
                  if color != SignalColor.RED]
        assert len(active) <= 1
        occupancy = 0
        for car in frame.vehicles:
            angle = math.radians(car.heading_deg)
            dx, dy = math.sin(angle), math.cos(angle)
            corners = [(car.x_m - back * dx + side * dy, car.y_m - back * dy - side * dx)
                       for back in (0, 4.5) for side in (-0.9, 0.9)]
            xs, ys = zip(*corners)
            # Use the footprint's bounding box, a conservative check around the whole junction.
            if min(xs) <= 7.2 and max(xs) >= -7.2 and min(ys) <= 7.2 and max(ys) >= -7.2:
                occupancy += 1
        assert occupancy <= 1, (frame.time_s, occupancy)
        occupied_frames += occupancy
        signal = active[0] if active else None
        if signal == previous:
            continue
        if signal is None:
            assert previous[1] == SignalColor.AMBER
            assert frame.time_s - amber_since == pytest.approx(3)
            all_red_since = frame.time_s
        elif signal[1] == SignalColor.AMBER:
            assert previous == (signal[0], SignalColor.GREEN)
            amber_since = frame.time_s
        elif frame.time_s:
            assert previous is None
            assert frame.time_s - all_red_since >= 2 - 1e-9
        previous = signal
    return occupied_frames


@pytest.mark.parametrize("adaptive", [False, True], ids=["fixed", "mamdani"])
def test_close_following_traffic_and_all_twelve_trajectory_movements(adaptive, monkeypatch):
    evaluations = {"priority": 0, "duration": 0}
    rank = MamdaniFuzzyController.select_next_approach
    extension = MamdaniFuzzyController.evaluate_green_extension

    def observe_priority(*args):
        evaluations["priority"] += 1
        return rank(*args)

    def observe_duration(self, *args):
        evaluations["duration"] += 1
        return extension(self, *args)

    monkeypatch.setattr(MamdaniFuzzyController, "select_next_approach", staticmethod(observe_priority))
    monkeypatch.setattr(MamdaniFuzzyController, "evaluate_green_extension", observe_duration)
    request = make_request(adaptive=adaptive, duration=220)
    schedule = [VehicleSpawn(f"{d.value}-{i}", d, TURNS[i % 3], i * 0.1)
                for d in Direction for i in range(12)]
    output = run_simulation(request, schedule, Event())
    assert output.peak_occupancy == 1
    assert all(value > 1 if adaptive else value == 0 for value in evaluations.values())
    assert output.cleared_movements == {(d, t) for d in Direction for t in TURNS}
    assert assert_trajectory_safety(output) > 0
    assert any(sum(v.approach == Direction.NORTH for v in f.vehicles) >= 8 for f in output.frames)
    outbound = {}
    for frame in output.frames:
        for car in frame.vehicles:
            if abs(car.x_m) > 15 or abs(car.y_m) > 15:
                outbound[car.vehicle_id] = car
    for direction, turn in output.cleared_movements:
        expected = DESTINATIONS[direction.value[0].upper()][TURNS.index(turn)]
        heading = dict(N=0, E=90, S=180, W=270)[expected]
        cars = [car for car in outbound.values() if car.approach == direction and car.turn == turn]
        assert any(car.heading_deg == pytest.approx(heading) for car in cars)
    print(f"stress {request.controller.kind}: scheduled={len(schedule)}, "
          f"occupied_steps={output.occupied_steps}, exited={output.metrics.exited_vehicles}, "
          f"movements={len(output.cleared_movements)}, peak={output.peak_occupancy}")


@pytest.mark.parametrize("name", SCENARIOS)
def test_matched_sumo_experiments(name):
    fixed = make_request(SCENARIOS[name])
    adaptive = make_request(SCENARIOS[name], adaptive=True)
    schedule = TrafficDemandGenerator(fixed.demand, fixed.seed, fixed.duration_s).generate_schedule()
    a = run_simulation(fixed, schedule, Event())
    b = run_simulation(adaptive, schedule, Event())
    assert a.schedule == b.schedule
    assert a.network_hash == b.network_hash
    assert a.sumo_version == b.sumo_version
    first_amber = next(frame.time_s for frame in a.frames if SignalColor.AMBER in frame.signals.values())
    assert first_amber == 12
    for output in (a, b):
        assert output.frames[0].time_s == 0
        assert output.frames[-1].time_s == fixed.duration_s
        assert len(output.frames) == 1201
        placed = {car.vehicle_id for frame in output.frames for car in frame.vehicles}
        remaining = {car.vehicle_id for car in output.frames[-1].vehicles}
        assert output.metrics.exited_vehicles == len(placed - remaining)
        assert output.peak_occupancy == bool(schedule)
        assert_trajectory_safety(output)
        if schedule:
            assert output.metrics.mean_stopped_s > 0
            assert output.metrics.mean_queue_vehicles > 0
            assert output.metrics.mean_stopped_s * len(schedule) == pytest.approx(
                output.metrics.mean_queue_vehicles * fixed.duration_s, abs=0.015)
        else:
            assert output.metrics.mean_stopped_s is None
            assert output.metrics.mean_queue_vehicles == 0
    print(f"{a.sumo_version} {name}: scheduled={len(schedule)}, fixed={a.metrics.model_dump()}, "
          f"mamdani={b.metrics.model_dump()}, occupied_steps={a.occupied_steps}/{b.occupied_steps}")
