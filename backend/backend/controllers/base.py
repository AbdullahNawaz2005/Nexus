from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Dict, Optional
from backend.schemas.models import Direction

class BaseSignalController(ABC):
    @abstractmethod
    def get_next_approach(self, queue_lengths: Dict[Direction, int], wait_times: Dict[Direction, float], current_approach: Direction) -> Direction:
        """Select the next approach to receive green."""
        ...
    
    @abstractmethod
    def get_green_duration(self, approach: Direction, queue_lengths: Dict[Direction, int], wait_times: Dict[Direction, float]) -> float:
        """Return the green duration in seconds for the given approach."""
        ...
