from threading import Event

import pytest

from backend.sumo.decision_trace import DecisionTrace
from backend.sumo.runner import run_simulation
from backend.traffic.generator import TrafficDemandGenerator
from tests.test_sumo import make_request


@pytest.mark.parametrize("rates", [(0,0,0,0), (800,0,0,0), (300,300,300,300), (600,540,180,180)])
@pytest.mark.parametrize("adaptive", [False, True])
def test_trace_parity(rates, adaptive):
    request = make_request(rates, adaptive=adaptive, duration=60)
    def execute(trace):
        schedule = TrafficDemandGenerator(request.demand, request.seed, request.duration_s).generate_schedule()
        return run_simulation(request, schedule, Event(), trace=trace)

    first, second = DecisionTrace(), DecisionTrace()
    baseline = execute(None)
    assert execute(first) == baseline
    assert execute(second) == baseline
    assert first.events == second.events
    assert first.intervals == second.intervals
    times = [e["time_s"] for e in first.events]
    assert times == sorted(times)
    summary = first.summary()
    assert sum(summary["green_s"].values()) + sum(summary["clearance_s"].values()) == pytest.approx(60)
    for event in first.events:
        if event["kind"] == "request" and adaptive:
            assert event["target"] == event["tied_in_priority_order"][0]
        if event["kind"] == "green_budget" and adaptive:
            assert event["requested_s"] == pytest.approx(6 + event["extension_s"])


def test_partial_export_preserves_safety_failure(monkeypatch, tmp_path):
    import json
    import sys
    from backend import trace_pair
    from backend.sumo.runner import SafetyViolation

    def fail(request, schedule, cancel, *, capture_replay, trace):
        trace.metadata["step_s"] = 0.1
        raise SafetyViolation("injected reservation breach")

    destination = tmp_path / "failed"
    monkeypatch.setattr(sys, "argv", ["trace_pair", str(destination)])
    monkeypatch.setattr(trace_pair, "run_simulation", fail)
    with pytest.raises(SafetyViolation, match="injected reservation breach"):
        trace_pair.main()
    partial = json.loads((destination / "fixed_time.json").read_text())
    assert partial["status"] == "failed"
    assert partial["error_type"] == "SafetyViolation"
    assert partial["configuration"]["step_s"] == 0.1
    assert "metrics" not in partial
