# TRAFFIC.AI — SUMO & TraCI Simulation Engine Specification

**Document Version:** 1.0.0  
**Target Audience:** Backend Simulation Engineers, Downstream Agent (Claude Opus 4.6)  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Tools:** Eclipse SUMO 1.20+, TraCI Python API, netconvert  

---

## 1. Intersection Geometry & Network Topology

The project requires a canonical **isolated 4-way intersection** operating under **right-hand driving rules**.

### 1.1 Dimensional Specifications
- **Approach Lengths:** Each approach leg (North, South, East, West) extends $100.0\text{ meters}$ outward from the intersection center.
- **Number of Lanes:** 1 inbound lane and 1 outbound lane per leg.
- **Lane Width:** $3.5\text{ meters}$.
- **Speed Limit:** $11.11\text{ m/s}$ ($40\text{ km/h}$) on approach edges; $5.56\text{ m/s}$ ($20\text{ km/h}$) on internal turning links.
- **Central Conflict Zone Box:** A square bounding box centered at $(0, 0)$ spanning $[-7.0, +7.0]\text{m}$ along both the $x$ and $y$ axes.
- **Stop Line Location:** Located $7.0\text{m}$ from the intersection center on all four inbound lanes.

### 1.2 Inbound & Outbound Legs
| Leg | Approach Direction | Inbound Edge ID | Outbound Edge ID | Inbound Bearing | Heading Entering ($^\circ$ CW from N) |
|---|---|---|---|---|---|
| **North** | Approaching from $+y$ | `edge_N_in` | `edge_N_out` | Southbound | $180^\circ$ |
| **South** | Approaching from $-y$ | `edge_S_in` | `edge_S_out` | Northbound | $0^\circ$ |
| **East** | Approaching from $+x$ | `edge_E_in` | `edge_E_out` | Westbound | $270^\circ$ |
| **West** | Approaching from $-x$ | `edge_W_in` | `edge_W_out` | Eastbound | $90^\circ$ |

---

## 2. Procedural XML Generation (`netconvert`)

The network is generated automatically at startup or runtime via procedural XML files compiled by SUMO's `netconvert` utility.

### 2.1 Nodes Definition (`junction.nod.xml`)
```xml
<?xml version="1.0" encoding="UTF-8"?>
<nodes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/nodes_file.xsd">
    <!-- Central Intersection Node -->
    <node id="center" x="0.0" y="0.0" type="traffic_light"/>
    
    <!-- Approach Outer Nodes -->
    <node id="node_N" x="0.0" y="100.0" type="priority"/>
    <node id="node_S" x="0.0" y="-100.0" type="priority"/>
    <node id="node_E" x="100.0" y="0.0" type="priority"/>
    <node id="node_W" x="-100.0" y="0.0" type="priority"/>
</nodes>
```

### 2.2 Edges Definition (`junction.edg.xml`)
```xml
<?xml version="1.0" encoding="UTF-8"?>
<edges xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/edges_file.xsd">
    <!-- North Leg -->
    <edge id="edge_N_in" from="node_N" to="center" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    <edge id="edge_N_out" from="center" to="node_N" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    
    <!-- South Leg -->
    <edge id="edge_S_in" from="node_S" to="center" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    <edge id="edge_S_out" from="center" to="node_S" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    
    <!-- East Leg -->
    <edge id="edge_E_in" from="node_E" to="center" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    <edge id="edge_E_out" from="center" to="node_E" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    
    <!-- West Leg -->
    <edge id="edge_W_in" from="node_W" to="center" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
    <edge id="edge_W_out" from="center" to="node_W" priority="75" numLanes="1" speed="11.11" spreadType="right"/>
</edges>
```

