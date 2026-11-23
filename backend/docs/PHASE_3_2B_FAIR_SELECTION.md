# Phase 3.2B: starvation-resistant Mamdani selection

## Policy

The merged baseline scores three non-current approaches with nine Mamdani priority rules. Queue and wait memberships saturate. Equal centroids resolve in north, south, east, west order. The controller's longest consecutive stop resets on movement and can belong to a different vehicle on the next tick.

Explicitly request controller {"kind":"mamdani","rule_set_id":"ruleset-v3-fair-selection"}. V3 composes the existing v2 renewal with a new selection policy. At safe expiry a successful renewal ends the decision. Otherwise the new selector chooses the supervisor's requested target. Fixed-time, v1 and v2 keep their own selection paths. The frontend still requests v1.

## Observations and service

Each 0.1-second sample starts or continues an episode when any inbound vehicle is observed on an approach. The first empty sample clears the episode. Leader identity, queue length, movement and signal color cannot reset the clock. At successful TraCI resume after supervisor admission, record simulation time and increment the episode's admission count. Green alone earns no service credit. One admission restarts the service clock for the approach while preserving the age and admission count of a continuing episode. This models time between opportunities actually used. It cannot recover how long an individual tail vehicle has waited. Before the first admission the service clock runs from episode start and last_service is null.

## Decision order

1. Exclude the current approach. Compute the three original fuzzy centroids from queue and consecutive-stop inputs. Use exact floating-point score equality (zero tolerance).
2. Among tied maxima prefer observed demand, then the longest service age, then the oldest episode. If still equal scan cyclically after the current direction in N/S/E/W order. If every tied candidate is empty, use the legacy first maximum. This also preserves v2 behavior when retention is exhausted and all alternatives are empty.
3. If any non-current occupied approach has service age **at least** the guard threshold, apply the same age and rotation ordering to the overdue set. The most overdue can defeat a strictly higher fuzzy score. The campaign fixes the experimental threshold at 45 seconds. Set TRAFFIC_FAIR_WAIT_S to a positive finite number for another experiment, or off for tie resolution alone. The runner reads it at v3 run start. Use the same environment for reproduction.
4. Selection only requests a transition. The 3-second yellow, minimum 2-second all-red, upstream reservation guard, conflict-zone checks, one-vehicle admission, one-second admission cutoff and cumulative 24-second retention policy remain in the shared loop. Threshold crossing never interrupts green. A stalled reservation can defer selection indefinitely. Selection itself cannot guarantee admission or a finite service bound.

## Trace

The optional version-1 envelope retains the existing event kinds. V3 includes policy and threshold in configuration. Its request includes scores and candidate order, fuzzy_ties, ordinary_winner, ordinary_resolution, overdue, guard_resolution, guard_changed_winner, reason and target. Each history entry gives episode start, last admission, both ages and the count of admissions. Current green direction, phase, all queues, consecutive waits, inbound presence and reservation come from the shared event snapshot. expiry_deferred is a protected upstream reservation; it does not run the selector. Histories are sampled before any new admission at that tick.

At 11.0 seconds in the staggered saturation case, v1's tied maximum selected south. V3 chose west by fairness_tie. At 27.0 seconds v3 chose north by rotating_tie. In the late-arrival case the original v2 retention guard still controls renewal. Replay remains independent of diagnostics.

## Reproduce

From backend with Python backend dependencies, frontend dependencies for contract tests, and SUMO/netconvert 1.28.0 installed:

    python -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP/traffic-tests-$([guid]::NewGuid())" tests
    python -m backend.evaluate_fair ./new-fair-results --workers 6
    python -m backend.trace_pair ./new-fair-trace --scenario NS-heavy --seed 101 --duration 300 --rule-set ruleset-v3-fair-selection

The first command uses PowerShell for a unique temporary directory. The evaluator requires a new output directory and rejects nonstandard guard thresholds. Compare the decompressed JSON content across environments.

## Experiment design and measures

