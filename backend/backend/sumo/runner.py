"""Run the junction in SUMO and interlock access to its shared conflict zone."""
from __future__ import annotations

import hashlib
import logging
import math
import subprocess
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import traci
import traci.constants as tc
from sumolib.miscutils import getFreeSocketPort
from traci.exceptions import FatalTraCIError

from backend.controllers.fair_selection import FairSelection
from backend.controllers.retention import FAIR, RETENTION, RULE_SETS, MAX_CONTINUOUS_S, renewal
from backend.controllers.fixed_time import FixedTimeController
from backend.controllers.fuzzy import MamdaniFuzzyController
from backend.controllers.safety_supervisor import Phase, SafetySupervisor
from backend.core.config import settings
from backend.metrics.collector import MetricsCollector
from backend.schemas.models import (
    Direction, Metrics, ReplayFrame, SimulationRequest, TurnType, VehicleTrajectory,
)
from backend.sumo.network import NetworkGenerator, _ROUTE_MAP
from backend.sumo.frame_store import FrameStore
from backend.traffic.generator import VehicleSpawn

TLS_ID = "center"
STEP_S = settings.SUMO_STEP_LENGTH
STOPPED_FLAG = 1
VEHICLE_LENGTH_M = 4.5
VEHICLE_WIDTH_M = 1.8
SUBSCRIPTION = (tc.VAR_LANE_ID, tc.VAR_LANEPOSITION, tc.VAR_SPEED,
                tc.VAR_POSITION, tc.VAR_ANGLE, tc.VAR_STOPSTATE)
SIM_SUBSCRIPTION = (tc.VAR_ARRIVED_VEHICLES_IDS, tc.VAR_DEPARTED_VEHICLES_IDS,
                    tc.VAR_TELEPORT_STARTING_VEHICLES_IDS,
                    tc.VAR_COLLIDING_VEHICLES_IDS)


class RunCancelled(Exception):
    """The owning job requested cancellation."""


class SafetyViolation(RuntimeError):
    """SUMO reported a collision, teleport, or reservation breach."""


class SumoStartupError(RuntimeError):
    """SUMO did not start or accept its TraCI connection."""


def _check_cancel(cancel: Event) -> None:
    if cancel.is_set():
        raise RunCancelled


@contextmanager
def sumo_connection(net: Path, routes: Path, seed: int, cancel: Event):
    """Own the subprocess even if startup, a TraCI step or closing fails."""
    port = getFreeSocketPort()
    command = [
        settings.find_sumo_tool(settings.SUMO_BINARY), "--net-file", str(net),
        "--route-files", str(routes), "--remote-port", str(port),
        "--step-length", str(STEP_S), "--seed", str(seed % (2**31)),
        "--no-step-log", "true", "--duration-log.disable", "true",
        "--time-to-teleport", "-1", "--collision.action", "warn",
        "--collision.check-junctions", "true", "--xml-validation", "never",
    ]
    with (net.parent / "sumo.log").open("w+b") as log:
        try:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        except OSError as exc:
            raise SumoStartupError("Could not launch SUMO") from exc
        connection = None
        try:
            deadline = time.monotonic() + 10
            while connection is None:
                _check_cancel(cancel)
                try:
                    connection = traci.connect(port, numRetries=0, host="127.0.0.1", proc=process)
                except FatalTraCIError:
                    if time.monotonic() >= deadline:
                        raise SumoStartupError("Timed out connecting to SUMO") from None
                    cancel.wait(0.03)
                except traci.TraCIException:
                    raise SumoStartupError(f"SUMO exited during startup (code {process.poll()})") from None
            # The Python TraCI client supplies no public socket-timeout setter.
            connection._socket.settimeout(5.0)
            yield connection
        except Exception:
            log.seek(0)
            diagnostics = log.read().decode(errors="replace").strip()
            if diagnostics:
                logging.getLogger(__name__).warning("SUMO diagnostics: %s", diagnostics)
            raise
        finally:
            try:
                if connection is not None:
                    with suppress(OSError, FatalTraCIError, traci.TraCIException):
                        connection.close(wait=False)
            finally:
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