### 2.3 Connections Definition (`junction.con.xml`)
Each single inbound lane branches into 3 outgoing movements (Straight, Left, Right):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<connections xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/connections_file.xsd">
    <!-- From North -->
    <connection from="edge_N_in" to="edge_S_out" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="edge_N_in" to="edge_E_out" fromLane="0" toLane="0"/> <!-- Left Turn -->
    <connection from="edge_N_in" to="edge_W_out" fromLane="0" toLane="0"/> <!-- Right Turn -->
    
    <!-- From South -->
    <connection from="edge_S_in" to="edge_N_out" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="edge_S_in" to="edge_W_out" fromLane="0" toLane="0"/> <!-- Left Turn -->
    <connection from="edge_S_in" to="edge_E_out" fromLane="0" toLane="0"/> <!-- Right Turn -->
    
    <!-- From East -->
    <connection from="edge_E_in" to="edge_W_out" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="edge_E_in" to="edge_S_out" fromLane="0" toLane="0"/> <!-- Left Turn -->
    <connection from="edge_E_in" to="edge_N_out" fromLane="0" toLane="0"/> <!-- Right Turn -->
    
    <!-- From West -->
    <connection from="edge_W_in" to="edge_E_out" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="edge_W_in" to="edge_N_out" fromLane="0" toLane="0"/> <!-- Left Turn -->
    <connection from="edge_W_in" to="edge_S_out" fromLane="0" toLane="0"/> <!-- Right Turn -->
</connections>
```

### 2.4 Compilation Command
```bash
netconvert \
    --node-files=junction.nod.xml \
    --edge-files=junction.edg.xml \
    --connection-files=junction.con.xml \
    --output-file=junction.net.xml \
    --no-turnarounds=true \
    --junctions.corner-detail=5
```

---

## 3. Vehicle Models & Routes

### 3.1 Vehicle Type (`vType`)
```xml
<vType id="passenger_car"
       accel="2.6"
       decel="4.5"
       emergencyDecel="6.5"
       length="4.5"
       width="1.8"
       minGap="2.0"
       maxSpeed="11.11"
       guiShape="passenger"
       carFollowModel="Krauss"/>
```

### 3.2 Defined Routes (`junction.rou.xml`)
All 12 directional paths are explicitly named:
- `route_N_straight`: `["edge_N_in", "edge_S_out"]`
- `route_N_left`: `["edge_N_in", "edge_E_out"]`
- `route_N_right`: `["edge_N_in", "edge_W_out"]`
- `route_S_straight`: `["edge_S_in", "edge_N_out"]`
- `route_S_left`: `["edge_S_in", "edge_W_out"]`
- `route_S_right`: `["edge_S_in", "edge_E_out"]`
- `route_E_straight`: `["edge_E_in", "edge_W_out"]`
- `route_E_left`: `["edge_E_in", "edge_S_out"]`
- `route_E_right`: `["edge_E_in", "edge_N_out"]`
- `route_W_straight`: `["edge_W_in", "edge_E_out"]`
- `route_W_left`: `["edge_W_in", "edge_N_out"]`
- `route_W_right`: `["edge_W_in", "edge_S_out"]`

---

## 4. Project-Specific Safety Policy Implementation in TraCI

### 4.1 The Technical Challenge
In standard SUMO traffic light operation, a green signal allows an entire platoon of following vehicles to enter the junction continuously with standard headway ($minGap \approx 2.0\text{m}$). **This directly violates the project's core safety invariant:**
> *"At any instant, allow at most ONE vehicle in the shared intersection conflict zone, regardless of approach or maneuver. Keep others queued behind stop lines."*

### 4.2 The TraCI Reservation Interlock Solution
To strictly enforce this rule without relying on standard SUMO traffic light phase logic alone:

1. **Junction Conflict Zone Polygon:**
   A spatial bounding box is defined around the central junction node:
   $$\mathcal{B}_{\text{conflict}} = \{(x, y) \mid -7.0\text{m} \le x \le 7.0\text{m}, -7.0\text{m} \le y \le 7.0\text{m}\}$$
   Additionally, SUMO internal lane identifiers (lanes starting with `":center_"`) are monitored.

2. **Dynamic Entry Metering via TraCI Virtual Stop:**
   The `SignalSafetySupervisor` maintains an active lock: `active_reservation_id: Optional[str] = None`.
   - On the authorized green approach, only the **first vehicle in queue** is permitted to enter.
   - All following vehicles on the same approach are assigned a temporary stop at the stop line ($position = 93.0\text{m}$ on the $100\text{m}$ inbound edge) via:
     ```python
     traci.vehicle.setStop(veh_id, edge_id, pos=93.0, flags=0)
     ```
   - When the leader enters the conflict zone (`position > 93.0m` or `lane_id.startswith(":center")`):
     $$\text{active\_reservation\_id} = \text{veh\_id}$$
   - The trailing vehicle is held at the stop line.

3. **Rear-Bumper Clearance Detection:**
   A vehicle continues to hold the reservation until its **entire physical body (rear bumper)** clears the conflict zone.
   - In TraCI, `traci.vehicle.getPosition(veh_id)` returns the position of the front bumper.
   - For vehicle length $L = 4.5\text{m}$, the rear bumper position is:
     $$\mathbf{p}_{\text{rear}} = \mathbf{p}_{\text{front}} - L \cdot \begin{pmatrix} \sin(\theta) \\ \cos(\theta) \end{pmatrix}$$
     where $\theta$ is the vehicle heading in radians.
   - Alternatively, rear clearance is confirmed when:
     1. The vehicle's current lane ID is an outbound edge (`edge_N_out`, `edge_S_out`, `edge_E_out`, `edge_W_out`).
     2. The vehicle's lane position on the outbound edge exceeds vehicle length $L$:
        ```python
        traci.vehicle.getLanePosition(veh_id) >= traci.vehicle.getLength(veh_id)
        ```
   - Once confirmed, `active_reservation_id` is set to `None`.
   - If the current approach remains green, the next vehicle's stop is cleared via `traci.vehicle.resumeStop(next_veh_id)`.

4. **Phase Transition Interlock:**
   When the controller requests a switch to a new approach:
   - Green approach switches to **Amber (Yellow)** for exactly $3.0\text{s}$ (30 ticks at 10 Hz). No new vehicle may enter during Amber.
   - After Amber, the system switches to **All-Red** for $\ge 2.0\text{s}$ (20 ticks at 10 Hz).
   - If `active_reservation_id is not None` when the 2.0s all-red timer expires, **All-Red persists indefinitely** until the active vehicle's rear clears the outbound boundary.
   - Only after both the minimum all-red timer has elapsed AND `active_reservation_id is None` is the new approach granted Green.

---

## 5. TraCI Execution Loop & Coordinate Transformation

### 5.1 Simulation Configuration
SUMO is executed as a subprocess via TraCI with flags:
```python
sumo_cmd = [
    "sumo",
    "--net-file", "junction.net.xml",
    "--route-files", "simulation_routes.rou.xml",
    "--step-length", "0.1",
    "--no-step-log", "true",
    "--time-to-teleport", "-1",  # Prevent SUMO auto-teleporting jammed cars
    "--collision.action", "warn"
]
traci.start(sumo_cmd)
```

### 5.2 Step Execution & State Extraction (10 Hz)
At each step ($t = k \times 0.1\text{s}$):
```python
traci.simulationStep()