Each case reuses an identical schedule across four policies. Each run starts north-green on junction-v1. Network hash, schedule, step size and SUMO version are checked within each quartet. The archived balanced, NS-heavy, EW-heavy, north-only and late-competitor cases come from Phase 3.2A. Additional diagnostic schedules deliberately exercise distinct mechanisms:

- Staggered saturation schedules one straight vehicle per direction per second, west first and other approaches four seconds later. This separates episode starts while retaining early exact-score ties.
- Returning east schedules north every three seconds and two east arrivals at seconds 2 and 105. A newly occupied east lane starts a fresh episode.
- Waves schedules west, east, south at offsets 0, 2 and 4 seconds in each 80-second period for 480 seconds. NS-heavy seed 101 exercises simultaneous overdue demand. Diagnostic schedules were chosen to exercise decisions.
- Three held-out patterns use seeds 501 through 510 and 120-second windows: balanced (300/300/300/300), saturated (1800 each) and asymmetric (1500/90/300/90 vehicles/h). The algorithm and threshold were held fixed. No improvement criterion was used to include or exclude seeds.

[Per-run evidence](fair_evaluation/runs.json.gz) contains stopped seconds per scheduled arrival, mean stopped queue, scheduled and inserted arrivals, completed and incomplete trips, green seconds by direction, clearance, transitions, retention grants and seconds, empty-target requests, tie and override counts, admissions, their distribution and exposure-normalized rates. A tie count denotes a request with multiple top fuzzy scores, including when an overdue guard also applies. An override counts only a guard choice differing from the ordinary v3 winner.

Service age is reconstructed for all four policies from the same right-edge inbound samples and admission events, before each admission resets the clock. The largest observed age by approach and longest continuously queued interval without green are distinct measures. Admissions per minute of observed inbound presence contextualize unequal demand; absent exposure yields null. A scheduled vehicle blocked from inserting has no observed episode. Ongoing waits and trips are censored at the horizon. Stopped seconds per scheduled arrival excludes moving time and includes unfinished and uninserted trips in its denominator.

[Paired comparisons](fair_evaluation/paired.csv) give each seed's candidate-minus-baseline differences for every pair of policies, per-scenario mean, median, improvement/regression counts and worst adverse magnitude. For ten-seed strata the interval is a descriptive 95% percentile bootstrap of the paired mean (10,000 resamples, seed 12345). The four endpoints are stopped time, mean queue, completions and worst service age across approaches. Intervals are unadjusted for multiple comparisons. The singleton diagnostic cases have no uncertainty interval.

## Limitations and next experiments

A larger episode age may reflect moving traffic. Admission can restart the approach service clock even while a different vehicle remains in the queue. Timed exposure and admission shares also depend on policy-induced insertion and discharge. These indicators reveal service gaps without establishing individual fairness. Evidence covers one simulated junction, short horizons and ideal lane observations. A future guard-only versus tie-only ablation, longer horizons with drain-down, and per-vehicle observation would distinguish mechanisms and censoring before considering a default change.

## Measured outcomes

All 38 matched quartets completed on SUMO 1.28.0. Each diagnostic cell lists stopped seconds per scheduled arrival / completed trips / maximum observed service age across approaches (s).

| Diagnostic | Fixed-time | v1 | v2 | v3 |
|---|---:|---:|---:|---:|
| Balanced | 19.3500 / 11 / 60.1 | 19.7412 / 13 / 54.3 | 19.7412 / 13 / 54.3 | 13.7265 / 14 / 41.2 |
| NS-heavy | 38.2348 / 50 / 60.7 | 40.9452 / 52 / 75.4 | 40.9452 / 52 / 75.4 | 41.1652 / 52 / 71.5 |
| EW-heavy | 46.2273 / 48 / 62.9 | 46.6811 / 50 / 94.4 | 46.6811 / 50 / 94.4 | 46.6311 / 49 / 62.0 |
| North-only | 18.9365 / 3 / 64.9 | 8.5077 / 11 / 28.9 | 7.8115 / 12 / 28.9 | 7.8115 / 12 / 28.9 |
| Late competitor | 19.3491 / 4 / 64.9 | 9.0038 / 12 / 45.2 | 9.1925 / 12 / 47.1 | 7.6660 / 13 / 28.9 |
| Staggered saturation | 9.2093 / 38 / 63.9 | 8.9726 / 41 / 63.5 | 8.9726 / 41 / 63.5 | 8.8976 / 41 / 62.1 |
| Returning east | 26.0355 / 8 / 64.9 | 11.9952 / 22 / 49.9 | 11.0919 / 23 / 49.9 | 10.2048 / 23 / 36.8 |
| Waves | 23.5167 / 18 / 63.9 | 24.1944 / 18 / 54.2 | 24.1944 / 18 / 54.2 | 18.3278 / 18 / 43.0 |

