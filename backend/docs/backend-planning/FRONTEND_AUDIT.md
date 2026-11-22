# TRAFFIC.AI — Frontend Architecture and Behavior Audit

**Document Version:** 1.0.0  
**Target Audience:** Lead Backend Architect, Downstream Engineering Agent (Claude Opus 4.6)  
**Author:** Antigravity (Lead Software Architect)  
**Date:** 2026-11-22  
**Repository Path:** `Ai Project/`  

---

## 1. Executive Summary & Audit Scope

This document provides a comprehensive, ground-truth audit of the existing **TRAFFIC.AI** frontend repository located in `Ai Project/`. The analysis is derived exclusively from source code inspection, AST verification, and runtime test execution.

TRAFFIC.AI is a university AI engineering project presenting an interactive traffic analysis and signal controller comparison platform. The frontend is built using **React 19**, **TypeScript 5.8**, **Vite 7.1**, and **Tailwind CSS 4.1**. Currently, the frontend operates completely in-memory using deterministic demonstration traces (`src/demo.ts`), while retaining a fully defined wire contract (`src/api/contracts.ts`, `docs/api-schemas.json`) and an uninstantiated fetch client (`src/api/client.ts`) designed for future FastAPI integration.

### Core Architectural Invariants
1. **Four Inbound Approaches:** North (0), South (1), East (2), West (3) around a single four-way right-hand traffic junction.
2. **Strict Conflict Zone Reservation:** Exactly **one vehicle** may occupy the shared intersection conflict zone at any instant.
3. **Serialized Approach Authorization:** Exactly **one inbound approach** receives a green signal at a time; transitions require a 3.0s amber phase followed by an all-red clearance phase of $\ge 2.0\text{s}$ which persists until the conflict zone is completely vacated.
4. **Matched Replay & Comparative Fairness:** Both Fixed-Time and Adaptive controllers are benchmarked against identical scheduled arrivals and turn sequences across a fixed 120.0-second window sampled at 10 Hz (1,201 frames).

---

## 2. Repository File Structure & Dependencies

### 2.1 File Tree
```
Ai Project/
├── .gitignore
├── index.html                           # HTML entry point (title: "TRAFFIC.AI")
├── package.json                         # Dependencies and npm scripts
├── package-lock.json                    # Dependency lockfile
├── tsconfig.json                        # TypeScript compiler options (ES2022, bundler)
├── vite.config.js                       # Vite build configuration with Tailwind plugin
├── README.md                            # High-level overview and run instructions
├── TRAFFIC_AI_CODEX_FRONTEND_BRIEF.md   # Initial design engineering specification
├── TRAFFIC_AI_CODEX_REDESIGN.md         # Mandatory simulation overhaul requirements
├── docs/
│   ├── API_CONTRACT.md                  # Proposed v1 HTTP/JSON API specification
│   ├── api-schemas.json                 # JSON Schema (Draft 2020-12) wire models
│   └── backend-planning/                # Backend architecture & handoff specifications
├── src/
│   ├── main.tsx                         # State root, navigation, 4 route views (795 lines)
│   ├── Junction.tsx                     # SVG intersection visualizer & interpolator (174 lines)
│   ├── demo.ts                          # Deterministic simulation & replay engine (153 lines)
│   ├── routes.ts                        # Geometry, turn paths, and pose mathematics (36 lines)
│   ├── style.css                        # Charcoal/olive design system & CSS animations (742 lines)
│   └── api/
│       ├── contracts.ts                 # Zod v4 schemas for API v1 wire payloads (50 lines)
│       └── client.ts                    # Typed fetch client with AbortSignal support (27 lines)
├── tests/
│   ├── api.test.mjs                     # Node.js test suite for API client contract (17 lines)
│   └── trace.test.mjs                   # Invariant test suite for simulation dynamics (116 lines)
└── qa/                                  # Responsive browser QA captures
```

### 2.2 Dependency Audit (`package.json`)
```json
{
  "dependencies": {
    "lucide-react": "^1.77.0",
    "react": "^19.1.0",
    "react-dom": "^19.1.0",
    "zod": "^4.6.7"
  },
  "devDependencies": {
    "@tailwindcss/vite": "^4.1.0",
    "@types/react": "^19.1.0",
    "@types/react-dom": "^19.1.0",
    "tailwindcss": "^4.1.0",
    "typescript": "^5.8.0",
    "vite": "^7.1.0"
  }
}
```

### 2.3 Verification Scripts
- `npm run dev`: Boots the local Vite development server.
- `npm run typecheck`: Runs `tsc --noEmit` (passes with 0 errors).
- `npm run build`: Runs `tsc && vite build` (produces clean production bundle in `dist/`).
- `npm test`: Runs `node --experimental-strip-types --test tests/*.test.mjs` (14 passing tests, 0 failures).

