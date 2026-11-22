"""Reproduce matched SUMO trials without retaining replay frames."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev
from threading import Event

from backend.schemas.models import Direction, SimulationRequest
from backend.sumo.runner import SafetyViolation, run_simulation
from backend.traffic.generator import TrafficDemandGenerator

SCENARIOS = {
    "Balanced": (300, 300, 300, 300),
    "NS-heavy": (600, 540, 180, 180),
    "EW-heavy": (180, 180, 540, 600),
    "North dominant": (900, 60, 180, 120),
    "Zero": (0, 0, 0, 0),
}
SEEDS = (7, 19, 31, 47, 73, 101, 127, 173, 211, 277)
METRICS = ("stopped_s_per_arrival", "mean_queue", "completed_trips", "throughput_vph")


def percent(change, baseline):
    return None if change is None or not baseline else 100 * change / baseline


def trial(task):
    scenario, rates, seed, duration = task
    common = dict(network_id="junction-v1", demand=dict(zip(Direction, rates)),
                  seed=seed, duration_s=duration, analysis_job_id=None)
    configs = {"fixed": {"kind": "fixed_time", "plan_id": "plan-v1"},
               "mamdani": {"kind": "mamdani", "rule_set_id": "ruleset-v1"}}
    fixed = SimulationRequest(**common, controller=configs["fixed"])
    schedule = TrafficDemandGenerator(fixed.demand, seed, duration).generate_schedule()
    arrivals = len(schedule)
    fingerprint = hashlib.sha256(json.dumps([asdict(car) for car in schedule]).encode()).hexdigest()
    row = dict(scenario=scenario, seed=seed, duration_s=duration,
               demand_vph=fixed.demand.model_dump(), scheduled_arrivals=arrivals,
               schedule_sha256=fingerprint)
    signature = None
    for name, config in configs.items():
        try:
            run = run_simulation(SimulationRequest(**common, controller=config), schedule, Event(),
                                 capture_replay=False)
        except SafetyViolation as exc:
            row[name] = dict(safety_violations=1, error=str(exc))
            continue
        current = (run.network_hash, run.sumo_version, run.schedule)
        if signature is not None and signature != current:
            raise RuntimeError("Unmatched evaluation pair")
        signature = current
        row.update(network_sha256=run.network_hash, sumo_version=run.sumo_version)
        complete = run.metrics.exited_vehicles
        assert 0 <= complete <= run.inserted_vehicles <= arrivals
        row[name] = dict(
            completed_trips=complete, inserted_vehicles=run.inserted_vehicles,
            in_network_at_end=run.inserted_vehicles - complete,
            not_inserted=arrivals - run.inserted_vehicles, incomplete_trips=arrivals - complete,
            stopped_vehicle_seconds=run.stopped_vehicle_seconds,
            stopped_s_per_arrival=run.stopped_vehicle_seconds / arrivals if arrivals else None,
            mean_queue=run.stopped_vehicle_seconds / duration, throughput_vph=complete * 3600 / duration,
            safety_violations=0, occupied_steps=run.occupied_steps, peak_occupancy=run.peak_occupancy,
        )
    if all(not row[name]["safety_violations"] for name in configs):
        row["paired"] = {}
        for metric in METRICS:
            fixed_value, adaptive_value = (row[name][metric] for name in configs)
            difference = adaptive_value - fixed_value if fixed_value is not None else None
            row["paired"][metric] = dict(difference=difference, percent=percent(difference, fixed_value))
    return row


def describe(values):
    observed = [value for value in values if value is not None]
    return dict(n=len(observed), mean=mean(observed) if observed else None,
                sample_sd=stdev(observed) if len(observed) > 1 else None)


def summarize(rows):
    valid = [row for row in rows if "paired" in row]
    groups = []
    for scenario in SCENARIOS:
        for duration in sorted({row["duration_s"] for row in rows if row["scenario"] == scenario}):
            subset = [row for row in valid if row["scenario"] == scenario and row["duration_s"] == duration]
            groups.append(dict(scenario=scenario, duration_s=duration, pairs=len(subset), metrics={
                metric: {**{ctrl: describe([r[ctrl][metric] for r in subset]) for ctrl in ("fixed", "mamdani")},
                         "paired_difference": describe([r["paired"][metric]["difference"] for r in subset]),
                         "paired_percent": describe([r["paired"][metric]["percent"] for r in subset])}
                for metric in METRICS
            }))
    exposure = [row for row in valid if any(row["demand_vph"].values())]
    seconds = sum(row["duration_s"] for row in exposure)
    arrivals = sum(row["scheduled_arrivals"] for row in exposure)
    overall = dict(pairs=len(exposure), exposure_s=seconds, scheduled_arrivals=arrivals)
    for ctrl in ("fixed", "mamdani"):
        stopped = sum(row[ctrl]["stopped_vehicle_seconds"] for row in exposure)
        exits = sum(row[ctrl]["completed_trips"] for row in exposure)
        overall[ctrl] = dict(stopped_s_per_arrival=stopped / arrivals if arrivals else None,
                             mean_queue=stopped / seconds if seconds else None,
                             throughput_vph=exits * 3600 / seconds if seconds else None, completed_trips=exits,
                             incomplete_trips=arrivals - exits)
    overall["change_pct"] = {
        metric: percent(overall["mamdani"][metric] - overall["fixed"][metric], overall["fixed"][metric])
        if overall["fixed"][metric] is not None else None
        for metric in METRICS
    }
    overall["mamdani_regressions"] = {
        metric: sum(row["paired"][metric]["difference"] is not None and
                    (row["paired"][metric]["difference"] > 0 if metric in METRICS[:2]
                     else row["paired"][metric]["difference"] < 0) for row in exposure)
        for metric in METRICS
    }
    return dict(groups=groups, overall_nonzero=overall, safety_violations=sum(
        row[ctrl]["safety_violations"] for row in rows for ctrl in ("fixed", "mamdani")
    ))


def report(data):
    overall = data["summary"]["overall_nonzero"]
    rows = data["trials"]
    lines = [
        "# Matched SUMO controller evaluation", "",
        f"{len(rows)} scheduled pairs on {next((r['sumo_version'] for r in rows if 'sumo_version' in r), 'unknown SUMO')}. "
        f"Seeds {', '.join(map(str, SEEDS))} for each nonzero pattern and seed {SEEDS[0]} for zero demand. "
        "Each pair shares its arrival and turn schedule. The controller rules were held fixed.",
        "", "Means ± sample SD across seeds. Each cell lists Fixed-Time / Mamdani. A dash denotes an undefined statistic.",
        "", "| Scenario | Duration (s) | Pairs | Stopped s/arrival | Mean queue (veh) | Throughput (veh/h) |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def stat(item):
        if item["mean"] is None:
            return "—"
        sd = f'{item["sample_sd"]:.2f}' if item["sample_sd"] is not None else "—"
        return f'{item["mean"]:.2f} ± {sd}'

    def change(metric):
        value = overall["change_pct"][metric]
        return f"{value:+.2f}%" if value is not None else "undefined"

    for group in data["summary"]["groups"]:
        values = [f'{stat(group["metrics"][key]["fixed"])} / {stat(group["metrics"][key]["mamdani"])}'
                  for key in ("stopped_s_per_arrival", "mean_queue", "throughput_vph")]
        lines.append(f'| {group["scenario"]} | {group["duration_s"]} | {group["pairs"]} | '
                     + " | ".join(values) + " |")
    lines += [
        "", f'The pooled nonzero trials cover {overall["scheduled_arrivals"]} scheduled arrivals per controller and '
        f'{overall["exposure_s"]} seconds per controller. Fixed-Time completed '
        f'{overall["fixed"]["completed_trips"]} trips and Mamdani completed {overall["mamdani"]["completed_trips"]}. '
        f'Pooled Mamdani changes were {change("stopped_s_per_arrival")} for stopped time per arrival '
        f'and {change("throughput_vph")} for throughput.',
        "", f'Mamdani had higher stopped time in {overall["mamdani_regressions"]["stopped_s_per_arrival"]} '
        f'of {overall["pairs"]} accepted nonzero pairs and fewer completed trips in '
        f'{overall["mamdani_regressions"]["completed_trips"]} pairs.',
        "", "Pooling divides total stopped vehicle-seconds by scheduled arrivals for stopped time and by total observation "
        "seconds for queue. Throughput is completed trips per observation hour. Zero demand is excluded from pooling. "
        "The stopped-time numerator includes only vehicles observed on inbound lanes at up to 0.1 m/s. Uninserted "
        "arrivals stay in the denominator, and every trip with no SUMO arrival event by the horizon remains incomplete.",
        "", f'The runner detected {data["summary"]["safety_violations"]} safety violations. '
        "Any such violation stops the trial and excludes its pair from performance aggregation. Covariates are fixed "
        "demand rates, tested at 120 and 300 seconds, for a single junction. Results are descriptive. Burst arrivals, "
        "600-second experiments and statistical inference were outside this matrix.",
        "", "See [evaluation.json](evaluation.json) for per-seed differences (Mamdani minus Fixed-Time), percentages, "
        "schedule hashes, incomplete trips and per-scenario statistics. Percentage change is undefined for a zero "
        "baseline or missing metric.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("docs/evaluation"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    tasks = [(scenario, rates, seed, duration) for scenario, rates in SCENARIOS.items()
             for duration in (120, 300) for seed in (SEEDS if any(rates) else SEEDS[:1])]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(trial, tasks):
            rows.append(row)
            print(f'{len(rows)}/{len(tasks)} {row["scenario"]} {row["duration_s"]}s seed {row["seed"]}', flush=True)
    data = dict(trials=rows, summary=summarize(rows))
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "evaluation.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (args.output / "EVALUATION.md").write_text(report(data), encoding="utf-8")


if __name__ == "__main__":
    main()
