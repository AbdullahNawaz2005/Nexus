import numpy as np
import pytest

from backend.controllers.fixed_time import FixedTimeController
from backend.controllers.fuzzy import MamdaniFuzzyController, _priority, _trapmf
from backend.controllers.safety_supervisor import Phase, SafetySupervisor
from backend.metrics.collector import MetricsCollector
from backend.schemas.models import Direction as D, TrafficDemand
from backend.traffic.generator import TrafficDemandGenerator


@pytest.mark.parametrize(("corners", "expected"), [
    ((0, 0, 2, 4), [0, 1, 1, 1, 0.5, 0, 0]),
    ((0, 2, 4, 4), [0, 0, 0.5, 1, 1, 1, 0]),
    ((0, 2, 2, 4), [0, 0, 0.5, 1, 0.5, 0, 0]),
    ((2, 2, 2, 2), [0, 0, 0, 1, 0, 0, 0]),
])
def test_trapezoid_and_shoulders(corners, expected):
    np.testing.assert_array_equal(_trapmf(np.arange(-1, 6), *corners), expected)


def test_priority_mamdani_rule_centroids_and_tie():
    fuzzy = MamdaniFuzzyController()
    assert _priority(7, 30) == pytest.approx(50)
    assert _priority(20, 60) > 90
    assert _priority(0, 0) < 15
    assert _priority(4, 17) != _priority(4, 19)
    assert fuzzy.get_next_approach({D.EAST: 18, D.SOUTH: 1}, {D.SOUTH: 55}, D.NORTH) == D.SOUTH
    assert fuzzy.get_next_approach({}, {}, D.NORTH) == D.SOUTH
    assert fuzzy.get_next_approach({D.NORTH: 20}, {D.NORTH: 60}, D.NORTH) == D.SOUTH


def test_green_mamdani_rule_centroids_and_competition():
    fuzzy = MamdaniFuzzyController()
    assert fuzzy.evaluate_green_extension(0, 0, 0) == pytest.approx(5)
    assert fuzzy.evaluate_green_extension(7, 7, 0) == pytest.approx(9)
    assert fuzzy.evaluate_green_extension(50, 0, 0) == fuzzy.evaluate_green_extension(20, 0, 0)
    assert fuzzy.get_green_duration(D.NORTH, {D.NORTH: 17}, {}) > 18
    assert fuzzy.get_green_duration(D.NORTH, {D.NORTH: 17, D.WEST: 20}, {D.WEST: 60}) < 8


def test_fixed_controller_completes_cycle():
    fixed = FixedTimeController()
    ordered = list(D)
    assert [fixed.get_next_approach({}, {}, d) for d in ordered] == ordered[1:] + ordered[:1]
    assert all(fixed.get_green_duration(d, {}, {}) == 12 for d in ordered)


def test_pre_admission_and_clearance_interlock():
    s = SafetySupervisor()
    assert not s.try_grant_admission("wrong", D.SOUTH)
    assert s.try_grant_admission("first", D.NORTH)
    assert not s.try_grant_admission("follower", D.NORTH)
    s.request_phase_change(D.SOUTH)
    assert s.phase == Phase.YELLOW
    s.update(2.9, [])
    assert s.phase == Phase.YELLOW
    s.update(0.1, [])
    assert s.phase == Phase.ALL_RED
    assert not s.try_grant_admission("other", D.SOUTH)
    s.update(2, [])
    assert s.phase == Phase.ALL_RED
    s.vehicle_cleared_zone("wrong")
    assert s.active_reservation_vehicle_id == "first"
    s.vehicle_cleared_zone("first")
    s.update(0.1, ["unexpected"])
    assert s.phase == Phase.ALL_RED
    s.update(0.1, [])
    assert s.is_green_for(D.SOUTH)


def test_demand_reproducibility_and_independent_approaches():
    rates = TrafficDemand(north=300, south=540, east=180, west=600)
    schedule = TrafficDemandGenerator(rates, 42, 120).generate_schedule()
    assert schedule == TrafficDemandGenerator(rates, 42, 120).generate_schedule()
    assert schedule != TrafficDemandGenerator(rates, 43, 120).generate_schedule()
    assert len({s.vehicle_id for s in schedule}) == len(schedule)
    assert [s.spawn_time_s for s in schedule] == sorted(s.spawn_time_s for s in schedule)
    assert all(0 <= s.spawn_time_s < 120 for s in schedule)
    modified = rates.model_copy(update={"east": 0})
    assert [s for s in schedule if s.approach != D.EAST] == (
        TrafficDemandGenerator(modified, 42, 120).generate_schedule()
    )
    assert TrafficDemandGenerator(TrafficDemand(north=0, south=0, east=0, west=0), 1, 2).total_scheduled() == 0


def test_metrics_denominators_and_partial_interval():
    metrics = MetricsCollector(0.25, 3)
    metrics.record_step(2)
    metrics.record_step(1, newly_exited=1)
    metrics.record_step(1, step_s=0.05)
    assert metrics.compute().model_dump() == {
        "mean_stopped_s": 0.1167, "mean_queue_vehicles": 1.4, "exited_vehicles": 1,
    }
    assert MetricsCollector(120, 0).compute().mean_stopped_s is None
