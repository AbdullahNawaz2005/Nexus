# TRAFFIC.AI — Premium Frontend Implementation Brief

## Mission
Implement the complete TRAFFIC.AI frontend in the existing repository. This is an implementation task, not just a plan. Audit existing code, implement all pages and interactions, run the application, inspect it in a browser, repair defects, and report verified results. Do not implement the Python backend, YOLO, ByteTrack, fuzzy inference engine, or SUMO now. Make their future integration straightforward.

## Product
TRAFFIC.AI analyzes prerecorded intersection footage, estimates available traffic demand, visualizes a four-way intersection, and compares fixed-time traffic signal control with a Mamdani fuzzy adaptive controller. Future backend: FastAPI + YOLO + ByteTrack + SUMO/TraCI. Current scope: responsive React frontend with clearly identified, deterministic demonstration data.

## References and environment
- Figma reference: https://www.figma.com/design/UVb5dHdOQrnjtNE42GuHjg
- Read the 4 desktop and 4 mobile frames (Dashboard, Video Analysis, Simulation, Results). Figma is inspiration, NOT ground truth: the frames have clipped content, blank areas, generic copy and awkward heights. Fix these in React. Never let fixed Figma frame heights clip content.
- Use installed Emil design engineering guidance, Creative Frontend Director / Frontend App Builder as useful. Figma MCP, Playwright MCP and Chrome DevTools MCP are connected. If Figma is rate-limited, proceed without modifying it.
- Do NOT run the unaudited Impeccable launcher, enable hooks, change trust settings, or install Taste.
- Inspect repository and existing stack before editing. Preserve compatible working code; prefer React + TypeScript + Tailwind if starting from scratch.

## NON-NEGOTIABLE: Premium, non-generic, human-crafted design
The application must feel like deliberately designed traffic engineering software, not an AI SaaS template. Take Apple's design *mindset* (interaction feedback, continuity, restrained spatial motion, detail and precision), Linear's typography/density, and Vercel's clarity, without copying these products.

- Dark graphite base; off-white typography; muted olive for sparing accents; limited purposeful semantic chart colors; sophisticated spacing, readable tabular metrics, considered borders/radii.
- Balanced professional density. Each page has a DIFFERENT composition based on its content. Do not put four identical KPI cards atop every page.
- No gradients/orbs, neon purple, glassmorphism, glowing cards, giant marketing headings, fake accuracy percentages, fake live indicators, filler prose, decorative icons, excessive badges, giant empty areas or useless buttons.
- Functional, succinct language: “Video Analysis”, “Run Simulation”, “Average delay”. Do not use breathless AI marketing copy.
- The final React interface should be BETTER than the Figma reference.

## Motion: Apple-level polish, not gratuitous animation
Motion must communicate cause/effect, state, continuity, and hierarchy.
- Microfeedback approximately 100–180 ms; normal transitions 180–280 ms; bigger spatial transitions 250–400 ms only if justified. Use spring physics selectively and thoughtfully, not everywhere.
- Precise hover/press/focus/disabled/loading states; seamless navigation, expanding panels, chart transitions, video analysis stages, simulation playback. Avoid dramatic entrances, random bounces, scroll-jacking or delayed usability.
- Respect prefers-reduced-motion. Keep the UI usable without animation.
- Optimize animation work and avoid expensive rerenders, leaking requestAnimationFrame loops, timers, or video object URLs.

## Four routes and navigation
1. Dashboard
2. Video Analysis
3. Simulation
4. Results
No marketing landing page. Desktop sidebar; deliberate mobile navigation. Preserve session/workflow state between routes. Every visible interactive control must work. Honest empty, loading, cancellation and error states. Clear demonstration-data provenance.

### Dashboard
Workspace overview with a clear “New Analysis” action, latest analysis / run if present, recent activity, and latest comparison if present. When empty, show honest guidance and an explicitly labeled sample-project loading option. Do not invent previous user activity or show fictional live-system status. Recent items navigate meaningfully.

### Video Analysis
- Real local browser video selection, drag/drop, preview and playback, filename, file size, duration and resolution when available, replace/remove; handle browser codec incompatibility and bad files gracefully.
- Simple meaningful configuration; Start/Cancel; distinct idle, selected, demo-processing, completed, cancelled, and error states.
- Critical honesty: uploading arbitrary footage does NOT mean YOLO has analyzed it. Never overlay fake bounding boxes/tracks or invent detections based on user footage. Use clearly labeled prerecorded sample/demo analysis data, separate from the uploaded video's real metadata. If a genuine annotated sample asset is available, it can be shown as explicitly illustrative.
- Sample results may include total distinct tracked vehicles, per-approach demand, timeline and summary, with realistic terminology, units and source labels. Frame-wise detections are NOT unique vehicles. A camera may not see every intersection approach: allow manually supplying missing approach demand.
- Continue to Simulation with a coherent demand configuration.