@dataclass(slots=True)
class ObservedVehicle:
    lane: str
    lane_pos: float
    speed: float
    x: float
    y: float
    heading: float
    stopped: bool

    def overlaps_square(self, half_width: float) -> bool:
        """Separating-axis test for the full car and the square around the junction."""
        if max(abs(self.x), abs(self.y)) > half_width + VEHICLE_LENGTH_M + VEHICLE_WIDTH_M:
            return False
        heading = math.radians(self.heading)
        dx, dy = math.sin(heading), math.cos(heading)
        half_length, half_car_width = VEHICLE_LENGTH_M / 2, VEHICLE_WIDTH_M / 2
        # TraCI positions are front bumper centers. Translate to the car center.
        x, y = self.x - half_length * dx, self.y - half_length * dy
        reach = half_width * (abs(dx) + abs(dy))
        return (
            abs(x) <= half_width + half_length * abs(dx) + half_car_width * abs(dy)
            and abs(y) <= half_width + half_length * abs(dy) + half_car_width * abs(dx)
            and abs(x * dx + y * dy) <= reach + half_length
            and abs(x * dy - y * dx) <= reach + half_car_width
        )


class Junction:
    def __init__(self, net: Path, connection):
        root = ET.parse(net).getroot()
        node = root.find(f"./junction[@id='{TLS_ID}']")
        self.x, self.y = float(node.get("x")), float(node.get("y"))
        points = (map(float, point.split(",")) for point in node.get("shape").split())
        self.half_width = max(7.0, *(max(abs(x - self.x), abs(y - self.y)) for x, y in points))
        self.internal = {
            lane.get("id") for edge in root.findall("./edge[@function='internal']")
            for lane in edge.findall("lane")
        }
        self.network_hash = hashlib.sha256(ET.canonicalize(
            ET.tostring(root, encoding="unicode"), strip_text=True
        ).encode()).hexdigest()
        self.inbound = {f"{edges[0]}_0": direction for (direction, _), edges in _ROUTE_MAP.items()}
        self.outbound = {f"{out}_0" for _, out in _ROUTE_MAP.values()}
        self.links = connection.trafficlight.getControlledLinks(TLS_ID)
        movements = {(f"{src}_0", f"{dst}_0") for src, dst in _ROUTE_MAP.values()}
        if (len(self.links) != len(movements) or any(len(group) != 1 for group in self.links)
                or {(src, dst) for ((src, dst, _),) in self.links} != movements
                or any(via not in self.internal for ((_, _, via),) in self.links)):
            raise RuntimeError("SUMO controlled links do not match the 12 junction movements")
        self.link_approaches = [self.inbound[src] for ((src, _, _),) in self.links]
        self.connection = connection
        self.tls_state = None
        connection.junction.subscribeContext(
            TLS_ID, tc.CMD_GET_VEHICLE_VARIABLE, 250, SUBSCRIPTION,
        )
        connection.simulation.subscribe(SIM_SUBSCRIPTION)

    def signal(self, supervisor: SafetySupervisor) -> None:
        states = {"red": "r", "amber": "y", "green": "G"}
        state = "".join(states[supervisor.signal_states[d].value] for d in self.link_approaches)
        if state != self.tls_state:
            self.connection.trafficlight.setRedYellowGreenState(TLS_ID, state)
            self.tls_state = state

    def vehicles(self) -> dict[str, ObservedVehicle]:
        results = self.connection.junction.getContextSubscriptionResults(TLS_ID) or {}
        return {
            vid: ObservedVehicle(
                values[tc.VAR_LANE_ID], values[tc.VAR_LANEPOSITION], values[tc.VAR_SPEED],
                values[tc.VAR_POSITION][0] - self.x, values[tc.VAR_POSITION][1] - self.y,
                values[tc.VAR_ANGLE] % 360, bool(values[tc.VAR_STOPSTATE] & STOPPED_FLAG),
            )
            for vid, values in results.items()
        }

    def occupants(self, vehicles: dict[str, ObservedVehicle]) -> list[str]:
        return [
            vid for vid, car in vehicles.items()
            if (car.lane in self.internal
                or (car.lane in self.outbound and car.lane_pos < VEHICLE_LENGTH_M)
                or car.overlaps_square(self.half_width))
        ]


