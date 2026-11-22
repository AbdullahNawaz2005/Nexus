from __future__ import annotations
from enum import Enum
from typing import Dict, List, Optional
from backend.schemas.models import Direction, SignalColor


class Phase(str, Enum):
    GREEN = "green"
    YELLOW = "yellow"
    ALL_RED = "all_red"


YELLOW_DURATION_S: float = 3.0
MIN_ALL_RED_S: float = 2.0


class SafetySupervisor:
    """Signal safety supervisor enforcing:
    - One authorized approach at a time
    - Yellow 3.0 s, all-red >= 2.0 s (extended until conflict zone clear)
    - Single-vehicle conflict zone reservation
    """

    def __init__(self) -> None:
        # Start with North green
        self.authorized_approach: Direction = Direction.NORTH
        self.phase: Phase = Phase.GREEN
        self.phase_timer: float = 0.0

        # Signal states: green for north, red for all others
        self.signal_states: Dict[Direction, SignalColor] = {
            Direction.NORTH: SignalColor.GREEN,
            Direction.SOUTH: SignalColor.RED,
            Direction.EAST: SignalColor.RED,
            Direction.WEST: SignalColor.RED,
        }

        # Conflict zone reservation (at most one vehicle)
        self.active_reservation_vehicle_id: Optional[str] = None

        # Pending transition target
        self.pending_next_approach: Optional[Direction] = None

    # ── public API ─────────────────────────────────────────────────────

    def request_phase_change(self, target: Direction) -> None:
        """Initiate a transition to *target* approach.

        If we are already green for *target*, this is a no-op.
        If a transition is already underway the pending target is updated.
        """
        if self.phase == Phase.GREEN and target == self.authorized_approach:
            return
        self.pending_next_approach = target
        if self.phase == Phase.GREEN:
            # Begin yellow for the current authorized approach
            self._enter_yellow()

    def update(self, dt_s: float, conflict_zone_vehicle_ids: List[str]) -> None:
        """Advance timers and manage phase transitions."""
        if self.phase == Phase.GREEN:
            # Nothing to tick while green; transitions start via request_phase_change
            return

        self.phase_timer += dt_s

        if self.phase == Phase.YELLOW:
            if self.phase_timer + 1e-9 >= YELLOW_DURATION_S:
                self._enter_all_red()
            return

        if self.phase == Phase.ALL_RED:
            # Must wait at least MIN_ALL_RED_S *and* conflict zone must be clear
            zone_clear = len(conflict_zone_vehicle_ids) == 0
            if (self.phase_timer + 1e-9 >= MIN_ALL_RED_S and zone_clear
                    and self.active_reservation_vehicle_id is None):
                self._enter_green()
            return

    def get_signal_states(self) -> Dict[Direction, SignalColor]:
        return dict(self.signal_states)

    def try_grant_admission(self, vehicle_id: str, approach: Direction) -> bool:
        """Reserve the zone before releasing a stopped vehicle (one step-loop owner)."""
        if (self.phase != Phase.GREEN or approach != self.authorized_approach
                or self.active_reservation_vehicle_id is not None):
            return False
        self.active_reservation_vehicle_id = vehicle_id
        return True

    def vehicle_cleared_zone(self, vehicle_id: str) -> None:
        """Release the conflict zone reservation held by *vehicle_id*."""
        if self.active_reservation_vehicle_id == vehicle_id:
            self.active_reservation_vehicle_id = None

    def is_green_for(self, direction: Direction) -> bool:
        return self.signal_states[direction] == SignalColor.GREEN

    # ── internal transitions ───────────────────────────────────────────

    def _enter_yellow(self) -> None:
        self.phase = Phase.YELLOW
        self.phase_timer = 0.0
        # Set the currently authorized approach to amber; others stay red
        for d in Direction:
            if d == self.authorized_approach:
                self.signal_states[d] = SignalColor.AMBER
            else:
                self.signal_states[d] = SignalColor.RED

    def _enter_all_red(self) -> None:
        self.phase = Phase.ALL_RED
        self.phase_timer = 0.0
        for d in Direction:
            self.signal_states[d] = SignalColor.RED

    def _enter_green(self) -> None:
        if self.pending_next_approach is not None:
            self.authorized_approach = self.pending_next_approach
            self.pending_next_approach = None
        self.phase = Phase.GREEN
        self.phase_timer = 0.0
        for d in Direction:
            if d == self.authorized_approach:
                self.signal_states[d] = SignalColor.GREEN
            else:
                self.signal_states[d] = SignalColor.RED
