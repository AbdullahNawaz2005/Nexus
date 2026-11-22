# TRAFFIC.AI — Genuine Mamdani Fuzzy Adaptive Controller Specification

**Document Version:** 1.0.0  
**Target Audience:** AI/ML Engineers, Downstream Engineering Agent (Claude Opus 4.6)  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Framework:** Pure Python, NumPy (Vectorized inference, zero opaque black-box dependencies)  

---

## 1. Design Philosophy & Requirements

1. **Measurement-Driven Decisions:** The fuzzy controller operates strictly on real-time microscopic traffic measurements extracted from TraCI (queue lengths, arrival rates, waiting times), **never on predetermined scenario labels or static lookup tables**.
2. **Two-Stage Decision Architecture:**
   - **Stage 1 (Approach Selection):** Evaluates approach urgency to decide which approach receives green next, preventing starvation.
   - **Stage 2 (Green Allocation & Extension):** A classical Mamdani Fuzzy Inference System (FIS) computes the optimal green extension $\Delta G$ based on current approach pressure versus competing approach queues.
3. **Mamdani Inference Mathematics:**
   - Standard triangular and trapezoidal membership functions.
   - Fuzzy intersection (T-norm): $\min(\mu_A, \mu_B)$.
   - Implication operator: Mamdani Minimum $\mu_{\text{clipped}}(y) = \min(\mu_{\text{rule}}, \mu_{\text{consequent}}(y))$.
   - Aggregation operator (S-norm): Maximum $\mu_{\text{agg}}(y) = \max_k \mu_{\text{clipped}, k}(y)$.
   - Defuzzification: Centroid / Center of Gravity (COG).
4. **Safety Interlocking:** The fuzzy controller issues *advisory commands*. The `SignalSafetySupervisor` enforces minimum green ($6.0\text{s}$), maximum green ($24.0\text{s}$), yellow clearance ($3.0\text{s}$), and single-vehicle conflict zone reservation.

---

## 2. Input & Output Variables

### 2.1 Input Variables (Stage 2 FIS)

#### Input 1: Current Queue Length ($Q_{\text{active}}$)
- **Definition:** Number of stopped vehicles ($\text{speed} \le 0.1\text{ m/s}$) queued behind the stop line on the currently authorized approach.
- **Universe of Discourse:** $[0, 20]\text{ vehicles}$.
- **Linguistic Terms:** `LOW`, `MEDIUM`, `HIGH`.
- **Membership Function Parameters:**
  - `LOW` (Trapezoidal): $[0, 0, 2, 5]$
  - `MEDIUM` (Triangular): $[3, 7, 11]$
  - `HIGH` (Trapezoidal): $[9, 14, 20, 20]$

$$\mu_{\text{LOW}}(x) = \begin{cases} 1 & \text{if } x \le 2 \\ \frac{5 - x}{5 - 2} & \text{if } 2 < x \le 5 \\ 0 & \text{if } x > 5 \end{cases}$$

$$\mu_{\text{MED}}(x) = \begin{cases} \frac{x - 3}{7 - 3} & \text{if } 3 \le x \le 7 \\ \frac{11 - x}{11 - 7} & \text{if } 7 < x \le 11 \\ 0 & \text{otherwise} \end{cases}$$

$$\mu_{\text{HIGH}}(x) = \begin{cases} 0 & \text{if } x < 9 \\ \frac{x - 9}{14 - 9} & \text{if } 9 \le x \le 14 \\ 1 & \text{if } x > 14 \end{cases}$$

---

#### Input 2: Competing Queue Length ($Q_{\text{competing}}$)
- **Definition:** Maximum queue length among the other three unauthorized approaches:
  $$Q_{\text{competing}} = \max_{j \ne \text{active}} Q_j$$
- **Universe of Discourse:** $[0, 20]\text{ vehicles}$.
- **Linguistic Terms:** `LOW`, `MEDIUM`, `HIGH`.
- **Membership Function Parameters:**
  - `LOW` (Trapezoidal): $[0, 0, 2, 5]$
  - `MEDIUM` (Triangular): $[3, 7, 11]$
  - `HIGH` (Trapezoidal): $[9, 14, 20, 20]$

---

