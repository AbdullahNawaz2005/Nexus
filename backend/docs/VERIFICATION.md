# Final verification

Verification ran on Windows on 2026-11-28 with Python 3.12, SUMO 1.28.0, and Chrome 158. The software was exercised through its normal browser and HTTP entry points.

| Check | Result |
|---|---|
| Full backend suite | 149 passed, including the pretrained-model smoke test, video-demand validation, real SUMO comparison and safety regression tests. One Starlette TestClient deprecation warning. |
| Frontend | 26 passed. Type check and production build passed. |
| Playwright | Real MP4 upload, calibration import and keyboard save, model inference, annotated playback and seeking, partial rate handoff, matched SUMO jobs, replay and results reload. Desktop 1440 × 900 and mobile 390 × 844 at DPR 1. Document widths matched the viewports. No uncaught page exceptions. |
| Chrome DevTools | Real manual Balanced Traffic comparison completed. Results and comparison requests returned HTTP 200. At 390 × 844 with touch emulation and reduced motion, the document and comparison table fit without horizontal scrolling. The DevTools console reported no warnings or errors in that run. |

Desktop and mobile captures and the Playwright request evidence are in `frontend/qa/2026-11-28-final/`. The Chrome DevTools connector could inspect the running page and network but denied saving screenshots to the repository path. Playwright saved the dated captures locally. Physical-device and cross-browser checks, accessibility conformance, and release performance budgets remain unverified.

## Local video demonstration

The provided 13.805-second overhead MP4 ran with pretrained YOLO11n, ByteTrack, CPU, image size 960, confidence 0.10, 5 samples/s and 720p export. This single end-to-end invocation took **102.98 seconds** on the local worker and reported zero runtime warnings. It produced **69 valid samples, 20 observed tracks, 13.638625 usable seconds and two confirmed East-approach entries**. The accepted rate was **527.91 veh/h**. North and South had no tracks and West had no confirmed entries, so the operator entered **120 veh/h** separately for those three directions. The demo calibration was selected using the same footage and therefore is not an independent accuracy evaluation.

For this example, the comparison used seed 42, a 120-second horizon and the same generated schedule.

| Metric | Fixed-Time | Mamdani |
|---|---:|---:|
| Stopped seconds per scheduled arrival | 18.9871 | 15.6032 |
| Mean stopped queue (vehicles) | 4.9050 | 4.0308 |
| Completed trips | 11 | 13 |
| Throughput over the run (veh/h) | 330 | 390 |

These are results from one illustrative simulation. The separate manual Balanced Traffic check at seed 42 and 120 seconds favored Fixed-Time for stopped time in that run. The [archived evaluation](evaluation/EVALUATION.md) records the wider set of matched comparisons.

The local evidence ZIP `backend/vision-output/final-demo-verification.zip` contains the original API analysis report, annotated MP4, timestamped observations, calibration, submitted simulation results and matched comparison. The independent [historical Colab benchmark](PHASE_4_1_RECORDED_VIDEO.md) retains the one paired GPU run. The zero-count archive was copied into the workspace and verified against its original hash. Temporary extracted review frames and a stray pager transcript were removed.
