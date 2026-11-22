# TRAFFIC.AI | Mandatory Design and Simulation Overhaul

You are working in the existing TRAFFIC.AI React + TypeScript + Vite + Tailwind repository. The first implementation works technically, but the user rejects its visual design, information architecture, and simplistic intersection behavior. This is an implementation task, NOT an advisory review. Implement improvements in the existing codebase, keep the four routes Dashboard, Video Analysis, Simulation, Results, and preserve functioning workflows, tests, and data-provenance honesty. Do not simply produce a plan. Do not replace working logic with a decorative mockup.

## 1. Required design-skill discovery and application

BEFORE writing code, locate and actually READ the installed **Emil Kowalski Design Engineering** skill/instructions (`emil-design-eng`) in the available Codex/project/global skill directories. Also read the relevant installed Creative Frontend Director and Frontend App Builder instructions. Follow the Emil design-engineering guidance for interaction quality, animation design, spring/easing choices, interface polish, tactile states, accessibility, and reduced-motion behavior. Where installed skills conflict with this brief, this product-specific brief defines scope and requirements; use the skills to elevate execution. In your completion report identify which skill files you read and give concrete examples of principles applied. Do not merely claim a skill was used. Do not run unaudited Impeccable launchers, download executables, enable untrusted hooks, or install Taste. Inspect the existing repository and its QA screenshots before changing anything.

## 2. Art direction: make it feel designed, not generated

Create a deliberately crafted, premium technical application with a **charcoal black, white, and subtle olive** palette. Current near-black/green-on-green is gloomy and muddy. Use distinguishable layers: charcoal application canvas, slightly brighter charcoal surfaces, clear neutral borders, crisp near-white primary text, muted gray secondary text; olive ONLY for selected navigation, primary actions, active control states, and occasional data emphasis. Keep traffic signal red/amber/green semantically accurate where required. Audit text contrast and remove yellowish/off-white tint from primary text. Use editorial typography, thoughtful density, sharp hierarchy, refined spacing and alignment. Avoid over-large empty zones, generically stacked panels, gradients, glassmorphism, excessive shadows, gimmicky illustrations, and repetitive boilerplate copy. This should feel like a polished specialist traffic-engineering instrument, not a startup AI template. Respect visual clarity across 320, 390, 768, 1024, and 1440 px.

## 3. Remove redundant and demo-sounding interface chrome

- Remove **"Local session"** from the top-right header unless replaced by genuinely useful contextual information (e.g. current scenario and simulation state); do not add another decorative status badge.
- Remove **"Frontend demonstration"** from the bottom-left sidebar and reclaim the space cleanly. The app may still explicitly label synthetic sample data where results are presented: honesty is mandatory, but not an always-visible apologetic footer.
- Sidebar already contains Dashboard, Video Analysis, Simulation, Results. **Do not repeat these links as a large Workflow list on Dashboard.** Replace with an actionable current-project status/next step if meaningful, otherwise eliminate the redundant area.
- **Session overview and Recent activity currently repeat information.** Re-architect Dashboard to show genuinely different, useful information: active scenario and demand summary, selected controller, readiness of video/simulation/comparison, and one clear next action. If an event history is retained, include only distinctive, high-signal events; consolidate duplicate play/replay entries, avoid five repeated log rows. If there is no meaningful data, use a compact, intentional empty state.
- Never fabricate a recent session, an analysis, a calculation, or a video result. Preserve honest demo-data provenance in relevant workflows.

## 4. High-quality, purposeful motion across the entire app

The current animation quality is below requirements. Implement noticeable but controlled product motion inspired by Apple's interaction philosophy and the relevant Emil guidance: cohesive route transitions, subtle entrance choreography, responsive button press/hover/focus feedback, tab/selection indicator movement, smooth expanding panels, polished sliders/scrubbers and play-pause transitions, and contextual loading/completion/error states. Prefer transform/opacity animations with natural carefully tuned easing; avoid random bounces and gratuitous moving backgrounds. The information hierarchy must remain legible throughout animation. Do not animate expensive layout properties unnecessarily. `prefers-reduced-motion` must meaningfully reduce or disable nonessential motion and preserve functional state. Ensure animation works on the actual running site, not only in CSS definitions. Do not add motion just for a screenshot: inspect and interact in the browser.

## 5. Simulation: mandatory rewrite of road-user behavior

The current intersection shows simplistic straight-through vehicles and often allows North+South or East+West simultaneously. The requested simulation model is **strictly serialized at the intersection conflict zone**:

