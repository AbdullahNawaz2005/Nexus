"""Print matched retention diagnostics as JSON; redirect to a new research artifact."""
from dataclasses import asdict
import hashlib
import json
from threading import Event

from backend.controllers.retention import BASELINE, RETENTION
from backend.evaluate import SCENARIOS
from backend.schemas.models import Direction, SimulationRequest, TrafficDemand, TurnType
from backend.sumo.decision_trace import DecisionTrace
from backend.sumo.runner import run_simulation
from backend.traffic.generator import TrafficDemandGenerator, VehicleSpawn

CASES = [
    ("Balanced", SCENARIOS["Balanced"], 31, 120),
    ("NS-heavy", SCENARIOS["NS-heavy"], 101, 300),
    ("EW-heavy", SCENARIOS["EW-heavy"], 277, 300),
    ("North-only", (1500, 0, 0, 0), 7, 120),
    ("Late competitor", (1500, 0, 0, 0), 7, 120),
]


def inputs(name, rates, seed, duration):
    demand = TrafficDemand.model_validate(dict(zip(Direction, rates)))
    schedule = TrafficDemandGenerator(demand, seed, duration).generate_schedule()
    if name == "Late competitor":
        schedule.append(VehicleSpawn("late-east", Direction.EAST, TurnType.STRAIGHT, 52.0))
        schedule.sort(key=lambda car: car.spawn_time_s)
    return demand, schedule


def measure(run, trace):
    summary = trace.summary()
    grants = [e for e in trace.events if e["kind"] == "retention_granted"]
    longest = {}
    admissions = {}
    for d in Direction:
        spans = trace.spans(lambda s: d if d in s["queued"] and
                            (s["phase"] != "green" or s["current"] != d) else None)
        longest[d] = max((r["seconds"] for r in spans), default=0)
        admissions[d] = sum(e["kind"] == "admission" and e["current"] == d for e in trace.events)
    return dict(**run.metrics.model_dump(), incomplete=len(run.schedule)-run.metrics.exited_vehicles,
                inserted=run.inserted_vehicles, scheduled=len(run.schedule), green=summary["green_s"],
                clearance=summary["clearance_s"], transitions=summary["transitions"], grants=len(grants),
                granted_s=sum(e["renewal_s"] for e in grants), empty_targets=sum(
                    e["kind"] == "request" and e["target"] not in e["inbound"] for e in trace.events),
                longest_queued_without_green=longest, admissions=admissions,
                renewal_times=[e["time_s"] for e in grants])


def main():
    rows = []
    for name, rates, seed, duration in CASES:
        demand, schedule = inputs(name, rates, seed, duration)
        signature = None
        for policy in ("plan-v1", BASELINE, RETENTION):
            config = (dict(kind="fixed_time", plan_id=policy) if policy == "plan-v1"
                      else dict(kind="mamdani", rule_set_id=policy))
            req = SimulationRequest(network_id="junction-v1", controller=config, demand=demand,
                                    seed=seed, duration_s=duration, analysis_job_id=None)
            trace = DecisionTrace()
            run = run_simulation(req, schedule, Event(), capture_replay=False, trace=trace)
            observed = (run.network_hash, run.sumo_version, trace.metadata["step_s"], run.schedule)
            if signature is not None and signature != observed:
                raise RuntimeError(f"Unmatched policy runs for {name}")
            signature = observed
            rows.append(dict(case=name, policy=policy, seed=seed, duration=duration,
                             schedule_sha256=hashlib.sha256(json.dumps([asdict(s) for s in schedule]).encode()).hexdigest(),
                             demand_vph=rates, **trace.metadata, **measure(run, trace)))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
