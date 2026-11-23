"""Mamdani fuzzy inference controller for adaptive traffic signal control."""
from __future__ import annotations

from typing import Dict
from functools import lru_cache

import numpy as np

from backend.schemas.models import Direction
from backend.controllers.base import BaseSignalController

# ---------------------------------------------------------------------------
# Membership-function helpers
# ---------------------------------------------------------------------------

def _trapmf(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    """Trapezoidal membership function.

    Returns membership values in [0, 1] for each element of *x*.
    Parameters a <= b <= c <= d define the four corners.
    """
    result = np.zeros_like(x, dtype=np.float64)
    # Rising edge [a, b]
    if b != a:
        idx = (x >= a) & (x <= b)
        result[idx] = (x[idx] - a) / (b - a)

    # Plateau [b, c]
    idx = (x >= b) & (x <= c)
    result[idx] = 1.0

    # Falling edge [c, d]
    if d != c:
        idx = (x > c) & (x <= d)
        result[idx] = (d - x[idx]) / (d - c)

    # Clamp to [0, 1] for safety
    np.clip(result, 0.0, 1.0, out=result)
    return result


def _trimf(x: np.ndarray, a: float, b: float, c: float) -> np.ndarray:
    """Triangular membership function (special case of trapezoidal)."""
    return _trapmf(x, a, b, b, c)


# ---------------------------------------------------------------------------
# Fuzzy Inference System
# ---------------------------------------------------------------------------

class _FuzzyInferenceSystem:
    """Pure-NumPy Mamdani FIS for green-extension computation.

    Inputs
    ------
    q_active   : queue length on the current green approach   [0, 20]
    q_competing: maximum competing-approach queue length       [0, 20]
    w_max      : maximum competing-approach wait (seconds)     [0, 60]

    Output
    ------
    green_extension : additional green time in seconds         [0, 16]
    """

    _N_POINTS = 161  # resolution of output universe for centroid

    def __init__(self) -> None:
        # Output universe of discourse
        self._out_universe = np.linspace(0.0, 16.0, self._N_POINTS)

        # Pre-compute output membership curves (used for implication clipping)
        ou = self._out_universe
        self._out_mf = {
            "ZERO":   _trapmf(ou, 0, 0, 1, 3),
            "SHORT":  _trimf(ou, 2, 5, 8),
            "MEDIUM": _trimf(ou, 6, 9, 12),
            "LONG":   _trapmf(ou, 10, 13, 16, 16),
        }

        # 27-rule base: (q_active_label, q_competing_label, w_max_label) -> output_label
        self._rules = [
            # q_active LOW
            ("LOW", "LOW",  "SHORT", "SHORT"),
            ("LOW", "LOW",  "MOD",   "ZERO"),
            ("LOW", "LOW",  "LONG",  "ZERO"),
            ("LOW", "MED",  "SHORT", "ZERO"),
            ("LOW", "MED",  "MOD",   "ZERO"),
            ("LOW", "MED",  "LONG",  "ZERO"),
            ("LOW", "HIGH", "SHORT", "ZERO"),
            ("LOW", "HIGH", "MOD",   "ZERO"),
            ("LOW", "HIGH", "LONG",  "ZERO"),
            # q_active MED
            ("MED", "LOW",  "SHORT", "LONG"),
            ("MED", "LOW",  "MOD",   "MEDIUM"),
            ("MED", "LOW",  "LONG",  "ZERO"),
            ("MED", "MED",  "SHORT", "MEDIUM"),
            ("MED", "MED",  "MOD",   "SHORT"),
            ("MED", "MED",  "LONG",  "ZERO"),
            ("MED", "HIGH", "SHORT", "SHORT"),
            ("MED", "HIGH", "MOD",   "ZERO"),
            ("MED", "HIGH", "LONG",  "ZERO"),
            # q_active HIGH
            ("HIGH", "LOW",  "SHORT", "LONG"),
            ("HIGH", "LOW",  "MOD",   "LONG"),
            ("HIGH", "LOW",  "LONG",  "SHORT"),
            ("HIGH", "MED",  "SHORT", "LONG"),
            ("HIGH", "MED",  "MOD",   "MEDIUM"),
            ("HIGH", "MED",  "LONG",  "SHORT"),
            ("HIGH", "HIGH", "SHORT", "MEDIUM"),
            ("HIGH", "HIGH", "MOD",   "SHORT"),
            ("HIGH", "HIGH", "LONG",  "ZERO"),
        ]

    # -- fuzzification helpers -----------------------------------------------

    @staticmethod
    def _fuzzify_queue(value: float) -> Dict[str, float]:
        """Fuzzify a queue-length crisp value into {LOW, MED, HIGH} grades."""
        x = np.array([np.clip(value, 0, 20)], dtype=np.float64)
        return {
            "LOW":  float(_trapmf(x, 0, 0, 2, 5)[0]),
            "MED":  float(_trimf(x, 3, 7, 11)[0]),
            "HIGH": float(_trapmf(x, 9, 14, 20, 20)[0]),
        }

    @staticmethod
    def _fuzzify_wait(value: float) -> Dict[str, float]:
        """Fuzzify a wait-time crisp value into {SHORT, MOD, LONG} grades."""
        x = np.array([np.clip(value, 0, 60)], dtype=np.float64)
        return {
            "SHORT": float(_trapmf(x, 0, 0, 10, 20)[0]),
            "MOD":   float(_trimf(x, 15, 30, 45)[0]),
            "LONG":  float(_trapmf(x, 40, 50, 60, 60)[0]),
        }

    # -- inference -----------------------------------------------------------

    def evaluate(self, q_active: float, q_competing: float, w_max: float, activations=None) -> float:
        """Run the full Mamdani FIS and return a crisp green-extension value."""
        # 1. Fuzzify inputs
        qa_grades = self._fuzzify_queue(q_active)
        qc_grades = self._fuzzify_queue(q_competing)
        wm_grades = self._fuzzify_wait(w_max)

        return _infer(self._out_universe, self._out_mf, self._rules,
                      (qa_grades, qc_grades, wm_grades), activations)


def _infer(universe, output_sets, rules, inputs, activations=None) -> float:
    """Mamdani min conjunction, min implication, max aggregation and centroid."""
    aggregated = np.zeros_like(universe)
    for *antecedents, output in rules:
        strength = min(grades[label] for grades, label in zip(inputs, antecedents))
        if strength:
            if activations is not None:
                activations.append(dict(inputs=antecedents, output=output, strength=strength))
            np.maximum(aggregated, np.minimum(output_sets[output], strength), out=aggregated)
    area = np.trapezoid(aggregated, universe)
    return float(np.trapezoid(universe * aggregated, universe) / area) if area else 0.0


_PRIORITY_UNIVERSE = np.linspace(0, 100, 201)
_PRIORITY_SETS = {
    "VERY_LOW": _trapmf(_PRIORITY_UNIVERSE, 0, 0, 10, 25),
    "LOW": _trimf(_PRIORITY_UNIVERSE, 15, 30, 45),
    "MEDIUM": _trimf(_PRIORITY_UNIVERSE, 35, 50, 65),
    "HIGH": _trimf(_PRIORITY_UNIVERSE, 55, 72, 88),
    "CRITICAL": _trapmf(_PRIORITY_UNIVERSE, 78, 91, 100, 100),
}
_PRIORITY_RULES = (
    ("LOW", "SHORT", "VERY_LOW"), ("LOW", "MOD", "LOW"), ("LOW", "LONG", "HIGH"),
    ("MED", "SHORT", "LOW"), ("MED", "MOD", "MEDIUM"), ("MED", "LONG", "HIGH"),
    ("HIGH", "SHORT", "MEDIUM"), ("HIGH", "MOD", "HIGH"), ("HIGH", "LONG", "CRITICAL"),
)


@lru_cache(maxsize=4096)
def _priority(queue: int, wait: float) -> float:
    return _infer(_PRIORITY_UNIVERSE, _PRIORITY_SETS, _PRIORITY_RULES,
                  (_FuzzyInferenceSystem._fuzzify_queue(queue),
                   _FuzzyInferenceSystem._fuzzify_wait(wait)))


# ---------------------------------------------------------------------------
# Public controller
# ---------------------------------------------------------------------------

# Fixed priority order for tie-breaking
_DIRECTION_PRIORITY = [Direction.NORTH, Direction.SOUTH, Direction.EAST, Direction.WEST]


class MamdaniFuzzyController(BaseSignalController):
    """Adaptive traffic-signal controller backed by a Mamdani fuzzy inference system."""

    BASE_GREEN: float = 6.0   # seconds
    MAX_GREEN: float = 24.0   # seconds

    def __init__(self) -> None:
        self._fis = _FuzzyInferenceSystem()

    # -- green extension -----------------------------------------------------

    def evaluate_green_extension(
        self, q_active: float, q_competing: float, w_max: float
    ) -> float:
        """Return the recommended green extension in seconds [0, 16].

        Parameters
        ----------
        q_active   : queue on the current green approach      (clamped to [0, 20])
        q_competing: max competing-approach queue length       (clamped to [0, 20])
        w_max      : max competing-approach wait in seconds    (clamped to [0, 60])
        """
        return self._fis.evaluate(q_active, q_competing, w_max)

    # -- approach selection --------------------------------------------------

    @staticmethod
    def select_next_approach(
        queue_lengths: Dict[Direction, int],
        wait_times: Dict[Direction, float],
        current: Direction,
    ) -> Direction:
        """Rank non-current approaches by the centroid of their fuzzy priority."""
        return max(
            (d for d in _DIRECTION_PRIORITY if d != current),
            key=lambda d: _priority(min(queue_lengths.get(d, 0), 20),
                                    min(wait_times.get(d, 0.0), 60)),
        )

    def get_next_approach(self, queue_lengths, wait_times, current_approach) -> Direction:
        return self.select_next_approach(queue_lengths, wait_times, current_approach)

    def get_green_duration(self, approach, queue_lengths, wait_times) -> float:
        competing = [d for d in Direction if d != approach]
        extension = self.evaluate_green_extension(
            queue_lengths.get(approach, 0),
            max(queue_lengths.get(d, 0) for d in competing),
            max(wait_times.get(d, 0.0) for d in competing),
        )
        return min(self.BASE_GREEN + extension, self.MAX_GREEN)
