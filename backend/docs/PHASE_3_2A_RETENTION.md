# Phase 3.2A: bounded green retention

At expiry, the original Mamdani policy ranks three non-current approaches. Even if only the active approach has stopped vehicles, this produces a change request. Returning the current direction alone would leave the admission deadline expired.

## Policy and timing

Submit controller {"kind":"mamdani","rule_set_id":"ruleset-v2-retention"} to opt in. The frontend still requests ruleset-v1. Both versions use the same priority rules, tie order, membership sets, centroid and initial green calculation. The fixed-time plan remains plan-v1. Unknown Mamdani IDs raise an explicit error.

Only evaluate at an expired GREEN after the upstream reservation guard allows a change decision. Require a positive stopped count on the authorized approach, zero stopped competitors, and zero vehicles on every competing inbound lane, including moving vehicles. The runner uses the keys of its per-approach inbound leader map for this last test. Empty current approaches follow normal selection.

The continuous clock starts at time zero or on actual entry to green. At an eligible tick, authorize min(2 seconds, start + 24 seconds minus now). Set the new admission deadline from now. The original budget and every renewal share the same clock. At exhaustion, or if any demand test fails, call the existing selection and transition path. These two constants are research parameters. A competitor observed during an authorized window can wait up to the remaining two seconds for the next policy decision. Clearance, reservation deferral and selection of another approach can add waiting time before service.

The supervisor controls every transition and admission. The one-second admission cutoff also applies to renewed windows. A protected upstream vehicle may defer expiry beyond the policy cap. Collision, teleport, occupancy, all-red clearance, yellow timing and cleanup still run in the shared loop.

## Reading the trace

The existing schema-v1 envelope accepts additional event kinds for the opt-in policy. A green_budget event is the original request. Each safe expiry evaluation emits exactly one retention_granted or retention_denied event with the eligibility reason, renewal_s, green_start_s, continuous_s and remaining_before_s. Queues and inbound presence are observed at the decision tick. A denial records the first failing predicate; other failures can be examined in the snapshot. expiry_deferred records a protected upstream reservation without a policy decision. request identifies the actual selection before the supervisor changes signals. Existing empty_green intervals and demand_to_empty timestamps describe observed conditions; an empty target alone cannot establish waste.

## Reproduce

Run from the backend directory with the project dependencies, frontend dependencies for contract tests, SUMO and netconvert 1.28.0, and SUMO_HOME configured. In PowerShell:

    python -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP/traffic-tests-$([guid]::NewGuid())" tests
    python -m backend.evaluate_retention
    python -m backend.trace_pair ./new-trace-directory --rule-set ruleset-v2-retention --scenario Balanced --seed 31 --duration 120

The evaluator emits JSON to stdout. Within each case all three policies receive the same schedule, seed, network, simulation step, observation window and initial north green. Schedule hashes cover vehicle IDs, timestamps and turns. Three archived scenarios diagnose known difficult seeds. North-only is the primary mechanical test. The late-competitor case adds one straight eastbound arrival at 52 seconds to that same northbound schedule, intentionally inside a renewal. No parameters were fitted. Other seeds remain available for held-out evaluation.

## Results on SUMO 1.28.0

Cells give stopped seconds per scheduled arrival / completed trips. All 15 runs completed.

| Case (seed, horizon) | Fixed-time | Mamdani v1 | Mamdani v2 |
|---|---:|---:|---:|
| Balanced (31, 120 s) | 19.3500 / 11 | 19.7412 / 13 | 19.7412 / 13 |
| NS-heavy (101, 300 s) | 38.2348 / 50 | 40.9452 / 52 | 40.9452 / 52 |
| EW-heavy (277, 300 s) | 46.2273 / 48 | 46.6811 / 50 | 46.6811 / 50 |
| North-only (7, 120 s) | 18.9365 / 3 | 8.5077 / 11 | 7.8115 / 12 |
| Late competitor (7, 120 s) | 19.3491 / 4 | 9.0038 / 12 | 9.1925 / 12 |

**Observed regression.** In the late-competitor case v2 increased mean stopped queue from 3.9767 to 4.0600 and east's longest continuously queued interval without green from 36.1 to 38.0 seconds. Completions were equal. North received a two-second renewal at 51.7 seconds. At 53.7 seconds east was present and north's stopped queue was empty; normal selection resumed. Eventual service still depended on the original priority function.

**Observed improvement.** In the north-only case v2 granted four seconds over two renewals. Mean queue fell from 3.6867 to 3.3850, and north's longest queued interval without green fell from 21.0 to 19.8 seconds. Both policies still made three empty-target requests and 18 color transitions over this horizon. The intervention postponed eligible switches; these runs did not demonstrate fewer total switches. No renewals occurred in the three archived scenarios.

[Full matched results](retention_results.json) include actual green seconds by direction, yellow and all-red seconds, color transitions, admissions by approach, maximum continuously queued time without green per approach, grants and authorized seconds, empty-target requests, inserted and scheduled arrivals, completions and incomplete trips. Queue integrates inbound vehicles stopped at or below 0.1 m/s. Dividing that integral by scheduled arrivals gives stopped seconds per scheduled arrival; dividing by observation time gives mean queue. Incomplete includes all scheduled trips that did not reach the route end. Admission counts and longest queued intervals characterize service distribution within the horizon. Raw admission counts depend on demand.

## Verification and limitations

Parity tests compare complete traced and untraced outputs. Real trajectory checks cover four single-direction cases, zero demand, balanced, asymmetric and high four-way demand. A deliberately stalled reserved vehicle tests the safety override. A staged arrival tests renewed-window expiry. Archived fixtures check legacy outcomes. An independent run of merged commit 0960771 and this branch produced identical SHA-256 digests of the full result, replay and decision trace for balanced seed 31 for each legacy controller.

This small diagnostic matrix cannot establish general superiority, an individual vehicle wait bound, or causal attribution to a particular fuzzy rule. The evidence applies to one simulated junction and ideal inbound observations. Future experiments can examine tie-breaking, green-duration tuning and camera-derived state separately.