- At any instant, allow **at most ONE vehicle in the shared intersection conflict zone**, regardless of approach or maneuver. Keep others queued behind stop lines. This is an explicit project-specific demonstration rule, not a statement about how all real intersections operate.
- Signal authorization must be unambiguous. Only ONE inbound approach (N/S/E/W) is authorized at a time, and a vehicle must not enter the conflict zone until it has authorization AND that zone is clear. Vehicle flow may proceed sequentially from the authorized approach, but never overlap in the shared conflict zone.
- Add **straight, left-turn, and right-turn** movements. Cars must actually follow continuous, smooth, lane-aligned paths through the junction, turn into the correct outbound leg/lane, and exit the viewport. Use proper path geometry (curved turn trajectories, not rotating a sprite abruptly). Follow a documented right-hand-driving lane convention, unless the codebase deliberately uses a different convention and documents it. Mark turn intent subtly if useful.
- Assign deterministic turn intentions/arrival streams to generated cars. Drive movement by simulation time, not nondeterministic frame timing. Respect signal phases, yellow/all-red clearance, queues, safe spacing, stopping, turning, and departure. Do not teleport, overlap, jump stop lines on red, or let arrivals pass through queues.
- Use explicit vehicle states, e.g. approaching, queued, authorized, traversing, exiting, completed; model entry permission, exclusive conflict-zone occupancy, clearance transitions, and per-approach queue behavior clearly. On phase transition, ensure the current vehicle exits safely before switching authorization. Keep a consistent definition of what counts as queue, delay, and throughput.
- Update the fixed-time and "Mamdani Fuzzy Adaptive" **demo** traces to use the SAME safe movement rules. The UI must never imply an actual trained YOLO/ByteTrack model, actual Mamdani inference, or SUMO/TraCI execution where absent. If existing controller traces are predetermined synthetic approximations, label them as such in context, including comparison results. Do not invent scientifically valid real-world performance conclusions.
- Preserve user-controlled demand presets, custom directions, signal controller switch, play/pause/restart/speed, and comparison workflow. For custom demand, either support scientifically coherent matched comparisons or clearly communicate why comparison is preset-only; no deceptive disabled controls.
- Show meaningful live phase, authorized approach, active maneuver, queue/delay/throughput when available, elapsed time, and playback progress, without crowding the visualization. Make the intersection large enough to be the product centerpiece. Ensure responsive layout maintains the intersection's geometry.
- Important: cars travelling in opposing directions concurrently may be valid in normal engineering; DO NOT reintroduce it here, because the requested demo explicitly requires a single-vehicle conflict-zone model.

## 6. Page-by-page refinement

**Dashboard:** replace duplicate navigation and activity clutter with a concise actual project overview. Hero should communicate the four-way junction, selected scenario, and a meaningful action. Use only real session state. Balance visual richness with restraint.

**Video Analysis:** improve upload composition and local preview. Maintain real file selection, playback, file validation, remove/reset, decode feedback. Distinguish user's preview footage from the separate synthetic north-approach sample. Clearly label what Start Analysis does in demo mode. Improve loading, empty, completion, and error transitions. No invented footage-derived measurements.

**Simulation:** redesign as the main experience with a premium large junction canvas, credible roads/cars/lanes, clear signal legend, ergonomic controls, polished playback movement, directional turn paths, and explanatory demo model note in appropriate context. Visual clarity over decoration.

**Results:** inspect and refine the **populated comparison state**, not just the empty screenshot. Present comparable fixed-time vs adaptive values with readable units, meaningful chart(s), consistent samples, and correctly computed difference signs, including zero/negative differences. Label simulation/demo provenance locally. Improve empty state too, without vast dead space.

## 7. Engineering and verification obligations

Keep reusable typed components and clean separation between replay model and rendering. Avoid new dependencies unless genuinely needed; use installed tools where appropriate. Add/extend deterministic automated tests that PROVE:

1. Never more than one vehicle occupies the intersection conflict zone.
2. No vehicle enters on an unauthorized approach or during prohibited clearance.
3. Straight, left, and right routes follow the intended inbound/outbound legs and terminate correctly.
4. Queued vehicles respect spacing and stop lines.
5. Playback is repeatable across speed, pause/resume, restart and frame rates.
6. Zero demand works, and changing controller cannot bypass safety constraints.
7. Comparison data remains matched, honest, and internally consistent.

Verify existing tests continue passing. Run `npm run build`, available test commands, and type checks. Inspect every page on the live site with Playwright/Chrome DevTools MCP, including populated video/sample, active simulation, and populated Results at desktop and mobile sizes. Capture before/after screenshots (existing QA captures count as before). Verify hover/keyboard/reduced-motion behavior, real animation timing, overflow and accessibility basics. Fix issues found, not just log them. If browser tools are unavailable, state what could not be checked; never fabricate successful checks.

## 8. Delivery

Finish with a concise summary of exactly what changed, list which installed skills you READ, describe the intersection safety model and supported turning maneuvers, identify any synthetic demonstration calculations, provide screenshots/QA artifact paths, give real build/test results, and disclose outstanding limitations. **Do not stop at planning; implement and verify.**
