# Nighttime traffic measurement validation

## Footage and prior job

The input was the 1920 × 1080 `traffic_1080p.mp4` from Downloads, SHA-256 `f8e300dc8c0f18b75422993c75a100706a8c816d9e077752154229edc4255cdf`. The source had 2,466 frames at 30000/1001 fps. Job `d0618932ce294028a2829ff87a0a649f` used **960**, a detector floor of 0.10 and five samples per second. The code default at the time was 416. The archived results are reproduced using the archived configuration.

The archived job had 6,160 accepted roadway detections and 871 confirmed track sightings across 412 samples. Of those detections, 4,564 had scores below 0.20, 1,217 were from 0.20 through below 0.30, and 379 scored at least 0.30. ByteTrack admitted new tracks at 0.25 but its confidence-weighted confirmation used a maximum cost of 0.70. Its overlap score was `IoU × confidence`. A box scoring below 0.30 could therefore fail confirmation even at perfect overlap. High-score association also became strict at the lower end of the admitted scores. The regression test uses two overlapping observations at confidence 0.28 to reproduce the loss.

## Geometry and manual check

I inspected the fixed view across the clip and checked the four polygons against inbound lane markings and the direction of moving traffic. The polygons and stop lines remain the source for the reviewed calibration. The four finite counting gates were extended along the same axes to within about one pixel of the polygon edges. The archived settings reproduced the same 0, 0, 1, 1 counts with either gate geometry, so the short endpoints do not explain the main loss. The [reviewed calibration](demo/night-intersection.calibration.json) is ready for reuse with this exact 1080p camera view.

I identified 19 clear four-wheel crossings from raw frames sampled at roughly 0.25-second intervals before scoring the candidate outputs. The [manual labels](demo/night-intersection-checked-crossings.csv) contain approximate times, position along the gate from its first endpoint, and descriptions. These are four short verification windows. Motorcycles, a partly visible South edge passage and a partially framed West lane were excluded. Each verified tracking event could match at most one label, on the same approach within one second and 18% of gate length. Candidate events left over in these windows are reported as unmatched, since a single manual pass is incomplete. This is a localized check of detector evidence and crossings. It is not an estimate of whole-clip precision or recall.

Detector evidence was scored by checking for a four-wheel box near the labelled time and position. The bounds were ±0.30 seconds, 10% of gate length along the line, and 35 pixels across it. This is a proximity check, with no claim of ground-truth bounding-box accuracy.

## Local comparison

The full-frame size test used the same YOLO11n checkpoint, five samples/s, square letterboxing, and a single interleaved CPU pass. Runtime in the table is inference and transfer time for 412 sampled frames at the common 0.05 cache floor. The detector-evidence column uses the 0.10 cutoff. ByteTrack and gate scores at 0.10 were replayed from the cached detections.

| Full-frame size | Detector evidence near labels (of 19) | Matched with archived tracker | Matched with overlap-only association | Inference (s) |
|---|---:|---:|---:|---:|
| 416 | 5 | 0 | 0 | 40.88 |
| 640 | 9 | 0 | 0 | 67.95 |
| 960 | 11 | 0 | 2 | 123.49 |

At 960, dropping the detector floor from 0.10 to 0.05 raised nearby detector evidence from 11 to 16 labels, but lowering the low-score association threshold with it still matched two labelled crossings. Raising the floor to 0.20 left evidence near just seven labels. At 640 with rectangular padding, 2.5, 5 and 10 samples/s with the standard confidence tiers and overlap-only association recovered none of the checked events. The 10 Hz probe took 152.12 seconds of inference on 823 frames. Feeding the tracker more frames did not resolve the weak detections in that configuration.

## Selected settings

The selected pipeline batches equal-sized, padded roadway crops at **640**, runs at **5 samples/s** and keeps the **0.10** detector and **0.25** track-admission thresholds. ByteTrack now uses overlap-only association. The padded crops preserve the before-and-after gate geometry. Projecting boxes into upright source coordinates before approach assignment ensures a detection from overlapping crops is kept only by its owning region. Calibrations with very large crops fall back to full-frame inference. The 720p export is still independent of inference.

| Candidate at the standard confidence thresholds | Matched (of 19) | Unmatched events | Whole-clip crossings N/S/E/W |
|---|---:|---:|---|
| Archived full-frame 960 | 0 | 0 | 0 / 0 / 1 / 1 |
| Full-frame 960, overlap-only | 2 | 1 | 0 / 5 / 3 / 6 |
| Cropped 416, overlap-only | 2 | 2 | 0 / 14 / 1 / 3 |
| Cropped 640, overlap-only | 6 | 1 | 0 / 20 / 3 / 9 |

Cropped 640 matched four South, one East and one West label. At the 0.25 admission cutoff, it had nearby detector evidence for 10 labels, compared with six for full-frame 960. Cropped 416 cost less CPU but matched fewer labels. Full-frame 960 with rectangular padding matched one label, and with local contrast enhancement it matched zero. A 0.05 cropped variant with more permissive association recovered one more label with the same unmatched event. The release keeps the original confidence floors. Missed crossings, especially North, remain a substantial limitation. The full-clip counts are estimates, and the reviewed comparison contains no independently labelled full-clip total.

Restart the backend with the current code to use the new profile. A previously configured `TRAFFIC_VISION_IMAGE_SIZE=960` overrides the 640 default, including for crops. Use the default for the verified nighttime configuration.

## Verified run and simulation handoff

Job `835d7798c3bf4605bd93844e0df7a185` ran the selected profile through the normal upload API. The CPU worker processed 412 valid samples, saved the 720p annotated video, and reported zero runtime warnings. Wall time including encode and verification was **258.89 s** versus **251.59 s** in the archived job. These are single runs under different machine load. The actual exported observations reproduced the six labelled matches and one unmatched candidate in the checked windows.

| Approach | Archived crossings | Updated crossings | Video-derived scenario rate (veh/h) |
|---|---:|---:|---:|
| North | 0 | 0 | Unavailable |
| South | 0 | 20 | 875.75 |
| East | 1 | 3 | 131.36 |
| West | 1 | 9 | 394.09 |

The two reports contain 34 and 137 track IDs, with 871 and 4,812 track sightings, respectively. The median number of sightings per ID rose from 14.5 to 17. Short IDs with at most two sightings rose from 5 to 14, so the pipeline still fragments tracks. A higher ID count is not itself verified vehicle coverage. None of the four checked North crossings was recovered.

The API rejected an edit to a video-derived rate and accepted the measured rates under the existing demand rules. The test supplied North explicitly at 120 veh/h as a scenario assumption. Fixed-Time and Mamdani completed matched 120-second runs at seed 42. Replay retained exclusive signal authorization, and the comparison preserved the analyzed-video provenance. Playwright confirmed annotated playback, the read-only video rates, the blank North input, replay, and desktop/mobile comparison results. No changes were made to the controllers or demand admission rules.

The targeted backend run passed 61 tests and skipped the optional separate model smoke test. The actual uploaded clip exercised the pretrained model. All 26 frontend tests passed.

Raw observations, comparison scripts, manual strips, archived job JSON and verified-run artifacts are in local `backend/vision-output/night-validation/`. The footage and prior output remain separate from the source tree.
