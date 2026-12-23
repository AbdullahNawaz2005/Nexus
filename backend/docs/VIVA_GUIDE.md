# Nexus viva guide

## Explain the project in one minute

We compare two traffic signal policies at the same SUMO junction. A user can enter rates manually, or analyze an MP4 with pretrained YOLO11n and ByteTrack and use supported inbound rates in a new scenario. Each matched experiment shares its seeded arrivals. Mamdani converts queue and wait measurements from SUMO into green extensions and approach priorities. A separate safety supervisor controls transitions and vehicle admission.

## Questions to prepare

| Question | Short answer |
|---|---|
| Which parts are AI? | YOLO11n is a pretrained detector. ByteTrack associates detections over time. Mamdani uses human-authored fuzzy rules to make decisions from imprecise categories such as medium queue and long wait. |
| Why use detection and tracking together? | Detection locates vehicles in each sampled frame. Tracking connects observations so the same track can contribute one crossing and accumulate stopped time. IDs may fragment or switch. |
| How is a car counted? | The estimated ground-contact point must stay in the calibrated roadway, approach and cross the finite line in the inbound direction, and continue beyond a small jitter margin. A track only contributes once. |
| Why did a calibrated run show zero? | The archived North and South regions produced no tracks. East showed no observed crossing. West had one near-line sign change without an upstream observation outside the margin. A zero confirmed count cannot establish zero traffic. |
| How is a video rate calculated? | Scale confirmed crossings per usable observed second to vehicles/hour. The eligibility checks require at least 10 usable seconds, adequate timestamp coverage, and at least two confirmed crossings per accepted approach. Unsupported approaches require explicit manual rates. |
| What is Mamdani inference? | Fuzzify crisp queue and wait values. Fire each rule using minimum membership, clip its output set, combine outputs by maximum, then use the centroid to recover a numeric extension or priority. |
| Why keep safety separate? | Policy chooses when and where to request service. The supervisor owns exclusive signal authorization, amber and all-red timing, and conflict-zone clearance and reservation. |
| What makes the comparison fair? | Both policies see the same network, demand, seed, duration and exact scheduled arrivals and turns. The backend validates that pairing before displaying differences. |
| What does a GPU benchmark establish? | One Tesla T4 pair showed substantially lower encoding time at 720p and identical frame observations in that pair. It does not measure detection accuracy or repeatability. |
| What are the main limitations? | Fixed-view geometry, camera angle, small vehicles, occlusion, low frame sampling, short clips and track switches affect the estimates. There is no physical speed calibration. The SUMO junction and turn assumptions are simplified, with no direct physical signal control. |

For the practical demonstration, follow the [local runbook](DEMONSTRATION.md). For the recorded numbers and test scope, see the [benchmark archive notes](PHASE_4_1_RECORDED_VIDEO.md) and the [verification record](VERIFICATION.md).
