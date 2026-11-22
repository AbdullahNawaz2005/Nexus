from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List
import numpy as np
from backend.schemas.models import Direction, TurnType, TrafficDemand

TURN_SEQUENCE = [TurnType.STRAIGHT, TurnType.RIGHT, TurnType.LEFT, TurnType.STRAIGHT, TurnType.LEFT, TurnType.RIGHT]

@dataclass(frozen=True)  
class VehicleSpawn:
    vehicle_id: str
    approach: Direction
    turn: TurnType
    spawn_time_s: float

class TrafficDemandGenerator:
    def __init__(self, demand: TrafficDemand, seed: int, duration_s: float):
        self.demand = demand
        self.seed = seed
        self.duration_s = duration_s
    
    def generate_schedule(self) -> List[VehicleSpawn]:
        """Generate deterministic arrival schedule using seeded Poisson process.
        Each direction gets a sub-RNG derived from (seed, direction_index).
        Returns a flat list sorted by spawn_time_s."""
        all_spawns: List[VehicleSpawn] = []
        directions = [Direction.NORTH, Direction.SOUTH, Direction.EAST, Direction.WEST]
        
        for dir_idx, direction in enumerate(directions):
            rate_vph = self.demand.for_direction(direction)
            if rate_vph <= 0:
                continue
            
            # Deterministic sub-seed per direction
            rng = np.random.default_rng(seed=self.seed * 4 + dir_idx)
            mean_headway_s = 3600.0 / rate_vph
            
            t = 0.0
            seq = 0
            while t < self.duration_s:
                # Exponential inter-arrival (Poisson process)
                dt = rng.exponential(mean_headway_s)
                t += dt
                if t >= self.duration_s:
                    break
                
                turn = TURN_SEQUENCE[(seq + dir_idx) % len(TURN_SEQUENCE)]
                veh_id = f"veh_{direction.value}_{seq}"
                all_spawns.append(VehicleSpawn(
                    vehicle_id=veh_id,
                    approach=direction,
                    turn=turn,
                    spawn_time_s=t,
                ))
                seq += 1
        
        all_spawns.sort(key=lambda s: s.spawn_time_s)
        return all_spawns
    
    def total_scheduled(self) -> int:
        return len(self.generate_schedule())