@dataclass(slots=True)
class RunOutput:
    metrics: Metrics
    frames: FrameStore
    schedule: tuple[VehicleSpawn, ...]
    network_hash: str
    sumo_version: str
    occupied_steps: int
    peak_occupancy: int
    cleared_movements: set[tuple[Direction, TurnType]]
    inserted_vehicles: int
    stopped_vehicle_seconds: float


def run_simulation(
    request: SimulationRequest,
    schedule: Sequence[VehicleSpawn],
    cancel: Event,
    progress: Callable[[float], None] = lambda _: None,
    *,
    capture_replay: bool = True,
    trace=None,
) -> RunOutput:
    _check_cancel(cancel)
    with TemporaryDirectory(prefix="nexus-") as directory:
        generator = NetworkGenerator(Path(directory))
        net = generator.generate()
        _check_cancel(cancel)
        routes = generator.write_routes_file(list(schedule))
        _check_cancel(cancel)
        with sumo_connection(net, routes, request.seed, cancel) as connection:
            return _step(request, tuple(schedule), cancel, progress, Junction(net, connection), capture_replay, trace)


def _step(request, schedule, cancel, progress, junction: Junction, capture_replay: bool, trace=None) -> RunOutput:
    connection = junction.connection
    _, sumo_version = connection.getVersion()
    controller = (FixedTimeController() if request.controller.kind == "fixed_time"
                  else MamdaniFuzzyController())
    policy = request.controller.rule_set_id if request.controller.kind == "mamdani" else None
    if policy is not None and policy not in RULE_SETS:
        raise ValueError(f"Unknown rule_set_id: {policy}")
    fair = FairSelection.configured() if policy == FAIR else None
    green_start = 0.0
    supervisor = SafetySupervisor()
    metric = MetricsCollector(request.duration_s, len(schedule))
    spawns = {spawn.vehicle_id: spawn for spawn in schedule}
    waits: dict[str, int] = {}
    green_until = controller.get_green_duration(supervisor.authorized_approach, {}, {})
    junction.signal(supervisor)
    if trace is not None:
        if fair is not None:
            trace.metadata.update(policy=policy, threshold_s=fair.threshold)
        trace.start(junction.network_hash, sumo_version, STEP_S, supervisor, green_until, controller)
    frames = FrameStore()
    if capture_replay:
        frames.append(ReplayFrame(time_s=0, signals=supervisor.get_signal_states(), vehicles=[]))
    occupied_steps = peak_occupancy = queued_count = inserted_vehicles = 0
    cleared_movements = set()
    full_steps = math.floor(request.duration_s / STEP_S + 1e-9)

    for tick in range(1, full_steps + 1):
        _check_cancel(cancel)
        connection.simulationStep()
        now = round(tick * STEP_S, 9)
        vehicles = junction.vehicles()
        simulation = connection.simulation.getSubscriptionResults()
        if simulation[tc.VAR_COLLIDING_VEHICLES_IDS] or simulation[tc.VAR_TELEPORT_STARTING_VEHICLES_IDS]:
            raise SafetyViolation(f"SUMO reported a collision or teleport at {now:g}s")
        inserted_vehicles += len(simulation[tc.VAR_DEPARTED_VEHICLES_IDS])

        occupants = junction.occupants(vehicles)
        reservation = supervisor.active_reservation_vehicle_id
        if len(occupants) > 1 or any(vid != reservation for vid in occupants):
            raise SafetyViolation(f"Conflict zone breach at {now:g}s: {occupants}, reserved={reservation}")
        occupied_steps += bool(occupants)
        peak_occupancy = max(peak_occupancy, len(occupants))
        reserved_car = vehicles.get(reservation)
        if reservation is not None:
            if reserved_car is None:
                raise SafetyViolation(f"Reserved vehicle {reservation} disappeared before clearing")
            if reserved_car.lane in junction.outbound and reservation not in occupants:
                supervisor.vehicle_cleared_zone(reservation)
                spawn = spawns[reservation]
                cleared_movements.add((spawn.approach, spawn.turn))

        queues = dict.fromkeys(Direction, 0)
        max_wait = dict.fromkeys(Direction, 0.0)
        leaders: dict[Direction, str] = {}
        next_waits = {}
        for vid, car in vehicles.items():
            direction = junction.inbound.get(car.lane)
            if direction is None:
                continue
            leader = leaders.get(direction)
            if leader is None or car.lane_pos > vehicles[leader].lane_pos:
                leaders[direction] = vid
            if car.speed <= metric.SPEED_THRESHOLD_MPS:
                queues[direction] += 1
                stopped_ticks = waits.get(vid, 0) + 1
                next_waits[vid] = stopped_ticks
                max_wait[direction] = max(max_wait[direction], stopped_ticks * STEP_S)
        waits = next_waits
        queued_count = sum(queues.values())
        metric.record_step(queued_count, len(simulation[tc.VAR_ARRIVED_VEHICLES_IDS]), STEP_S)

        if trace is not None:
            trace.observe(now, supervisor, queues, leaders)
        if fair is not None:
            fair.observe(now, leaders)
        previous_phase = supervisor.phase
        supervisor.update(STEP_S, occupants)
        approach = supervisor.authorized_approach
        if previous_phase != Phase.GREEN and supervisor.phase == Phase.GREEN:
            green_start = now
            green_until = now + controller.get_green_duration(approach, queues, max_wait)
            if trace is not None:
                trace.green(now, supervisor, queues, max_wait, green_until - now, controller)
        if trace is not None and previous_phase != supervisor.phase:
            trace.event(now, "transition", supervisor, queues, max_wait, previous=previous_phase)
        if supervisor.phase == Phase.GREEN and now >= green_until - 1e-9:
            # A released car still upstream must have time to reach its signal.
            if reserved_car is None or reserved_car.lane not in junction.inbound:
                extension = 0.0
                if policy in (RETENTION, FAIR):
                    extension, reason = renewal(now, green_start, approach, queues, leaders)
                    if trace is not None:
                        trace.event(now, "retention_granted" if extension else "retention_denied",
                                    supervisor, queues, max_wait, reason=reason, renewal_s=extension,
                                    green_start_s=green_start, continuous_s=round(now - green_start, 9),
                                    remaining_before_s=max(0.0, round(green_start + MAX_CONTINUOUS_S - now, 9)))
                if extension:
                    green_until = now + extension
                else:
                    if fair is None:
                        target = controller.get_next_approach(queues, max_wait, approach)
                        if trace is not None:
                            trace.selection(now, supervisor, queues, max_wait, target, controller)
                    else:
                        target, decision = fair.choose(now, approach, queues, max_wait, explain=trace is not None)
                        if trace is not None:
                            trace.event(now, "request", supervisor, queues, max_wait,
                                        policy=policy, target=target, **decision)
                    supervisor.request_phase_change(target)
                    if trace is not None and supervisor.phase != Phase.GREEN:
                        trace.event(now, "transition", supervisor, queues, max_wait, previous=Phase.GREEN)
            elif trace is not None:
                trace.event(now, "expiry_deferred", supervisor, queues, max_wait)
        if now + 1.0 <= green_until + 1e-9:
            leader = leaders.get(approach)
            if (leader is not None and vehicles[leader].stopped
                    and supervisor.try_grant_admission(leader, approach)):
                connection.vehicle.resume(leader)
                if fair is not None:
                    fair.admitted(now, approach)
                if trace is not None:
                    trace.event(now, 'admission', supervisor, queues, max_wait, vehicle=leader)
        junction.signal(supervisor)
        if capture_replay:
            frames.append(ReplayFrame(
                time_s=now,
                signals=supervisor.get_signal_states(),
                vehicles=[
                    VehicleTrajectory(vehicle_id=vid, approach=spawns[vid].approach, turn=spawns[vid].turn,
                                      x_m=car.x, y_m=car.y, heading_deg=car.heading)
                    for vid, car in vehicles.items()
                ],
            ))
        if tick % 10 == 0:
            progress(now / request.duration_s)

    # Record a partial observation interval from the last observed queue.
    metric.record_step(queued_count, step_s=max(0.0, request.duration_s - full_steps * STEP_S))
    _check_cancel(cancel)
    return RunOutput(metric.compute(), frames, schedule, junction.network_hash, sumo_version,
                     occupied_steps, peak_occupancy, cleared_movements, inserted_vehicles,
                     metric.stopped_vehicle_seconds)
