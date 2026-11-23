"""Approach presence and service history for the opt-in fair selector."""

from dataclasses import dataclass
from math import isfinite
import os

from backend.controllers.fuzzy import _priority
from backend.schemas.models import Direction


@dataclass
class Episode:
    start: float | None = None
    last_service: float | None = None
    admissions: int = 0

    def ages(self, now):
        if self.start is None:
            return 0.0, 0.0
        origin = self.start if self.last_service is None else self.last_service
        return round(now - origin, 9), round(now - self.start, 9)


class FairSelection:
    def __init__(self, threshold=45.0):
        if threshold is not None and (not isfinite(threshold) or threshold <= 0):
            raise ValueError("Fair service threshold must be positive and finite")
        self.threshold = threshold
        self.episodes = {d: Episode() for d in Direction}

    @classmethod
    def configured(cls):
        value = os.environ.get("TRAFFIC_FAIR_WAIT_S", "45")
        return cls(None if value == "off" else float(value))

    def observe(self, now, inbound):
        for d, episode in self.episodes.items():
            if d in inbound and episode.start is None:
                episode.start = now
            elif d not in inbound and episode.start is not None:
                self.episodes[d] = Episode()

    def admitted(self, now, direction):
        episode = self.episodes[direction]
        episode.last_service = now
        episode.admissions += 1

    def choose(self, now, current, queues, waits, *, explain=True):
        candidates = [d for d in Direction if d != current]
        scores = {
            d: _priority(min(queues[d], 20), min(waits[d], 60)) for d in candidates
        }
        ties = [d for d in candidates if scores[d] == max(scores.values())]
        ages = {d: episode.ages(now) for d, episode in self.episodes.items()}
        overdue = [
            d
            for d in candidates
            if self.threshold is not None
            and self.episodes[d].start is not None
            and ages[d][0] >= self.threshold
        ]
        order = list(Direction)
        rotated = order[order.index(current) + 1 :] + order[: order.index(current)]

        def resolve(pool):
            present = [d for d in pool if self.episodes[d].start is not None]
            if not present:
                return pool[0], "deterministic_fallback"
            oldest = max(ages[d] for d in present)
            finalists = [d for d in present if ages[d] == oldest]
            if len(finalists) == 1:
                return finalists[0], "fairness_tie"
            return next(d for d in rotated if d in finalists), "rotating_tie"

        ordinary, reason = resolve(ties)
        if len(ties) == 1:
            reason = "fuzzy_priority"
        selected = ordinary
        if overdue:
            selected, overdue_resolution = resolve(overdue)
        if not explain:
            return selected, None
        return selected, dict(
            scores=scores,
            candidates=candidates,
            fuzzy_ties=ties,
            overdue=overdue,
            threshold_s=self.threshold,
            ordinary_winner=ordinary,
            reason=("overdue_override" if selected != ordinary else "overdue_priority")
            if overdue
            else reason,
            ordinary_resolution=reason,
            guard_resolution=overdue_resolution if overdue else None,
            guard_changed_winner=selected != ordinary,
            history={
                d: dict(
                    start=e.start,
                    last_service=e.last_service,
                    service_age_s=ages[d][0],
                    episode_age_s=ages[d][1],
                    admissions=e.admissions,
                )
                for d, e in self.episodes.items()
            },
        )
