"""Export a matched diagnostic pair to a new directory."""
import argparse
from dataclasses import asdict
import hashlib
import json
import sys
from pathlib import Path
from threading import Event

from backend.controllers.retention import BASELINE, RULE_SETS
from backend.evaluate import SCENARIOS
from backend.schemas.models import Direction, SimulationRequest, TrafficDemand
from backend.sumo.decision_trace import DecisionTrace
from backend.sumo.runner import run_simulation
from backend.traffic.generator import TrafficDemandGenerator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scenario", choices=SCENARIOS, default="Balanced")
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--duration", type=int, default=120)
    parser.add_argument("--rule-set", choices=RULE_SETS, default=BASELINE)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    demand = dict(zip(Direction, SCENARIOS[args.scenario]))
    schedule = TrafficDemandGenerator(TrafficDemand.model_validate(demand), args.seed, args.duration).generate_schedule()
    digest = hashlib.sha256(json.dumps([asdict(v) for v in schedule]).encode()).hexdigest()
    for config in (dict(kind="fixed_time", plan_id="plan-v1"), dict(kind="mamdani", rule_set_id=args.rule_set)):
        request = SimulationRequest(network_id="junction-v1", controller=config, seed=args.seed,
                                    demand=demand, duration_s=args.duration, analysis_job_id=None)
        trace = DecisionTrace()
        data = dict(schema_version=1, scenario=args.scenario, request=request.model_dump(),
                    schedule_sha256=digest, configuration=trace.metadata, events=trace.events,
                    intervals=trace.intervals)
        try:
            run = run_simulation(request, schedule, Event(), capture_replay=False, trace=trace)
            data.update(status="succeeded", metrics=run.metrics.model_dump(),
                        incomplete=len(schedule) - run.metrics.exited_vehicles)
        except BaseException as exc:
            data.update(status="failed", error_type=type(exc).__name__, error=str(exc))
            raise
        finally:
            try:
                data["summary"] = trace.summary()
                (args.output / (config["kind"] + ".json")).write_text(json.dumps(data), encoding="utf8")
            except Exception as export_error:
                if data.get("status") != "failed":
                    raise
                print(f"Partial trace export failed: {export_error}", file=sys.stderr)
        summary = data["summary"]
        print(config["kind"], data["metrics"], "incomplete", data["incomplete"], "green", summary["green_s"],
              "clearance", summary["clearance_s"], "transitions", summary["transitions"],
              "empty intervals", len(summary["empty_green"]), "extended waits", len(summary["queued_without_green_30s"]),
              "queued to zero queue", summary["queued_to_zero_queue"])


if __name__ == "__main__":
    main()