#### Input 3: Maximum Competing Wait Time ($W_{\text{max}}$)
- **Definition:** The longest continuous waiting time (in seconds) experienced by the leading vehicle at any unauthorized approach stop line:
  $$W_{\text{max}} = \max_{j \ne \text{active}} \max_{v \in \text{queue}_j} (\text{current\_time} - t_{\text{arrival}, v})$$
- **Universe of Discourse:** $[0, 60]\text{ seconds}$.
- **Linguistic Terms:** `SHORT`, `MODERATE`, `LONG`.
- **Membership Function Parameters:**
  - `SHORT` (Trapezoidal): $[0, 0, 10, 20]$
  - `MODERATE` (Triangular): $[15, 30, 45]$
  - `LONG` (Trapezoidal): $[40, 50, 60, 60]$

---

### 2.2 Output Variable

#### Output: Green Extension ($\Delta G$)
- **Definition:** Additional green duration granted to the current authorized approach beyond the base green duration.
- **Universe of Discourse:** $[0, 16]\text{ seconds}$.
- **Linguistic Terms:** `ZERO`, `SHORT`, `MEDIUM`, `LONG`.
- **Consequent Membership Function Parameters:**
  - `ZERO` (Trapezoidal): $[0, 0, 1, 3]$
  - `SHORT` (Triangular): $[2, 5, 8]$
  - `MEDIUM` (Triangular): $[6, 9, 12]$
  - `LONG` (Trapezoidal): $[10, 13, 16, 16]$

---

## 3. Complete 27-Rule Mamdani Rule Base

The rule base balances local clearance with network equity. If competing approaches experience long waiting times or high queues, green extension is curtailed immediately.

| Rule # | Active Queue ($Q_{\text{active}}$) | Competing Queue ($Q_{\text{competing}}$) | Max Competing Wait ($W_{\text{max}}$) | Green Extension ($\Delta G$) | Rule Rationale |
|---|---|---|---|---|---|
| **1** | LOW | LOW | SHORT | SHORT | Light traffic all around; small courtesy extension. |
| **2** | LOW | LOW | MODERATE | ZERO | Competing cars waiting; terminate green promptly. |
| **3** | LOW | LOW | LONG | ZERO | Competing cars starved; terminate immediately. |
| **4** | LOW | MEDIUM | SHORT | ZERO | Competing demand is higher; switch phase. |
| **5** | LOW | MEDIUM | MODERATE | ZERO | Clear competing priority; terminate green. |
| **6** | LOW | MEDIUM | LONG | ZERO | Critical competing backlog; terminate green. |
| **7** | LOW | HIGH | SHORT | ZERO | Heavy competing queue; terminate green. |
| **8** | LOW | HIGH | MODERATE | ZERO | Severe competing queue; terminate green. |
| **9** | LOW | HIGH | LONG | ZERO | Maximum emergency competing priority; terminate. |
| **10** | MEDIUM | LOW | SHORT | LONG | Moderate current traffic, no competing pressure; extend. |
| **11** | MEDIUM | LOW | MODERATE | MEDIUM | Moderate current traffic, moderate competing wait; moderate extension. |
| **12** | MEDIUM | LOW | LONG | ZERO | Competing wait high; yield green despite active queue. |
| **13** | MEDIUM | MEDIUM | SHORT | MEDIUM | Balanced queues; extend moderately. |
| **14** | MEDIUM | MEDIUM | MODERATE | SHORT | Balanced queues, rising wait; grant short extension. |
| **15** | MEDIUM | MEDIUM | LONG | ZERO | Starvation risk on competing leg; terminate. |
| **16** | MEDIUM | HIGH | SHORT | SHORT | Competing queue is heavier; brief clearance then switch. |
| **17** | MEDIUM | HIGH | MODERATE | ZERO | Competing queue heavy and waiting; terminate green. |
| **18** | MEDIUM | HIGH | LONG | ZERO | Terminate green immediately. |
| **19** | HIGH | LOW | SHORT | LONG | Heavy current traffic, no competition; maximum extension. |
| **20** | HIGH | LOW | MODERATE | LONG | Heavy current traffic, moderate competition; keep clearing. |
| **21** | HIGH | LOW | LONG | SHORT | Heavy traffic, but competing car starved; short extension then switch. |
| **22** | HIGH | MEDIUM | SHORT | LONG | Current traffic significantly higher; extend green. |
| **23** | HIGH | MEDIUM | MODERATE | MEDIUM | Balanced pressure; moderate extension. |
| **24** | HIGH | MEDIUM | LONG | SHORT | Long competing wait overrides queue dominance; short extension. |
| **25** | HIGH | HIGH | SHORT | MEDIUM | Both legs congested; share cycle evenly. |
| **26** | HIGH | HIGH | MODERATE | SHORT | High competing pressure; wrap up active phase. |
| **27** | HIGH | HIGH | LONG | ZERO | Starvation threshold reached; switch immediately. |

