from threading import Event

import pytest

from backend.controllers.fair_selection import FairSelection
from backend.controllers.retention import FAIR
from backend.evaluate_fair import age_metrics, schedule_for
from backend.schemas.models import Direction as D
from backend.sumo.decision_trace import DecisionTrace
from backend.sumo.runner import run_simulation
from tests.test_sumo import make_request, assert_trajectory_safety


def test_presence_and_service_have_independent_clocks():
    f = FairSelection()
    f.observe(0.1, {D.EAST: "car1"})
    f.observe(0.2, {D.EAST: "car2"})
    e = f.episodes[D.EAST]
    assert e.start == 0.1 and e.last_service is None
    assert e.ages(0.3) == (0.2, 0.2)
    f.admitted(0.3, D.EAST)
    f.observe(0.4, [D.EAST])
    assert e.admissions == 1 and e.ages(0.4) == (0.1, 0.3)
    f.observe(0.5, [])
    f.observe(0.6, [D.EAST])
    e = f.episodes[D.EAST]
    assert e.start == 0.6 and e.last_service is None and e.admissions == 0


def test_exact_scores_then_service_then_episode_then_rotation(monkeypatch):
    priorities = {0: 0.0, 1: 1.0, 2: 1.000000000000001}
    monkeypatch.setattr(
        "backend.controllers.fair_selection._priority", lambda q, w: priorities[q]
    )
    queues = dict.fromkeys(D, 1)
    waits = dict.fromkeys(D, 0.0)
    f = FairSelection(None)
    f.observe(1, [D.WEST])
    f.observe(2, list(D))
    queues[D.SOUTH] = 2
    assert f.choose(50, D.NORTH, queues, waits)[0] == D.SOUTH
    queues[D.SOUTH] = 1
    assert f.choose(50, D.NORTH, queues, waits)[0] == D.WEST
    for d in D:
        f.admitted(50, d)
    assert f.choose(51, D.NORTH, queues, waits)[0] == D.WEST
    f.observe(52, [])
    f.observe(53, list(reversed(D)))
    assert f.choose(54, D.SOUTH, dict(reversed(queues.items())), waits)[0] == D.EAST


def test_guard_at_boundary_and_multiple_overdue():
    f = FairSelection(45)
    queues = dict.fromkeys(D, 0)
    waits = dict.fromkeys(D, 0.0)
    queues[D.SOUTH] = 20
    f.observe(0.1, [D.WEST, D.EAST])
    f.observe(40, [D.WEST, D.EAST, D.SOUTH])
    assert f.choose(45, D.NORTH, queues, waits)[0] == D.SOUTH
    chosen, detail = f.choose(45.1, D.NORTH, queues, waits)
    assert chosen == D.EAST and detail["guard_changed_winner"]
    assert detail["overdue"] == [D.EAST, D.WEST]
    f.observe(46, [D.SOUTH])
    assert f.choose(46, D.NORTH, queues, waits)[1]["overdue"] == []


@pytest.mark.parametrize(
    "name,rates,duration",
    [
        ("Zero", (0,) * 4, 60),
        *(
            ("Single", tuple(1500 if i == j else 0 for i in range(4)), 120)
            for j in range(4)
        ),
        ("Balanced", (300,) * 4, 120),
        ("NS", (600, 540, 180, 180), 120),
        ("EW", (180, 180, 540, 600), 120),
        ("Asymmetric", (1500, 90, 300, 90), 120),
        ("Staggered saturation", (0,) * 4, 240),
        ("Returning east", (0,) * 4, 180),
    ],
)
def test_fair_sumo(name, rates, duration):
    request = make_request(rates, adaptive=True, seed=1, duration=duration)
    request.controller.rule_set_id = FAIR
    _, cars = schedule_for(name, rates, 1, duration)
    trace = DecisionTrace()
    result = run_simulation(request, cars, Event(), trace=trace)
    assert_trajectory_safety(result)
    assert result == run_simulation(request, cars, Event())
    events = [e for e in trace.events if e["kind"] == "request"]
    if name == "Staggered saturation":
        second = DecisionTrace()
        assert result == run_simulation(request, cars, Event(), trace=second)
        assert trace.events == second.events
        legacy = make_request(rates, adaptive=True, seed=1, duration=duration)
        baseline = DecisionTrace()
        run_simulation(legacy, cars, Event(), capture_replay=False, trace=baseline)
        first = next(e for e in baseline.events if e["kind"] == "request")
        assert first["time_s"] == events[0]["time_s"]
        assert first["target"] == D.SOUTH and events[0]["target"] == D.WEST
        assert any(
            len(e["fuzzy_ties"]) > 1 and e["target"] != e["fuzzy_ties"][0]
            for e in events
        )
    if name == "Returning east":
        starts = {e["history"][D.EAST]["start"] for e in events}
        assert len(starts - {None}) >= 2


