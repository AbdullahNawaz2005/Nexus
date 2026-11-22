from __future__ import annotations
from typing import Dict
from backend.schemas.models import Direction
from backend.controllers.base import BaseSignalController

APPROACH_ORDER = [Direction.NORTH, Direction.SOUTH, Direction.EAST, Direction.WEST]

class FixedTimeController(BaseSignalController):
    GREEN_DURATION_S: float = 12.0
    
    def get_next_approach(self, queue_lengths: Dict[Direction, int], wait_times: Dict[Direction, float], current_approach: Direction) -> Direction:
        idx = APPROACH_ORDER.index(current_approach)
        return APPROACH_ORDER[(idx + 1) % 4]
    
    def get_green_duration(self, approach: Direction, queue_lengths: Dict[Direction, int], wait_times: Dict[Direction, float]) -> float:
        return self.GREEN_DURATION_S
