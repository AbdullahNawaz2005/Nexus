import json
from pathlib import Path
from threading import Event

import pytest

from backend.controllers.retention import FAIR, RETENTION, renewal
from backend.core.exceptions import ValidationError
from backend.evaluate_retention import inputs
from backend.schemas.models import Direction as D
from backend.services.simulation_service import SimulationService
from backend.sumo.decision_trace import DecisionTrace
from backend.sumo.runner import RunCancelled, run_simulation
from tests.test_sumo import assert_trajectory_safety, make_request


def test_renewal_boundaries_and_competition():
    queues = dict.fromkeys(D, 0)
    def decide(now, inbound):
        return renewal(now, 10.1, D.NORTH, queues, inbound)
    assert decide(22.1, []) == (0, "current_queue_empty")
    queues[D.NORTH] = 1
    assert decide(30.1, [D.NORTH]) == (2, "eligible")
    assert decide(32.1, [D.NORTH, D.WEST]) == (0, "competing_inbound")
    queues[D.WEST] = 1
    assert decide(32.1, [D.NORTH, D.WEST]) == (0, "competing_queue")
    queues[D.WEST] = 0
    assert decide(32.1, [D.NORTH]) == (2, "eligible")
    assert decide(34.0, [D.NORTH]) == (0.1, "eligible")
    assert decide(34.1, [D.NORTH]) == (0, "budget_exhausted")


def test_unknown_policy():
    request = make_request(adaptive=True)
    request.controller.rule_set_id = "unknown"
    with pytest.raises(ValidationError, match="Unknown rule_set_id"):
        SimulationService().submit(request)


@pytest.mark.parametrize("rates", [(0,0,0,0), (1500,0,0,0), (0,1500,0,0), (0,0,1500,0),
                                  (0,0,0,1500), (300,)*4, (600,540,180,180), (180,180,540,600),
                                  (1800,)*4])
def test_real_retention(rates):
    request = make_request(rates, adaptive=True, duration=120, seed=7)
    request.controller.rule_set_id = RETENTION
    _, schedule = inputs("", rates, 7, 120)
    trace = DecisionTrace()
    result = run_simulation(request, schedule, Event(), trace=trace)
    assert result == run_simulation(request, schedule, Event())
    assert_trajectory_safety(result)
    grants = [e for e in trace.events if e["kind"] == "retention_granted"]
    if sum(r > 0 for r in rates) == 1:
        assert grants
    if not any(rates):
        assert not grants
    for e in grants:
        assert e["queues"][e["current"]] > 0
        assert e["inbound"] == [e["current"]]
        assert e["time_s"] + e["renewal_s"] <= e["green_start_s"] + 24 + 1e-9
    deferred = {e["time_s"] for e in trace.events if e["kind"] == "expiry_deferred"}
    assert deferred.isdisjoint(e["time_s"] for e in trace.events if e["kind"].startswith("retention_"))


@pytest.mark.parametrize("adaptive", [False, True])
def test_archived_outcomes(adaptive):
    trials = json.loads((Path(__file__).parents[1] / "docs/evaluation/evaluation.json").read_text())["trials"]
    for name, seed, duration in [("Balanced",31,120), ("NS-heavy",101,300)]:
        row = next(r for r in trials if (r["scenario"],r["seed"],r["duration_s"]) == (name,seed,duration))
        rates = tuple(row["demand_vph"][d] for d in D)
        request = make_request(rates, adaptive=adaptive, duration=duration, seed=seed)
        _, schedule = inputs(name, rates, seed, duration)
        run = run_simulation(request, schedule, Event(), capture_replay=False)
        expected = row["mamdani" if adaptive else "fixed"]
        assert run.stopped_vehicle_seconds == expected["stopped_vehicle_seconds"]
        assert run.inserted_vehicles == expected["inserted_vehicles"]
        assert run.metrics.exited_vehicles == expected["completed_trips"]


@pytest.mark.parametrize("policy", [RETENTION, FAIR])
def test_cancel_retention_run(policy):
    request = make_request(adaptive=True)
    request.controller.rule_set_id = policy
    cancel = Event()
    with pytest.raises(RunCancelled):
        run_simulation(request, [], cancel, progress=lambda _: cancel.set())

@pytest.mark.parametrize("policy", [RETENTION, FAIR])
def test_arrival_during_renewal(policy):
    request = make_request((1500,0,0,0), adaptive=True, seed=7)
    request.controller.rule_set_id = policy
    _, schedule = inputs("Late competitor", (1500,0,0,0), 7, 120)
    trace = DecisionTrace()
    result = run_simulation(request, schedule, Event(), trace=trace)
    assert_trajectory_safety(result)
    grant = next(e for e in trace.events if e["kind"] == "retention_granted")
    arrival = next(i["start"] for i in trace.intervals if D.EAST in i["state"]["inbound"])
    assert grant["time_s"] < arrival < grant["time_s"] + grant["renewal_s"]
    decision = next(e for e in trace.events if e["time_s"] > grant["time_s"]
                    and e["kind"].startswith("retention_"))
    assert decision["kind"] == "retention_denied"
    assert D.EAST in decision["inbound"]
    assert any(e["kind"] == "request" and e["time_s"] == decision["time_s"] for e in trace.events)


@pytest.mark.parametrize("policy", [RETENTION, FAIR])
def test_protected_upstream_vehicle_defers_expiry(monkeypatch, policy):
    from traci._vehicle import VehicleDomain
    resume = VehicleDomain.resume

    def stall_after_release(domain, vehicle):
        resume(domain, vehicle)
        domain.setSpeed(vehicle, 0)

    monkeypatch.setattr(VehicleDomain, "resume", stall_after_release)
    request = make_request((1500,0,0,0), adaptive=True, seed=7)
    request.controller.rule_set_id = policy
    _, schedule = inputs("", (1500,0,0,0), 7, 120)
    trace = DecisionTrace()
    result = run_simulation(request, schedule, Event(), trace=trace)
    assert_trajectory_safety(result)
    deferred = [e for e in trace.events if e["kind"] == "expiry_deferred"]
    assert deferred and all(e["reservation"] for e in deferred)
    blocked = {e["time_s"] for e in deferred}
    assert all(e["time_s"] not in blocked for e in trace.events
               if e["kind"].startswith("retention_") or e["kind"] == "request")