---

## 3. UI Views & State Management (`src/main.tsx`)

Navigation is driven by URL hash fragments: `#/dashboard`, `#/analysis`, `#/simulation`, and `#/results`. Session state is maintained in React component state at the root of `App()`:

```typescript
// src/main.tsx: lines 80-98
const [page, P] = useState(route),
      [done, D] = useState(false),
      [sample, S] = useState(false),
      [source, U] = useState("Balanced Traffic"),
      [d, G] = useState<Demand>(presets["Balanced Traffic"]),
      [analysisDemand, AD] = useState<Demand>(sampleDemand),
      [ctrl, C] = useState(0),
      [time, T] = useState(0),
      [playing, B] = useState(false),
      [speed, V] = useState(1),
      [result, R] = useState(false),
      [progress, Q] = useState(-1),
      [cancelled, K] = useState(false),
      [file, F] = useState<File | null>(null),
      [err, E] = useState(""),
      [meta, M] = useState(""),
      [url, URLstate] = useState(""),
      [windowSize, W] = useState("1"),
      [drag, Drag] = useState(false);
```

### 3.1 Route Breakdown

#### 1. Dashboard (`#/dashboard`)
- **Purpose:** Central operational overview.
- **Components:**
  - Hero project card rendering a live thumbnail of the intersection (`<Junction frame={frame} poster />`).
  - Approach demand distribution chart (`Traffic by direction`, horizontal progress bars in veh/h).
  - Readiness status checklist: Video file attachment, Sample analysis status, Simulation playback clock, and Comparison availability.
  - "New Analysis" primary button linking to `#/analysis`.
  - "Load sample project" shortcut (initializes Balanced Traffic, resets clock, marks sample available).

#### 2. Video Analysis (`#/analysis`)
- **Purpose:** Footage upload, local decoding verification, and synthetic volume inspection.
- **Workflow:**
  1. *Video Drag & Drop / File Input:* Accepts `video/*`, `.mov`, `.webm`, `.mp4`. Enforces non-empty file size. Uses `URL.createObjectURL(file)` to render an HTML5 `<video controls />` element and display decoded metadata (resolution, duration, file size).
  2. *Sample Analysis Execution:* Triggered via "Start sample analysis". Simulates processing progress from 0% to 100% in 180 ms increments via `setTimeout` steps. Provides an immediate "Cancel" button.
  3. *Analysis Results:* When complete, renders a bar chart of synthetic north-approach counts (`counts = [4, 6, 5, 8, 7, 9, 5, 4, 6, 8]`, total 54 vehicles over 10 minutes = 324 veh/h). Allows toggling interval between 1 minute and 2 minutes.
  4. *Demand Transfer:* Since camera only captures the north leg, user manually inputs South, East, and West demands via `<DemandFields />`.
  5. *Action:* "Continue to Simulation" pushes `analysisDemand` to simulation state and navigates to `#/simulation`.

#### 3. Simulation (`#/simulation`)
- **Purpose:** Interactive top-down visualization and telemetry monitor of the 4-way intersection.
- **Components:**
  - Centerpiece `<Junction />` canvas (viewBox 300x300 SVG) rendering road geometry, stop lines, pedestrian crossings, signal heads, active reservation trail, and vehicle sprites.
  - Signal status strip indicating real-time light state (`red`, `amber`, `green`) for North, South, East, and West.
  - Playback toolbar: Play/Pause/Resume/Replay toggle, Restart button (`<RotateCcw />`), Speed selector (`1x`, `2x`, `4x`), and Time display (`mm:ss / 02:00`).
  - Scrubber: Range input spanning `0` to `120` seconds with `step="0.1"`.
  - Live Telemetry Grid:
    - *Signal phase:* "North green", "South amber", "All red", etc.
    - *Remaining:* Remaining phase time in seconds.
    - *Queued:* Instantaneous count of stopped vehicles behind stop lines.
    - *Maneuver:* Active maneuver of vehicle owning conflict zone ("straight", "left", "right", or "Clear").
    - *Departures:* Total vehicles that cleared exit threshold.
    - *Total wait:* Cumulative stopped vehicle-seconds.
  - Configuration Drawer:
    - Traffic source dropdown ("Balanced Traffic", "North–South Heavy", "East–West Heavy", "Sample analysis", "Custom").
    - Directional demand inputs (0–1200 veh/h).
    - Signal controller selector: `Fixed-Time` (index 0) vs `Mamdani Fuzzy Adaptive` (index 1).
    - "Compare controllers" button: Enabled only when current demand matches one of the 3 predefined presets (`fixture = matched(d)`).