---

## 4. Mathematical Formulation of the NumPy Inference Engine

### 4.1 Fuzzification
Given crisp input vector $\mathbf{x} = (q_{\text{act}}, q_{\text{comp}}, w_{\text{max}})$, compute degrees of membership for each antecedent term:
$$\mu_{A_i}(x_1), \quad \mu_{B_i}(x_2), \quad \mu_{C_i}(x_3) \quad \text{for } i \in \{1, \dots, 27\}$$

### 4.2 Rule Firing Strength (T-Norm)
The firing strength of rule $i$ is calculated using the minimum operator:
$$\alpha_i = \min\left( \mu_{A_i}(q_{\text{act}}), \mu_{B_i}(q_{\text{comp}}), \mu_{C_i}(w_{\text{max}}) \right)$$

### 4.3 Implication (Mamdani Minimum)
Each rule shapes the consequent fuzzy set $D_i$ by clipping it at height $\alpha_i$:
$$\mu_{\text{clipped}, i}(y) = \min\left( \alpha_i, \mu_{D_i}(y) \right), \quad \forall y \in [0, 16]$$

### 4.4 Aggregation (S-Norm)
The aggregated output fuzzy set $\mu_{\text{agg}}(y)$ is the point-wise maximum across all 27 clipped consequents:
$$\mu_{\text{agg}}(y) = \max_{i=1}^{27} \mu_{\text{clipped}, i}(y), \quad \forall y \in [0, 16]$$

### 4.5 Defuzzification (Centroid Method)
Discretize the output domain $[0, 16]$ into $N = 160$ samples ($dy = 0.1\text{s}$):
$$y_j = 0.1 \times j, \quad j \in \{0, 1, \dots, 160\}$$
Compute the Center of Gravity (COG):
$$y^* = \frac{\sum_{j=0}^{160} y_j \cdot \mu_{\text{agg}}(y_j)}{\sum_{j=0}^{160} \mu_{\text{agg}}(y_j)}$$
*Edge Case:* If $\sum \mu_{\text{agg}}(y_j) = 0$ (no rules fired, or all $\alpha_i = 0$), $y^* = 0.0\text{s}$.

---

## 5. Stage 1: Approach Selection & Starvation Prevention

When the current phase terminates (after base green + fuzzy extension + amber + all-red clearance), the controller selects the next green approach using an **Urgency Metric** $U_k$:

$$U_k = Q_k + \beta \cdot W_{\text{wait}, k}$$
where:
- $Q_k$ is the queue length on approach $k$.
- $W_{\text{wait}, k}$ is the waiting time of the lead vehicle on approach $k$.
- $\beta = 0.25\text{ vehicles/second}$ (weights 4 seconds of waiting equally to 1 queued vehicle).

### Starvation Override Rule
If any approach $k$ experiences $W_{\text{wait}, k} \ge 45.0\text{ seconds}$, it **immediately preempts** all other approaches and is guaranteed the next green phase, regardless of queue lengths.

---

## 6. Complete Pure-Python Implementation Blueprint

