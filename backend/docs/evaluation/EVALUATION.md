# Matched SUMO controller evaluation

82 scheduled pairs on SUMO 1.28.0. Seeds 7, 19, 31, 47, 73, 101, 127, 173, 211, 277 for each nonzero pattern and seed 7 for zero demand. Each pair shares its arrival and turn schedule. The controller rules were held fixed.

Means ± sample SD across seeds. Each cell lists Fixed-Time / Mamdani. A dash denotes an undefined statistic.

| Scenario | Duration (s) | Pairs | Stopped s/arrival | Mean queue (veh) | Throughput (veh/h) |
|---|---:|---:|---:|---:|---:|
| Balanced | 120 | 10 | 26.51 ± 3.62 / 23.04 ± 3.27 | 8.97 ± 1.81 / 7.83 ± 1.81 | 414.00 ± 70.43 / 474.00 ± 61.32 |
| Balanced | 300 | 10 | 56.97 ± 4.16 / 51.62 ± 5.49 | 19.18 ± 2.52 / 17.46 ± 3.16 | 547.20 ± 29.50 / 602.40 ± 31.90 |
| NS-heavy | 120 | 10 | 26.54 ± 2.95 / 21.56 ± 3.47 | 10.96 ± 1.97 / 8.88 ± 1.70 | 420.00 ± 52.92 / 510.00 ± 74.83 |
| NS-heavy | 300 | 10 | 45.86 ± 4.78 / 45.34 ± 3.69 | 19.09 ± 1.67 / 18.92 ± 1.82 | 540.00 ± 28.28 / 594.00 ± 28.43 |
| EW-heavy | 120 | 10 | 27.96 ± 2.35 / 23.49 ± 3.84 | 11.84 ± 1.80 / 10.03 ± 2.46 | 408.00 ± 60.33 / 480.00 ± 37.42 |
| EW-heavy | 300 | 10 | 48.03 ± 4.68 / 46.47 ± 4.93 | 19.72 ± 2.04 / 19.11 ± 2.45 | 536.40 ± 32.52 / 585.60 ± 15.80 |
| North dominant | 120 | 10 | 24.12 ± 2.96 / 16.85 ± 2.42 | 8.41 ± 1.03 / 5.96 ± 1.37 | 309.00 ± 58.40 / 429.00 ± 42.54 |
| North dominant | 300 | 10 | 33.33 ± 3.96 / 27.80 ± 2.59 | 11.62 ± 1.08 / 9.75 ± 1.18 | 427.20 ± 41.26 / 583.20 ± 21.32 |
| Zero | 120 | 1 | — / — | 0.00 ± — / 0.00 ± — | 0.00 ± — / 0.00 ± — |
| Zero | 300 | 1 | — / — | 0.00 ± — / 0.00 ± — | 0.00 ± — / 0.00 ± — |

The pooled nonzero trials cover 6387 scheduled arrivals per controller and 16800 seconds per controller. Fixed-Time completed 2226 trips and Mamdani completed 2602. Pooled Mamdani changes were -8.59% for stopped time per arrival and +16.89% for throughput.

Mamdani had higher stopped time in 6 of 80 accepted nonzero pairs and fewer completed trips in 0 pairs.

Pooling divides total stopped vehicle-seconds by scheduled arrivals for stopped time and by total observation seconds for queue. Throughput is completed trips per observation hour. Zero demand is excluded from pooling. The stopped-time numerator includes only vehicles observed on inbound lanes at up to 0.1 m/s. Uninserted arrivals stay in the denominator, and every trip with no SUMO arrival event by the horizon remains incomplete.

The runner detected 0 safety violations. Any such violation stops the trial and excludes its pair from performance aggregation. Covariates are fixed demand rates, tested at 120 and 300 seconds, for a single junction. Results are descriptive. Burst arrivals, 600-second experiments and statistical inference were outside this matrix.

See [evaluation.json](evaluation.json) for per-seed differences (Mamdani minus Fixed-Time), percentages, schedule hashes, incomplete trips and per-scenario statistics. Percentage change is undefined for a zero baseline or missing metric.