#### 4. Results (`#/results`)
- **Purpose:** Side-by-side engineering evaluation between Fixed-Time and Mamdani Fuzzy Adaptive controllers.
- **Components:**
  - Preset identifier header (e.g., "Balanced Traffic — 2 minutes · Same traffic · Sample timing plans").
  - Comparison table with columns: `Metric`, `Fixed-Time`, `Fuzzy Adaptive`, `Difference`.
  - Metrics evaluated:
    1. *Average delay (s/arrival):* $\text{Total Stopped Vehicle Seconds} / \text{Scheduled Arrivals}$.
    2. *Average queue (vehicles):* $\text{Total Stopped Vehicle Seconds} / \text{Duration (120s)}$.
    3. *Throughput (vehicles/run):* Completed departures.
  - Performance delta styling:
    - For Delay and Queue: negative delta is colored and badged as "Improved", positive as "Regressed".
    - For Throughput: positive delta is "Improved", negative as "Regressed".
    - Absolute difference $< 0.0001$ evaluates as "Tie".
  - Horizontal bar chart comparing Average Delay.

---

## 4. Traffic Demand Model & Directional Presets

All traffic demand values are expressed in **vehicles per hour (veh/h)** per approach.

### 4.1 Presets (`src/demo.ts: lines 3-7`)
```typescript
export type Demand = [number, number, number, number]; // [North, South, East, West]

export const presets: Record<string, Demand> = {
  "Balanced Traffic":  [300, 300, 300, 300],
  "North–South Heavy": [600, 540, 180, 180],
  "East–West Heavy":   [180, 180, 540, 600],
};
```

### 4.2 Constraints & Ranges
- Minimum demand per approach: `0 veh/h`
- Maximum demand per approach in UI: `1200 veh/h`
- Step / Type: Nonnegative integers.
- Matched preset validation:
  ```typescript
  export function matched(d: Demand) {
    return Object.keys(presets).find((k) =>
      presets[k].every((v, i) => v === d[i])
    );
  }
  ```
  *Crucial Rule:* In the existing frontend, the "Compare controllers" button is strictly disabled (`disabled={!fixture}`) if `d` does not exactly match one of the 3 presets. Custom demands allow playback in Simulation but block the Results view. The backend architecture must lift this restriction or provide matched comparison generation for any valid demand vector.

---

## 5. Signal Controllers & In-Memory Timing Logic

The demo engine (`src/demo.ts`) implements two synthetic timing behaviors over a 120-second run:

### 5.1 Controller Definitions
1. **Fixed-Time:**
   - Approach sequence: North $\to$ South $\to$ East $\to$ West (cyclic).
   - Fixed green time: $G = 12\text{s}$ for every approach, regardless of traffic demand.
   - Fixed amber time: $Y = 3\text{s}$.
   - All-red clearance: $R \ge 2\text{s}$, extended dynamically if a vehicle is still clearing the conflict zone.
2. **Mamdani Fuzzy Adaptive (Demo Approximation):**
   - *Note:* In the frontend demo, this does **NOT** run actual fuzzy inference.
   - It computes the mean demand across the 4 approaches: $\bar{D} = \frac{1}{4}\sum_{i=0}^3 D_i$.
   - Pre-assigns green duration based on approach demand relative to mean:
     $$G_i = \begin{cases} 16\text{s} & \text{if } D_i > \bar{D} \\ 8\text{s} & \text{if } D_i < \bar{D} \\ 12\text{s} & \text{if } D_i = \bar{D} \end{cases}$$
   - Same amber ($3\text{s}$) and all-red ($\ge 2\text{s}$) transitions.

---

## 6. Vehicle Dynamics, Geometry & Conflict-Zone Reservation

The geometry and kinematics in `src/routes.ts` and `src/demo.ts` enforce the project's strict safety policy.

### 6.1 Geometric Constants (`src/routes.ts`)
- Coordinate system: SVG canvas of $300 \times 300$ units. Center of intersection is at $(150, 150)$.
- Approach Bearings:
  - North: $0^\circ$ (enters from $y=0$, moving south $+y$)
  - South: $180^\circ$ (enters from $y=300$, moving north $-y$)
  - East: $90^\circ$ (enters from $x=300$, moving west $-x$)
  - West: $270^\circ$ (enters from $x=0$, moving east $+x$)
- Stop Line Position: `stop = 102`
- Minimum Inter-Vehicle Spacing: `spacing = 14`
- Conflict Zone Entry: `start = 119`
- Turn Radii: Right Turn = 15 units; Left Turn = 47 units; Straight = 62 units (width of junction box).
- Zone Clear Boundaries:
  - Straight: `endOfZone = 119 + 62 + 14 = 195`
  - Right Turn: `endOfZone = 119 + (15 * pi / 2) + 14 ≈ 156.56`
  - Left Turn: `endOfZone = 119 + (47 * pi / 2) + 14 ≈ 206.83`