Held-out differences below compare v3 with v2. Worst loss is a magnitude in the endpoint units. Equal observations are omitted from the better/worse counts.

| Pattern | Endpoint | Mean difference [95% interval] | Median | Better / worse | Worst loss |
|---|---|---:|---:|---:|---:|
| Saturated | mean_stopped_s | -0.087 [-0.180, +0.004] | -0.109 | 8 / 2 | 0.193 |
| Saturated | mean_queue_vehicles | -0.168 [-0.341, +0.000] | -0.208 | 8 / 2 | 0.343 |
| Saturated | exited_vehicles | +0.200 [-0.300, +0.700] | +0.000 | 4 / 2 | 1.000 |
| Saturated | worst_service_age | +0.990 [-1.570, +3.490] | +0.950 | 5 / 5 | 6.300 |
| Asymmetric | mean_stopped_s | -1.143 [-1.660, -0.606] | -1.361 | 8 / 1 | 0.137 |
| Asymmetric | mean_queue_vehicles | -0.615 [-0.877, -0.333] | -0.822 | 8 / 1 | 0.082 |
| Asymmetric | exited_vehicles | +1.000 [+0.300, +1.700] | +1.000 | 6 / 1 | 1.000 |
| Asymmetric | worst_service_age | -7.490 [-10.130, -4.520] | -8.300 | 8 / 1 | 1.300 |
| Balanced held-out | mean_stopped_s | -2.324 [-3.754, -0.628] | -2.833 | 8 / 2 | 3.081 |
| Balanced held-out | mean_queue_vehicles | -0.698 [-1.111, -0.175] | -0.969 | 8 / 2 | 1.104 |
| Balanced held-out | exited_vehicles | +0.800 [+0.000, +1.500] | +1.000 | 6 / 1 | 2.000 |
| Balanced held-out | worst_service_age | -3.520 [-7.910, -0.260] | -2.750 | 7 / 3 | 2.800 |

**Regressions.** Saturated worst service age increased on five of ten seeds, with a mean increase of 0.99 s. The worst balanced held-out stopped-time regression was 3.081 s per scheduled arrival. In the archived NS-heavy run v3 increased stopped time by 0.2200 s per scheduled arrival despite reducing maximum service age by 3.9 s. In the archived EW-heavy run v3 completed one fewer trip while reducing maximum service age by 32.4 s. Inspect the paired file for every observed adverse and favorable difference across all six policy pairs.

All 15 archived Phase 3.2A baseline rows matched every previously recorded field. For north-only seed 7 the complete result, replay, trace events and intervals of each legacy policy independently matched its hash on merged commit d7c77c6.

### Fixture development

An exploratory 240-second fixture scheduled equal four-way arrivals simultaneously from second zero. It produced one top-score tie per Mamdani policy, zero v3 overrides, and identical v2/v3 metrics (8.9129 stopped seconds per scheduled arrival, 42 completions, 63.9 seconds maximum service age). The initial test expectation of an override failed. Staggering west's start and using the archived NS-heavy seed for simultaneous overdue demand exercised the two mechanisms independently. This fixture adjustment affected diagnostic coverage only. The three held-out rate patterns, seeds, threshold and ranking policy stayed fixed.
