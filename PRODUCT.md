# Nexus product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Computer science students configure repeatable traffic scenarios and demonstrate controller behavior. Instructors and reviewers inspect input demand, controller comparisons, and recorded-video tracking evidence during a project review.

## Product Purpose

Nexus is a university traffic-engineering workspace for studying one intersection. Users enter directional traffic rates, select and compare signal controllers, inspect SUMO replay and results, and analyze local recorded MP4s with YOLO and ByteTrack.

## Positioning

SUMO runs scenarios from manual demand or calibrated video measurements. Use matched runs when comparing controllers. Use the exact units and denominators for stopped seconds, queue, completed trips, and throughput. Video analysis reports observed track IDs. Directional demand requires camera calibration.

## Operating Context

The four existing workspace views are Dashboard, Video Analysis, Simulation, and Results. A controller comparison is a Results state. Users may revisit a run, wait for an analysis, cancel it, or download its artifacts. Offline demos and CPU-only machines matter. Preserve entered inputs when recoverable errors occur.

## Constraints

Preserve the established application identity and routes. Frontend work must leave simulation behavior, inference, signal safety, evaluation data, and API contracts intact. Support desktop and narrow mobile screens, keyboard use, visible focus, reduced motion, and textual alternatives to color-coded traffic states.