### Simulation (signature experience)
- ONE four-way intersection, not a road network. Large, beautiful, readable top-down traffic visualization is the centerpiece (roughly 2/3 width on desktop; above controls on mobile).
- Four approach names N/S/E/W; lane streams, moving vehicles, formation/release of queues, working signal indicators, current phase and remaining time, clock. Vehicles respect red lights. Include sensible yellow/all-red clearance transitions in deterministic demo traces.
- Demand source: available video-analysis-derived data OR preset. Presets: Balanced, North–South Heavy, East–West Heavy. Additionally offer manually editable N/S/E/W demands with explicit units (e.g. vehicles/hour).
- Controller selector: Fixed-Time or Mamdani Fuzzy Adaptive. DO NOT claim actual browser fuzzy inference or SUMO execution. For demo playback, use small predefined deterministic coherent traces, not a fake sophisticated physics engine.
- Functional Play, Pause, Resume, Restart and speed control. Pausing freezes clock, vehicles and signals together; restarting resets deterministically. Scenario or demand changes invalidate stale outputs until rerun.
- Display a restrained set of coherent metrics: phase, remaining phase seconds, queue, time. On mobile no clipping, unreadable charts or controls.
- Future actual SUMO results should drive replay via an adapter rather than needing a UI rewrite.

### Results
- Primary layout is an engineering comparison table followed by meaningful charts, not a wall of decorative KPI cards.
- Fixed-Time vs Fuzzy Adaptive under **identical demand/run conditions**. Show average delay (s), average queue length (vehicles), throughput (vehicles/run) when data supports them. Show absolute and meaningful percentage differences, correct better/worse directions, and ties/regressions. Never hard-code adaptive as always superior.
- Charts have appropriate units, axes, tooltips, legends, accessible descriptions and responsive labels.
- Scenario, directional demand, run duration, controller labels and source provenance are visible. Clearly label demonstration values, not actual SUMO output.
- Meaningful no-results state and reliable navigation back to configure/run.

## Data truth and demo architecture
- Separate typed models, UI state, deterministic demo fixtures/traces, and API boundary. Data must be repeatable and mathematically coherent, not freshly random on each render.
- If user-customized directional demand has no valid matched sample fixture, clearly state the limitation; do not invent a scientifically valid improvement estimate. You may still visualize a labeled illustrative intersection state while results are unavailable.
- Always separate browser-derived video metadata from demo vehicle count data. No false claims of actual analysis or SUMO processing.
- Preserve provenance across Dashboard → Video Analysis → Simulation → Results.

## Responsive and accessible
Inspect at 320, 390, 768, 1024, 1440 widths. No horizontal overflow, hidden buttons, clipping, broken dialogs, unreadable charts or undersized touch targets. Use content-driven heights, meaningful mobile layouts, semantic controls, keyboard behavior, visible focus, accessible labels/announcements and readable color contrast. Respect reduced motion.

## Execution plan (DO THE WORK)
1. Inspect repo, designs, assets and available skills. Explain the approach briefly, then implement without stopping for approval when requirements are clear.
2. Build design tokens, layout/navigation and shared components.
3. Implement all four complete pages with purposeful distinct compositions and responsive layouts.
4. Implement real browser video preview, honest demo states, deterministic scenario and intersection playback, and results comparisons.
5. Polish motion and interaction, including reduced motion and performance.
6. Start the app. Use Playwright and Chrome DevTools for **actual screenshot/interaction QA** at all target widths. Inspect and fix visual issues, not only compile errors. Test full dashboard → video → simulation → results flow; verify play/pause/reset, switching settings, empty/error states, keyboard and mobile nav.
7. Run available build, lint and tests, fix failures introduced by changes, and report exactly what was verified versus not verified.

## Acceptance bar
Real working navigation; full four-page experience; real local video preview with HONEST demo analysis; meaningful sample/preset configuration and editable demand; smooth coherent four-way intersection visualizer with functional controls; honest matched comparison with units; distinctive premium human-designed dark aesthetic; subtle Apple-inspired motion; responsive layout and accessible states; no dead controls or placeholders; browser-verified and build-verified.

## Final report
Give a concise summary, important files/architecture, actual test/build/browser results, known honest demo limitations, and exact local startup commands. Do not claim tests you have not run. Proceed to implementation now.