```python
import numpy as np
from typing import Dict, Tuple

class MamdaniFuzzyController:
    def __init__(self):
        # Discretized output universe for defuzzification
        self.y_domain = np.linspace(0.0, 16.0, 161)  # 0.1s resolution

    @staticmethod
    def _trapmf(x: float, a: float, b: float, c: float, d: float) -> float:
        if x <= a or x >= d:
            return 0.0
        elif a < x < b:
            return (x - a) / (b - a)
        elif b <= x <= c:
            return 1.0
        elif c < x < d:
            return (d - x) / (d - c)
        return 0.0

    @staticmethod
    def _trimf(x: float, a: float, b: float, c: float) -> float:
        if x <= a or x >= c:
            return 0.0
        elif a < x <= b:
            return (x - a) / (b - a)
        elif b < x < c:
            return (c - x) / (c - b)
        return 0.0

    def evaluate_green_extension(
        self,
        q_active: float,
        q_competing: float,
        w_max: float
    ) -> float:
        """
        Executes Mamdani inference to return crisp green extension in seconds [0, 16].
        """
        # 1. Fuzzify Inputs
        mu_q_act = {
            "LOW": self._trapmf(q_active, 0, 0, 2, 5),
            "MED": self._trimf(q_active, 3, 7, 11),
            "HIGH": self._trapmf(q_active, 9, 14, 20, 20),
        }
        mu_q_comp = {
            "LOW": self._trapmf(q_competing, 0, 0, 2, 5),
            "MED": self._trimf(q_competing, 3, 7, 11),
            "HIGH": self._trapmf(q_competing, 9, 14, 20, 20),
        }
        mu_w_comp = {
            "SHORT": self._trapmf(w_max, 0, 0, 10, 20),
            "MOD": self._trimf(w_max, 15, 30, 45),
            "LONG": self._trapmf(w_max, 40, 50, 60, 60),
        }

        # 2. Output Fuzzy Sets on Domain
        out_zero = np.array([self._trapmf(y, 0, 0, 1, 3) for y in self.y_domain])
        out_short = np.array([self._trimf(y, 2, 5, 8) for y in self.y_domain])
        out_med = np.array([self._trimf(y, 6, 9, 12) for y in self.y_domain])
        out_long = np.array([self._trapmf(y, 10, 13, 16, 16) for y in self.y_domain])

        consequent_map = {
            "ZERO": out_zero,
            "SHORT": out_short,
            "MEDIUM": out_med,
            "LONG": out_long,
        }

        # 3. Rule Base & Implication
        # (q_act, q_comp, w_max, consequent)
        rules = [
            ("LOW", "LOW", "SHORT", "SHORT"),
            ("LOW", "LOW", "MOD", "ZERO"),
            ("LOW", "LOW", "LONG", "ZERO"),
            ("LOW", "MED", "SHORT", "ZERO"),
            ("LOW", "MED", "MOD", "ZERO"),
            ("LOW", "MED", "LONG", "ZERO"),
            ("LOW", "HIGH", "SHORT", "ZERO"),
            ("LOW", "HIGH", "MOD", "ZERO"),
            ("LOW", "HIGH", "LONG", "ZERO"),
            ("MED", "LOW", "SHORT", "LONG"),
            ("MED", "LOW", "MOD", "MEDIUM"),
            ("MED", "LOW", "LONG", "ZERO"),
            ("MED", "MED", "SHORT", "MEDIUM"),
            ("MED", "MED", "MOD", "SHORT"),
            ("MED", "MED", "LONG", "ZERO"),
            ("MED", "HIGH", "SHORT", "SHORT"),
            ("MED", "HIGH", "MOD", "ZERO"),
            ("MED", "HIGH", "LONG", "ZERO"),
            ("HIGH", "LOW", "SHORT", "LONG"),
            ("HIGH", "LOW", "MOD", "LONG"),
            ("HIGH", "LOW", "LONG", "SHORT"),
            ("HIGH", "MED", "SHORT", "LONG"),
            ("HIGH", "MED", "MOD", "MEDIUM"),
            ("HIGH", "MED", "LONG", "SHORT"),
            ("HIGH", "HIGH", "SHORT", "MEDIUM"),
            ("HIGH", "HIGH", "MOD", "SHORT"),
            ("HIGH", "HIGH", "LONG", "ZERO"),
        ]

        # 4. Aggregation (Max of Min)
        aggregated = np.zeros_like(self.y_domain)
        for act, comp, w, cons in rules:
            weight = min(mu_q_act[act], mu_q_comp[comp], mu_w_comp[w])
            if weight > 0:
                clipped = np.minimum(weight, consequent_map[cons])
                aggregated = np.maximum(aggregated, clipped)

        # 5. Centroid Defuzzification
        sum_weights = np.sum(aggregated)
        if sum_weights < 1e-9:
            return 0.0
        cog = np.sum(self.y_domain * aggregated) / sum_weights
        return float(round(cog, 2))
```