- Exit Distance (removal threshold): `exitDistance = endOfZone + 114`

### 6.2 Trajectory Computation (`pose()`)
Vehicle position along its path is parameterized by `distance`. For distance past `start` (119), turning vehicles follow circular arc kinematics:
$$\theta = \min\left(\frac{\pi}{2}, \frac{\text{distance} - \text{start}}{R}\right)$$
$$x_{\text{local}} = 134 - \text{sign} \cdot \left(R (1 - \cos\theta) + \max(0, (\text{distance} - \text{start}) - R\frac{\pi}{2})\right)$$
$$y_{\text{local}} = 119 + R \sin\theta$$
$$\text{angle}_{\text{local}} = \text{sign} \cdot \frac{\theta \cdot 180^\circ}{\pi}$$
The local coordinates are then rotated around the junction center $(150, 150)$ by `bearings[lane]`.

### 6.3 Vehicle Intent Sequence & Arrival Generator
Arrivals are deterministic functions of simulation tick ($t \in [0, 1200]$ at 10 Hz):
$$\text{Arrival condition for lane } i: \quad \text{tick} \times D_i \ge \text{sequence}_i \times 36000$$
Each arriving vehicle is assigned a turning intention from a cyclical 6-element sequence offset by lane:
$$\text{intent} = [\text{"straight"}, \text{"right"}, \text{"left"}, \text{"straight"}, \text{"left"}, \text{"right"}]$$
$$\text{turn} = \text{intent}[(\text{sequence}_i + i) \pmod 6]$$

### 6.4 Single-Vehicle Conflict Zone Reservation Invariant
In `src/demo.ts: lines 107-124`:
1. A vehicle at the stop line (`pos <= stop`) may only advance past `stop` if:
   - Its approach is authorized (`authorized === lane`, meaning signal is green).
   - The conflict zone is unreserved (`owner === null`).
2. When the vehicle crosses `pos > stop`, it immediately claims ownership: `owner = car.id`.
3. While `owner !== null`, **all other vehicles** (even on the same green approach!) are clamped to `limit = Math.min(limit, stop)`.
4. The reservation is released only when the vehicle's state becomes `"exiting"` (`pos > endOfZone(car.turn)`):
   ```typescript
   if (cars.some((c) => c.id === owner && c.state === "exiting")) {
     owner = null;
   }
   ```
5. On signal phase change from Amber to Green for the next approach, if `owner !== null`, the all-red phase holds indefinitely until the conflict zone is released.

---

## 7. Simulation Metrics & Mathematics

Metrics collected over the 120-second run:

| Metric | Formulation | Units | Meaning |
|---|---|---|---|
| **Mean Stopped Time** (`mean_stopped_s`) | $\frac{\sum \text{queue\_ticks} \times 0.1}{\max(1, \text{arrivals})}$ | seconds/arrival | Average time each scheduled vehicle spent stationary behind the stop line. |
| **Mean Queue Length** (`mean_queue_vehicles`) | $\frac{\sum \text{queue\_ticks} \times 0.1}{\text{duration\_s}}$ | vehicles | Time-averaged number of stopped vehicles across the simulation. |
| **Throughput** (`exited_vehicles`) | Count of vehicles with $\text{pos} \ge \text{exitDistance}$ | vehicles/run | Total distinct vehicles successfully completing their route and exiting. |

A vehicle is considered `queued` if and only if `pos <= stop` and its forward progression during the current tick is 0 (`before === car.pos`).

---

## 8. Demonstration vs. Real Backend Readiness

| Feature / Subsystem | Current Frontend Status | Backend Integration Readiness |
|---|---|---|
| **Route Views & UI** | 100% complete, fully responsive, passes build/types | Ready. Needs state wiring to consume backend status/metrics. |
| **Video File Input & Preview** | Real browser video playback and metadata extraction | Ready to submit file as `multipart/form-data` to `POST /analysis-jobs`. |
| **Video Analysis** | Mock simulated timer (`progress` 0–100%) + fixed sample | Contract defined. Backend can run async analysis job. |
| **Traffic Demand Inputs** | User input or preset selection | Ready to serialize directly into `SimulationRequest.demand`. |
| **Simulation Visualization** | Driven by in-memory `demo.trace()` generator | Ready for `ReplayService` adapter to consume `/simulations/{id}/replay`. |
| **Comparison Table** | Compares in-memory traces for presets | Ready to send `POST /comparisons` with run IDs. |
| **API Client (`client.ts`)** | Fully implemented with Zod validation and AbortController | Not yet instantiated in `main.tsx`. Ready to plug in via `createTrafficApi()`. |
| **Wire Contracts (`contracts.ts`)** | Fully specified Zod schemas for all 8 endpoints | Canonical contract. Backend Pydantic models must match exactly. |
