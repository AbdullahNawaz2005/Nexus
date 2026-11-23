# Decision trace v1

From the backend directory with its Python dependencies, SUMO and netconvert 1.28.0 installed, run:

    python -m backend.trace_pair /path/to/new-directory --scenario Balanced --seed 31 --duration 120

The destination must be new. Each controller gets its own JSON file. The exporter runs the same schedule twice, without replay. FastAPI never enables tracing by default. For programmatic use pass a fresh DecisionTrace as the keyword trace to run_simulation; the caller owns its lifetime, including after an exception.

## Reading an export

The envelope records the full request (including controller version), scenario, baseline-compatible SHA-256 of the generated schedule, network hash, SUMO version, and step size. Array order breaks ties among events at the same simulation time. Initial green uses the controller's empty initial snapshot. Each event records the current authorized approach, supervisor phase, reservation vehicle or null, inbound presence, per-direction stopped count and maximum consecutive stop in seconds. An admission records the newly reserved vehicle. A deferred expiry means a reserved upstream vehicle prevented the change request.

A request records the chosen target before transition. Mamdani scores cover non-current candidates only. The first tied maximum in priority order wins. Green budgets carry requested seconds. Fuzzy inputs are selected queue, maximum competing queue, maximum competing wait. Active rules list all nonzero firing strengths before max aggregation; multiple rules may support the same consequent. These diagnostics recompute the same inference at decision time.

Intervals coalesce identical observations. Signals govern the elapsed step; inbound presence and stopped queues are sampled at its right edge. Phase spans give actual observed green, yellow and all-red durations including the partial final phase. Only simulated whole ticks are observed. Transitions count individual color changes, including yellow to all-red. Empty green requires zero inbound vehicles on the authorized approach. A zero stopped queue can still contain moving vehicles. The demand_to_empty flag compares actual inbound presence at the request. Extended unserved intervals require a continuously positive stopped queue without green for at least 30 seconds; this diagnostic threshold does not affect control. An interval measures approach service opportunity, not individual trip delay.

Stopped seconds per scheduled arrival integrate inbound vehicles at or below 0.1 m/s and divide by scheduled arrivals. Incomplete trips equal scheduled arrivals minus completed routes at the horizon. Partial exports on exceptions describe the successfully observed prefix; a process kill or disk failure can prevent export.

## Matched diagnostic run

Balanced, seed 31, 120 seconds, 34 scheduled trips per controller on SUMO 1.28.0. Fixed-time and Mamdani reproduced the archived stopped-time difference (+0.3912 seconds per arrival) and completion difference (+2).

| Observed measure | Fixed-time | Mamdani |
|---|---:|---:|
| Green seconds N/S/E/W | 24/24/24/13 | 25.6/11/21/22.4 |
| Yellow / all-red seconds | 21/14 | 24/16 |
| Color transitions | 21 | 24 |
| Empty green intervals | N 0-12, S 17-29 | N 0-11, S 16-27 |
| Queued without green at least 30 s | 5 intervals | 6 intervals |
| Longest such interval | W 63-119 | N 22.5-67.4 |
| Completed / incomplete trips | 11/23 | 13/21 |
| Stopped seconds per scheduled arrival | 19.3500 | 19.7412 |

Mamdani used one additional clearance cycle, allocated 13 fewer green seconds to south, and had no demand-to-empty selection in this run. Its two empty greens occurred at startup. The aggregate stopped-time difference cannot be attributed to a particular rule from this pair alone. The exported events provide the complete decision-by-decision queue and wait series.
