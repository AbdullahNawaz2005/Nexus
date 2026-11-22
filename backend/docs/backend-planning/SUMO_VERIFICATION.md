# TRAFFIC.AI backend verification

Verified on Windows with Python 3.12.10, SUMO and netconvert 1.28.0, and TraCI 1.28.0. The original planning and recovery documents describe earlier states of the backend.

## Safety interlock

Every route file vehicle is created with a SUMO stop 0.6 m before its compiled inbound lane ends. The generated lane is 92.8 m long, so the vehicle's front stops at or before 92.2 m. The planned stop lasts beyond the maximum permitted simulation duration. On green, only the head vehicle on the authorized approach is eligible, and the supervisor acquires the reservation before TraCI calls `vehicle.resume`. Following vehicles retain their individual SUMO stops. The runner reads the 12 controlled links from TraCI and maps them by incoming and outgoing lanes.

The reservation remains while a vehicle traverses the internal junction lanes and until its outbound lane position covers its length and its footprint clears the monitored square. The square encloses the compiled junction and the specified ±7 m area. For this network its half-width is 7.2 m. The monitor uses SUMO front bumper position and heading to test the full 4.5 m by 1.8 m vehicle footprint at every 0.1 s step. The run fails on overlapping occupancy, unauthorized occupancy, a SUMO collision, or a teleport. Only one approach can display green or amber. Amber runs for 3 s and all-red for at least 2 s, with the next green blocked until the reservation and zone are clear. Admissions close during the last second of the green budget. An already released vehicle still upstream retains green until it reaches the junction.

The stress test scheduled 48 vehicles across four approaches in the first 1.1 s, with every turn repeated. Both controllers cleared all 12 movements with peak occupancy 1. SUMO recorded 1,121 occupied steps for fixed-time and 1,223 for Mamdani over 220 seconds. The independent replay check used the bounding box of the rotated vehicle footprint and checked signal clearance on every frame. The test also checked the actual outbound heading for every movement.

## Mamdani rules

Both inference systems use minimum antecedent strength, minimum clipping, maximum aggregation and centroid defuzzification by trapezoidal integration. Queue input is clamped to 0–20 vehicles and wait input to 0–60 seconds. Wait comes from consecutive SUMO observations at or below 0.1 m/s on an inbound lane, including vehicles held at the admission stop.

| Input | Set | Shape and points |
|---|---|---|
| Queue | LOW | Trapezoid (0, 0, 2, 5) |
| Queue | MED | Triangle (3, 7, 11) |
| Queue | HIGH | Trapezoid (9, 14, 20, 20) |
| Wait | SHORT | Trapezoid (0, 0, 10, 20) |
| Wait | MOD | Triangle (15, 30, 45) |
| Wait | LONG | Trapezoid (40, 50, 60, 60) |

Approach selection applies nine rules to each candidate using its queue and maximum wait. The highest centroid wins. The current approach is excluded and ties use North, South, East, West order. The priority output is sampled every 0.5 on the 0–100 domain.

| Candidate queue | SHORT wait | MOD wait | LONG wait |
|---|---|---|---|
| LOW | VERY_LOW | LOW | HIGH |
| MED | LOW | MEDIUM | HIGH |
| HIGH | MEDIUM | HIGH | CRITICAL |

| Priority set | Shape and points |
|---|---|
| VERY_LOW | Trapezoid (0, 0, 10, 25) |
| LOW | Triangle (15, 30, 45) |
| MEDIUM | Triangle (35, 50, 65) |
| HIGH | Triangle (55, 72, 88) |
| CRITICAL | Trapezoid (78, 91, 100, 100) |

Green time adds a 6 s base to the extension centroid sampled every 0.1 s on the 0–16 s domain. The 27 rules use the authorized approach queue, the largest competing queue and the longest competing wait.

| Authorized queue | Largest competing queue | SHORT wait | MOD wait | LONG wait |
|---|---|---|---|---|
| LOW | LOW | SHORT | ZERO | ZERO |
| LOW | MED | ZERO | ZERO | ZERO |
| LOW | HIGH | ZERO | ZERO | ZERO |
| MED | LOW | LONG | MEDIUM | ZERO |
| MED | MED | MEDIUM | SHORT | ZERO |
| MED | HIGH | SHORT | ZERO | ZERO |
| HIGH | LOW | LONG | LONG | SHORT |
| HIGH | MED | LONG | MEDIUM | SHORT |
| HIGH | HIGH | MEDIUM | SHORT | ZERO |

| Extension set | Shape and points |
|---|---|
| ZERO | Trapezoid (0, 0, 1, 3) |
| SHORT | Triangle (2, 5, 8) |
| MEDIUM | Triangle (6, 9, 12) |
| LONG | Trapezoid (10, 13, 16, 16) |

## Matched experiments

Each pair ran for 120 s with seed 42, the same compiled junction, and the same seeded arrival and turn schedule. Stopped time is the sum of stopped inbound vehicle-seconds divided by scheduled arrivals, including arrivals SUMO has yet to insert. Mean queue uses the same numerator divided by observation time. Exits come from SUMO's arrived-vehicle events. Uninserted vehicles are outside the observed queue. Replay uses SUMO coordinates relative to the center, with heading clockwise from north.

| Demand N/S/E/W (vehicles/h) | Scheduled | Stopped s per arrival, fixed / Mamdani | Mean queue, fixed / Mamdani | Exits, fixed / Mamdani | Occupied 0.1 s steps, fixed / Mamdani |
|---|---:|---:|---:|---:|---:|
| Balanced 300/300/300/300 | 38 | 20.9474 / 23.0237 | 6.6333 / 7.2908 | 14 / 13 | 464 / 460 |
| NS-heavy 600/540/180/180 | 50 | 25.0740 / 23.0200 | 10.4475 / 9.5917 | 13 / 14 | 404 / 486 |
| EW-heavy 180/180/540/600 | 43 | 28.2163 / 23.3860 | 10.1108 / 8.3800 | 11 / 15 | 396 / 492 |
| Zero 0/0/0/0 | 0 | null / null | 0 / 0 | 0 / 0 | 0 / 0 |

Mamdani performed worse on all three metrics for balanced demand, and better on all three in both directional-heavy cases at this seed. This experiment measures one seed per scenario. Each nonzero run peaked at one vehicle in the monitored zone. Zero demand produced zero occupancy and exits for both controllers.

To reproduce the experiments and stress tests from the backend directory, run `.\.venv\Scripts\python.exe -m pytest -q -s tests/test_sumo.py`.
