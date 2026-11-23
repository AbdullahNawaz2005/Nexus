"""Four-policy matched experiment. Writes only to a newly created directory."""

import argparse
from collections import defaultdict
import csv
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import gzip
import hashlib
from itertools import combinations
import json
from pathlib import Path
from statistics import mean, median
from threading import Event

import numpy as np

from backend.controllers.fair_selection import FairSelection
from backend.controllers.retention import BASELINE, FAIR, RETENTION
from backend.evaluate_retention import CASES, inputs, measure
from backend.schemas.models import Direction, SimulationRequest, TurnType
from backend.sumo.decision_trace import DecisionTrace
from backend.sumo.runner import run_simulation
from backend.traffic.generator import VehicleSpawn

POLICIES = ("plan-v1", BASELINE, RETENTION, FAIR)
PATTERNS = {
    "Saturated": (1800,) * 4,
    "Asymmetric": (1500, 90, 300, 90),
    "Balanced held-out": (300,) * 4,
}
MATRIX = (
    CASES
    + [
        ("Staggered saturation", (0,) * 4, 1, 240),
        ("Returning east", (0,) * 4, 1, 180),
        ("Waves", (0,) * 4, 1, 480),
    ]
    + [
        (name, rates, seed, 120)
        for name, rates in PATTERNS.items()
        for seed in range(501, 511)
    ]
)


def schedule_for(name, rates, seed, duration):
    demand, cars = inputs(name, rates, seed, duration)
    if name == "Staggered saturation":
        cars = [
            VehicleSpawn(
                f"{d.value}-{i}",
                d,
                TurnType.STRAIGHT,
                float(i + (0 if d == Direction.WEST else 4)),
            )
            for i in range(duration - 4)
            for d in Direction
        ]
        cars.sort(key=lambda car: car.spawn_time_s)
    if name == "Waves":
        cars = [
            VehicleSpawn(f"wave-{t}-{d.value}", d, TurnType.STRAIGHT, t + offset)
            for t in range(0, 480, 80)
            for d, offset in (
                (Direction.WEST, 0.0),
                (Direction.EAST, 2.0),
                (Direction.SOUTH, 4.0),
            )
        ]
    if name == "Returning east":
        cars = [
            VehicleSpawn(f"north-{i}", Direction.NORTH, TurnType.STRAIGHT, float(i))
            for i in range(0, duration, 3)
        ]
        cars.extend(
            VehicleSpawn(f"east-{i}", Direction.EAST, TurnType.STRAIGHT, float(i))
            for i in (2, 105)
        )
        cars.sort(key=lambda car: car.spawn_time_s)
    return demand, cars


def age_metrics(trace):
    # Reconstruct pre-admission ages from right-end samples for every policy.
    admissions = defaultdict(list)
    for event in trace.events:
        if event["kind"] == "admission":
            admissions[event["time_s"]].append(event["current"])
    tracker = FairSelection(None)
    peak = dict.fromkeys(Direction, 0.0)
    presence = dict.fromkeys(Direction, 0)
    step = trace.metadata["step_s"]
    for row in trace.intervals:
        for tick in range(round(row["start"] / step) + 1, round(row["end"] / step) + 1):
            now = round(tick * step, 9)
            tracker.observe(now, row["state"]["inbound"])
            for d in row["state"]["inbound"]:
                peak[d] = max(peak[d], tracker.episodes[d].ages(now)[0])
                presence[d] += 1
            for direction in admissions.get(now, ()):
                tracker.admitted(now, direction)
    return peak, {d: round(n * step, 9) for d, n in presence.items()}


def trial(case):
    name, rates, seed, duration = case
    demand, cars = schedule_for(*case)
    signature = None
    rows = []
    for policy in POLICIES:
        config = (
            dict(kind="fixed_time", plan_id=policy)
            if policy == "plan-v1"
            else dict(kind="mamdani", rule_set_id=policy)
        )
        req = SimulationRequest(
            network_id="junction-v1",
            demand=demand,
            seed=seed,
            duration_s=duration,
            controller=config,
            analysis_job_id=None,
        )
        trace = DecisionTrace()
        run = run_simulation(req, cars, Event(), capture_replay=False, trace=trace)
        observed = (
            run.network_hash,
            run.sumo_version,
            trace.metadata["step_s"],
            run.schedule,
        )
        if signature and observed != signature:
            raise RuntimeError("Unmatched experiment")
        signature = observed
        row = measure(run, trace)
        ages, present = age_metrics(trace)
        requests = [e for e in trace.events if e["kind"] == "request"]
        row.update(trace.metadata)
        row.update(
            case=name,
            seed=seed,
            duration=duration,
            policy=policy,
            demand_vph=rates,
            schedule_sha256=hashlib.sha256(
                json.dumps([asdict(c) for c in cars]).encode()
            ).hexdigest(),
            max_service_age=ages,
            worst_service_age=max(ages.values()),
            inbound_s=present,
            admission_share={
                d: n / sum(row["admissions"].values())
                if sum(row["admissions"].values())
                else None
                for d, n in row["admissions"].items()
            },
            admissions_per_present_min={
                d: 60 * row["admissions"][d] / v if v else None
                for d, v in present.items()
            },
            overrides=sum(e.get("guard_changed_winner", False) for e in requests),
            ties=sum(
                len(e.get("fuzzy_ties", e.get("tied_in_priority_order", []))) > 1
                for e in requests
            ),
            multiple_overdue=sum(len(e.get("overdue", [])) > 1 for e in requests),
        )
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if FairSelection.configured().threshold != 45:
        parser.error("Frozen experiment requires TRAFFIC_FAIR_WAIT_S=45")
    args.output.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [r for group in pool.map(trial, MATRIX) for r in group]
    (args.output / "runs.json.gz").write_bytes(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
    )
    stats = []
    for name in dict.fromkeys(case[0] for case in MATRIX):
        for a, b in combinations(POLICIES, 2):
            by_seed = {(r["seed"], r["policy"]): r for r in rows if r["case"] == name}
            for metric in (
                "mean_stopped_s",
                "mean_queue_vehicles",
                "exited_vehicles",
                "worst_service_age",
            ):
                seeds = sorted(seed for seed, policy in by_seed if policy == a)
                delta = np.array(
                    [by_seed[s, b][metric] - by_seed[s, a][metric] for s in seeds],
                    dtype=float,
                )
                cost = -delta if metric == "exited_vehicles" else delta
                ci = ["", ""]
                if len(seeds) >= 10:
                    rng = np.random.default_rng(12345)
                    ci = np.quantile(
                        rng.choice(delta, (10000, len(delta))).mean(axis=1),
                        [0.025, 0.975],
                    )
                stats.append(
                    dict(
                        case=name,
                        baseline=a,
                        candidate=b,
                        metric=metric,
                        seeds=seeds,
                        differences=delta.tolist(),
                        mean=mean(delta),
                        median=median(delta),
                        improved=int(sum(cost < 0)),
                        regressed=int(sum(cost > 0)),
                        worst_adverse_magnitude=max(0, max(cost)),
                        low=ci[0],
                        high=ci[1],
                    )
                )
    with (args.output / "paired.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=stats[0])
        writer.writeheader()
        writer.writerows(stats)


if __name__ == "__main__":
    main()