# 1. Update safety supervisor & signals
supervisor.update_tick(0.1, traci)

# 2. Extract vehicle trajectories
active_vehicle_ids = traci.vehicle.getIDList()
frame_trajectories = []

for veh_id in active_vehicle_ids:
    pos_x, pos_y = traci.vehicle.getPosition(veh_id)
    angle = traci.vehicle.getAngle(veh_id)  # Clockwise degrees from North [0, 360)
    speed = traci.vehicle.getSpeed(veh_id)
    route = traci.vehicle.getRoute(veh_id)
    
    # Identify approach and turn intention from route metadata
    approach = get_approach_from_route(route)
    turn = get_turn_from_route(route)
    
    frame_trajectories.append(VehicleTrajectory(
        vehicle_id=veh_id,
        approach=approach,
        turn=turn,
        x_m=round(pos_x, 2),
        y_m=round(pos_y, 2),
        heading_deg=round(angle, 1)
    ))
```

### 5.3 Geometric Coordinate Transformation to Frontend
- **SUMO World Coordinates:** Origin $(0, 0)$ is junction center. $+x$ East, $+y$ North (Cartesian meters).
- **Frontend SVG ViewBox:** $300 \times 300$ pixels. Origin $(0, 0)$ Top-Left, Center at $(150, 150)$. $+x$ East, $+y$ South.
- **Scaling Factor:**
  The SVG roadway is 62 units wide for a 2-lane road ($7.0\text{m}$ width).
  $$S = \frac{62\text{ SVG units}}{20.0\text{m total junction width}} \approx 3.1\text{ units/meter}$$
- **Mapping Formula:**
  $$x_{\text{svg}} = 150.0 + x_m \cdot S$$
  $$y_{\text{svg}} = 150.0 - y_m \cdot S$$
  $$\text{rotation}_{\text{svg}} = \text{heading\_deg}$$
