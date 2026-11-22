from __future__ import annotations
from backend.schemas.models import Metrics

class MetricsCollector:
    SPEED_THRESHOLD_MPS: float = 0.1
    
    def __init__(self, duration_s: float, scheduled_arrivals: int):
        self.duration_s = duration_s
        self.scheduled_arrivals = scheduled_arrivals
        self.stopped_vehicle_seconds: float = 0.0
        self.exited_count: int = 0
    
    def record_step(self, queued_count: int, newly_exited: int = 0, step_s: float = 0.1):
        self.stopped_vehicle_seconds += queued_count * step_s
        self.exited_count += newly_exited
    
    def compute(self) -> Metrics:
        total_stopped_s = self.stopped_vehicle_seconds
        mean_stopped = (total_stopped_s / self.scheduled_arrivals) if self.scheduled_arrivals > 0 else None
        mean_queue = total_stopped_s / self.duration_s if self.duration_s > 0 else 0.0
        return Metrics(
            mean_stopped_s=round(mean_stopped, 4) if mean_stopped is not None else None,
            mean_queue_vehicles=round(mean_queue, 4),
            exited_vehicles=self.exited_count,
        )