def test_real_multiple_overdue_and_lower_priority_override():
    rates = (600, 540, 180, 180)
    request = make_request(rates, adaptive=True, seed=101, duration=300)
    request.controller.rule_set_id = FAIR
    _, cars = schedule_for("NS-heavy", rates, 101, 300)
    trace = DecisionTrace()
    result = run_simulation(request, cars, Event(), trace=trace)
    assert_trajectory_safety(result)
    requests = [e for e in trace.events if e["kind"] == "request"]
    assert any(len(e["overdue"]) > 1 for e in requests)
    assert any(
        e["guard_changed_winner"]
        and e["scores"][e["target"]] < max(e["scores"].values())
        for e in requests
    )


@pytest.mark.parametrize("policy", ["plan-v1", "ruleset-v1", "ruleset-v2-retention"])
def test_legacy_against_archived_retention_case(policy):
    import json
    from pathlib import Path
    from backend.evaluate_retention import measure

    archive = Path(__file__).parents[1] / "docs/retention_results.json"
    expected = next(
        r
        for r in json.loads(archive.read_text())
        if r["case"] == "North-only" and r["policy"] == policy
    )
    rates = expected["demand_vph"]
    req = make_request(rates, adaptive=policy != "plan-v1", seed=7, duration=120)
    if policy != "plan-v1":
        req.controller.rule_set_id = policy
    _, schedule = schedule_for("North-only", rates, 7, 120)
    trace = DecisionTrace()
    run = run_simulation(req, schedule, Event(), capture_replay=False, trace=trace)
    for field, value in measure(run, trace).items():
        assert value == expected[field]


def test_v3_guard_configuration(monkeypatch):
    monkeypatch.setenv("TRAFFIC_FAIR_WAIT_S", "off")
    assert FairSelection.configured().threshold is None
    monkeypatch.setenv("TRAFFIC_FAIR_WAIT_S", "12.5")
    assert FairSelection.configured().threshold == 12.5
    monkeypatch.setenv("TRAFFIC_FAIR_WAIT_S", "nan")
    with pytest.raises(ValueError):
        FairSelection.configured()


def test_v3_partial_failure_propagation(monkeypatch, tmp_path):
    import json
    import sys
    from backend import trace_pair
    from backend.sumo.runner import SafetyViolation

    def fail_on_choice(*args, **kwargs):
        raise SafetyViolation("injected failure at selection")

    monkeypatch.setattr(FairSelection, "choose", fail_on_choice)
    out = tmp_path / "partial"
    monkeypatch.setattr(sys, "argv", ["trace_pair", str(out), "--rule-set", FAIR])
    with pytest.raises(SafetyViolation):
        trace_pair.main()
    partial = json.loads((out / "mamdani.json").read_text())
    assert partial["status"] == "failed" and partial["events"]
    assert partial["configuration"]["policy"] == FAIR


def test_equal_priority_and_service_age_prefer_older_episode():
    selector = FairSelection(None)
    selector.observe(1.0, [D.WEST])
    selector.observe(2.0, [D.SOUTH, D.WEST])
    selector.admitted(3.0, D.WEST)
    selector.admitted(4.0, D.SOUTH)
    selector.admitted(4.0, D.WEST)
    chosen, detail = selector.choose(
        5.0, D.NORTH, dict.fromkeys(D, 1), dict.fromkeys(D, 0)
    )
    assert detail["fuzzy_ties"] == [D.SOUTH, D.EAST, D.WEST]
    assert (
        detail["history"][D.SOUTH]["service_age_s"]
        == detail["history"][D.WEST]["service_age_s"]
        == 1
    )
    assert (
        detail["history"][D.WEST]["episode_age_s"]
        > detail["history"][D.SOUTH]["episode_age_s"]
    )
    assert chosen == D.WEST
    assert detail["reason"] == "fairness_tie"


@pytest.mark.parametrize(
    "current, successor",
    [
        (D.NORTH, D.SOUTH),
        (D.SOUTH, D.EAST),
        (D.EAST, D.WEST),
        (D.WEST, D.NORTH),
    ],
)
def test_complete_age_tie_uses_cyclic_successor(current, successor):
    selector = FairSelection(None)
    selector.observe(1.0, list(reversed(D)))
    chosen, detail = selector.choose(
        2.0, current, dict.fromkeys(D, 1), dict.fromkeys(D, 0)
    )
    assert len(detail["fuzzy_ties"]) == 3
    assert chosen == successor
    assert detail["reason"] == "rotating_tie"


def test_age_reconstruction_preserves_same_timestamp_admissions():
    # Synthetic trace: the single-junction runner admits at most one vehicle per tick.
    trace = DecisionTrace()
    trace.metadata["step_s"] = 0.1
    trace.intervals = [
        {"start": 0, "end": 0.5, "state": {"inbound": [D.NORTH, D.WEST]}}
    ]
    trace.events = [
        {"kind": "admission", "time_s": 0.3, "current": d} for d in (D.NORTH, D.WEST)
    ]
    peak, presence = age_metrics(trace)
    assert peak == {D.NORTH: 0.2, D.SOUTH: 0, D.EAST: 0, D.WEST: 0.2}
    assert presence == {D.NORTH: 0.5, D.SOUTH: 0, D.EAST: 0, D.WEST: 0.5}
