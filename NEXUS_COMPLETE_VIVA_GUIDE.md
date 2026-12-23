# Nexus complete viva guide

**Abdullah Nawaz · Shuja Ali Kazmi · Zain Ul Aabdeen**  
**CS 15-A · NUST School of Electrical Engineering and Computer Science (SEECS)**

This handbook describes the current local Nexus application. Source paths are relative to the Nexus root. Values marked *historical* come from retained experiments. Worked examples marked *illustrative* teach the calculations. The verification section identifies the checks performed for this audit.

## Contents

- [01 · What Nexus does and how to introduce it](#01-introduction)
- [02 · Architecture and system boundaries](#02-architecture)
- [03 · What happens on the four pages](#03-pages)
- [04 · Technology stack and versions](#04-stack)
- [05 · Computer vision fundamentals](#05-vision-fundamentals)
- [06 · YOLO11n detection](#06-yolo11n)
  - [Worked example 1 · From pixels to detections](#worked-example-1--from-pixels-to-detections)
- [07 · ByteTrack association](#07-bytetrack)
  - [Worked example 2 · One vehicle across samples](#worked-example-2--one-vehicle-across-samples)
- [08 · Camera calibration and demand](#08-calibration-and-demand)
  - [Worked example 3 · Turn two events into an hourly rate](#worked-example-3--turn-two-events-into-an-hourly-rate)
- [09 · SUMO network and traffic generation](#09-sumo)
  - [Worked example 4 · Demand and arrivals](#worked-example-4--demand-and-arrivals)
- [10 · TraCI and the simulation loop](#10-traci)
- [11 · Fixed-Time controller](#11-fixed-time)
  - [Worked example 5 · Nominal fixed signal cycle](#worked-example-5--nominal-fixed-signal-cycle)
- [12 · Fuzzy logic fundamentals](#12-fuzzy-logic)
- [13 · Nexus Mamdani implementation](#13-mamdani)
  - [Worked example 6 · Balanced queues](#worked-example-6--balanced-queues)
  - [Worked example 7 · Heavy active approach](#worked-example-7--heavy-active-approach)
  - [Worked example 8 · Competing road has waited](#worked-example-8--competing-road-has-waited)
- [14 · Safety and starvation](#14-safety)
- [15 · Matched experimental comparison](#15-fair-comparison)
- [16 · Metrics and interpretation](#16-metrics)
  - [Worked example 9 · Compare observed simulation outputs](#worked-example-9--compare-observed-simulation-outputs)
- [17 · Backend and API reference](#17-backend-and-api)
- [18 · Frontend and replay](#18-frontend)
- [19 · Project folder guide](#19-project-tree)
- [20 · Windows installation and startup](#20-installation)
- [21 · Live demonstration script](#21-demonstration)
  - [A · Manual traffic](#a--manual-traffic)
  - [B · Recorded-video traffic](#b--recorded-video-traffic)
  - [C · Source explanation](#c--source-explanation)
- [22 · Tests and verification](#22-verification)
- [23 · Limitations and future work](#23-limitations)
- [24 · Viva question bank](#24-question-bank)
  - [Basic project and AI](#basic-project-and-ai)
  - [Vision fundamentals and YOLO](#vision-fundamentals-and-yolo)
  - [ByteTrack and calibration](#bytetrack-and-calibration)
  - [Traffic measurement and SUMO](#traffic-measurement-and-sumo)
  - [TraCI, Fixed-Time and fuzzy logic](#traci-fixed-time-and-fuzzy-logic)
  - [Mamdani, safety and mathematics](#mamdani-safety-and-mathematics)
  - [Backend, frontend and API](#backend-frontend-and-api)
  - [Experiment, results, testing and future work](#experiment-results-testing-and-future-work)
  - [Deeper examiner follow-ups](#deeper-examiner-follow-ups)
- [25 · Revision sheet](#25-rapid-revision)
- [26 · Study plans](#26-study-plan)
- [27 · Configuration and accuracy appendix](#27-appendix)
  - [Configuration and smaller implementation details](#configuration-and-smaller-implementation-details)
  - [Worked example 10: Directed line geometry](#worked-example-10-directed-line-geometry)
  - [Technical claim verification matrix](#technical-claim-verification-matrix)
  - [Discrepancies and boundaries found](#discrepancies-and-boundaries-found)

## 01 Introduction

Imagine four lines of cars waiting at a junction. A clock-based signal gives each road its turn even if one road is empty and another is busy. A responsive signal could give a busy road more time, but it still has to let others take a turn and wait for vehicles to clear before changing direction. Nexus gives us a safe environment in which to study that trade-off. It lets us run the same traffic twice, change the decision policy, and see what happened.

Technically, Nexus is a local research and teaching application for one four-approach microscopic simulation. It generates a reproducible arrival schedule from four manual rates or a mixture of calibrated recorded-video rates and explicit manual assumptions. Simulation of Urban MObility (SUMO) models vehicle motion. The Traffic Control Interface (TraCI) supplies measurements and applies signal commands. A Fixed-Time policy and a Mamdani fuzzy inference policy use the same safety supervisor. A second artificial intelligence (AI) component is pretrained You Only Look Once (YOLO) detection, integrated with ByteTrack multi-object tracking. The system combines learned visual recognition, engineered measurement rules, fuzzy decision-making, and deterministic safety logic.

Scope includes local recorded MP4 analysis, calibration, download of analysis evidence, demand handoff, replay of completed simulations and matched comparisons. The team integrates these parts and implements the measurement geometry, demand gates, signal policies, interlock, experiment orchestration and interface. SUMO, pretrained model weights, detector internals, tracking internals and video codecs come from third parties. Nexus is a study tool. Actual junction layouts, live cameras, signal hardware, multi-junction coordination, automated model training and certified deployment are outside its implemented scope.

**30 seconds.** “Nexus compares a clock-based traffic light with a fuzzy adaptive light at one simulated intersection. We enter four traffic rates or estimate some from a calibrated recording. Both controllers get the same arrivals. SUMO moves the vehicles and our safety supervisor controls who may enter. We then compare stopped time, queues and completed trips.”

**1 minute.** “A fixed signal gives each approach the same scheduled opportunity. In Nexus, Mamdani can request more time for a busy road, or favor a competing road that has been waiting. We use SUMO and TraCI to observe vehicles and apply signals through a separate interlock. For video input, pretrained YOLO11n locates vehicles, ByteTrack associates sightings, and our calibration turns tracked gate crossings into hourly estimates when the evidence passes checks. The simulator generates a fresh but matched traffic schedule for the two controllers. The comparison describes this simulated junction and depends on the scenario.”

**3 minutes.** “Think of two ways of running the same junction. One rotates through four roads on a schedule. The other looks at queues and waiting before deciding how much green to request and which road to serve next. Nexus makes these decisions observable. On the Simulation page we choose four arrival rates, a duration and a random seed. The seed fixes the random arrival stream so each policy receives matching scheduled arrivals and turns. SUMO simulates every car in steps of a tenth of a second. Python exchanges data with it using TraCI. The fuzzy controller converts numerical queues and wait into overlapping categories such as medium and long, fires rules, and returns a number using a centroid. Its recommendation goes through the safety supervisor, which controls amber, all-red and a single conflict-zone reservation. Replay shows recorded positions and signals. Results compare stopped seconds per scheduled arrival, mean queue, completed trips and exit throughput.

“We can also demonstrate the video path. We upload a fixed-camera recording and apply a saved calibration with roadway regions, stop lines and directed counting gates. Pretrained YOLO finds vehicles in sampled frames and ByteTrack connects sightings. Our code counts validated inbound transitions of track IDs and scales them over usable observed time. Missing directions stay blank and need explicit manual rates. The footage does not drive traffic lights or recreate the individual cars in SUMO. We did not train YOLO or a reinforcement learning policy. The goal is a reproducible comparison and an honest demonstration of how video measurements can become scenario inputs. Camera visibility, the simplified junction and the chosen rules bound what we can conclude.”

## 02 Architecture

**Diagram 1 · Overall system**

~~~mermaid
flowchart LR
  UI[React workspace] --> API[FastAPI]
  API --> V[Video job service]
  V --> CV[Detector tracker and geometry]
  CV --> D[Partial observed demand]
  UI --> M[Manual rates]
  D --> S[Scenario admission]
  M --> S
  S --> G[Seeded arrival generator]
  G --> R[SUMO runner via TraCI]
  R --> P[Fixed-Time or Mamdani policy]
  P --> H[Safety supervisor]
  H --> R
  R --> O[Replay and results]
  O --> UI
~~~

React hosts the four pages. FastAPI serves the application programming interface (API) for typed jobs and results. The video service starts a distinct inference process. Detection and tracking provide observations, while team-authored geometry decides whether observations form count events. Scenario admission rechecks any linked video and combines accepted rates with manual fields. The arrival generator produces time-stamped vehicles and turns. The runner measures traffic via TraCI, asks the chosen policy for an intent, and applies only supervisor-authorized operations. It returns frames and metrics to the interface.

**Diagram 2 · Manual scenario**

~~~mermaid
flowchart LR
  F[Preset or four editable rates] --> B[Seed and time horizon]
  B --> V[Browser and server validation]
  V --> J[Simulation submissions]
  J --> G[Schedule and network]
  G --> S[SUMO runs]
  S --> U[Replay and result cards]
~~~

A preset populates the form. Validation protects units, limits and identifiers. A single submission chooses one controller, while a pair shares the same base request. The schedule generator and network compiler prepare SUMO inputs at runtime. Result cards use backend outputs.

**Diagram 3 · Recorded-video scenario**

~~~mermaid
flowchart LR
  P[MP4 preview and calibration] --> U[Multipart upload]
  U --> J[Queued analysis worker]
  J --> A[Annotated video and measurements]
  A --> E[Eligibility by direction]
  E -->|Some supported| F[Read-only rates plus manual blanks]
  E -->|None supported| M[Manual scenario available]
  F --> S[Server rechecks provenance and rates]
~~~

The preview stays local until Analyze MP4. The multipart request carries footage and optional calibration text. The worker exports a summary, frame observations, annotated video and optional calibration. Eligibility means adequate observation and crossing evidence for using a rate. The browser presents omissions and the simulation router repeats the checks.

**Diagram 4 · Browser and backend communication**

~~~mermaid
sequenceDiagram
  participant U as Workspace
  participant C as Fetch client and Zod
  participant A as FastAPI and Pydantic
  participant W as Job service
  U->>C: Submit form
  C->>A: HTTP POST
  A->>W: Validate and queue
  A-->>C: 202 and job ID
  loop Until terminal state
    C->>A: GET status by ID
    A-->>C: Typed state
  end
  C-->>U: Report or actionable error
~~~

Hypertext Transfer Protocol (HTTP) carries requests. Pydantic validates request bodies on the server and Zod checks the response shape in the browser. The worker runs after admission. The browser polls by identifier (ID). The status response determines whether to keep checking, show a result, or explain a failure.

**Design boundary.** Video queue estimates are review evidence. The Mamdani inputs during simulation come from the simulated lane observations. The JavaScript browser does no production traffic physics. Internal synthetic trace utilities remain in source for automated tests. There is one production simulation engine and two decision policies.

## 03 Pages

The four-page workspace navigation remains available while jobs are active. The interface shows progress and provides cancellation where appropriate.

| Page | What you see | What actually happens |
|---|---|---|
| Dashboard | Nexus navigation, intersection illustration, New Analysis, Open simulation, latest demand and metrics or empty text | On mount App reads the hash route and restores references to the latest job and current batch from session storage. The hook fetches their state. LiveDashboard only shows metrics for a successful observation. The illustration is a static plan, separate from any job replay. |
| Video Analysis | MP4 picker/drop area, local preview and metadata, calibration editor, export option, progress/cancel, annotated playback and downloads | main.tsx creates and revokes a local object URL. RecordedAnalysis submits FormData to the video API. On 202, it stores the job ID and polls. CalibrationEditor lets you capture a frame, place or adjust geometry, reverse the line endpoints when needed, import and validate/save. Successful calibrated output exposes counts, peaks, waiting vehicle-seconds, eligible rates or reasons. Use in simulation hands off the job ID and eligible subset. |
| Simulation | Traffic-source preset or Custom/Analyzed video, four rates, seed, duration, controller, run or compare, state cards, controls and plan | LiveSimulation validates input and submits one run or a pair. Video fields are read-only where measured, with remaining rates explicitly entered. The service generates arrivals and runs SUMO. Successful runs offer replay selection. The replay loads recorded frames, supports play/pause/resume/restart, speed and timeline scrubbing, and shows signals and vehicle positions. Stopped-time and queue metrics are computed on the server. |
| Results | Latest completed run or matched comparison, metrics table, signed differences and stopped-time bars | The workspace hook requests a comparison once both matching roles succeed. The server checks compatibility. The browser computes display differences and plots bars. While pending it explains progress. Empty states never manufacture results. |

Navigation uses hash fragments **#/dashboard**, **#/analysis**, **#/simulation**, **#/results**. App reads and listens to the fragment, scrolls to the start and focuses the main landmark on route changes. Switching pages does not rerun the simulator. Polling and playback are distinct from the server job. Browser state can remember an ID after a refresh, but server-held outputs disappear on a server restart. Download important video evidence during the session. The ASZ. credits toggle locally and do not submit or cancel a job.

## 04 Stack

Versions below distinguish lockfile or dependency specification from observations. Installed dependencies in one environment may vary within a declared range. The verified development machine used Windows, Python 3.12.10, Node.js 24.20.0 and SUMO 1.28.0. The audit test run used the vision interpreter with the core environment's site packages and the optional model fixture. Fresh installation follows the declared constraints.

| Tool and observed or pinned version | Purpose, fit, alternative and limit |
|---|---|
| React and React DOM 19.3.1 lock | Declarative components render forms, jobs and replay using state and effects. Vue or plain browser code could cover this scope. Effects still need cancellation and race handling. |
| TypeScript 5.9.3 lock | Typed JavaScript adds compile-time checks across data models and components. Plain JavaScript or Flow are alternatives. Types alone do not validate remote JSON. |
| Vite 7.3.8 lock | Local development server and production bundler. Webpack or a framework build could replace it. The build still needs a reachable backend. |
| Tailwind CSS and Vite plugin 4.3.5 lock | CSS pipeline and utility support. Much of the existing interface uses authored CSS. CSS modules or plain CSS are alternatives. Styling does not establish accessibility. |
| Lucide React 1.77.0 lock | SVG icons for navigation and controls. Inline SVG is an alternative. Icons still need accessible labels. The Nexus mark is custom. |
| Zod 4.6.7 lock | Validates response shapes and request data at runtime. Ajv with JSON Schema is an alternative. Shape validity is weaker than semantic correctness. |
| Python 3.12.10 | Drives jobs, simulation and vision. Its ecosystem joins the tools in one language. C++ or Java could drive SUMO, with a different integration cost. Heavy numerical work belongs to compiled libraries. |
| FastAPI 0.165.0 observed, Uvicorn 0.54.0 observed | FastAPI maps request routes and produces OpenAPI documentation. Uvicorn runs the ASGI server, the asynchronous server gateway interface. Flask plus validation or Django are alternatives. In-process job state limits multi-process use. |
| Pydantic 2.14.4 observed | Validates and serializes Python models, including discriminated controller and status variants. Dataclasses plus explicit validators are an alternative. Matching schemas cannot prove two independently run simulations are scientifically comparable. |
| SUMO, TraCI and sumolib 1.28.0 | SUMO handles traffic physics, TraCI exchanges commands and observations, and sumolib helps locate a free socket port. Aimsun or another traffic simulator would require a new adapter. The model's fidelity depends on its network and settings. |
| NumPy 2.2.6 vision pin | Arrays, numerical integration and seeded randomness. SciPy/scikit-fuzzy or hand-coded vectors are alternatives. Array integration uses a discrete sampling grid. |
| Ultralytics 8.3.230 and YOLO11n weights | Inference-ready one-stage detector with predefined vehicle labels. A larger YOLO or a transformer detector may trade speed for performance. General-purpose weights can miss small, poorly illuminated or occluded vehicles. |
| Torch 2.7.1+cpu and torchvision 0.22.1+cpu observed | Tensor inference and test of the CUDA non-maximum suppression operation when GPU is requested. ONNX Runtime is an alternative inference route. A GPU build must match hardware and dependencies. |
| ByteTrack in Ultralytics, lap 0.5.14 | Associates detections across frames using motion and box overlap, with assignment support from lap. A tracker with appearance embeddings could recover some occlusions with extra cost. IDs can switch or split. |
| PyAV 16.1.0 and FFmpeg libraries | Decode and mux MP4 and encode with libx264. A standalone FFmpeg pipeline is possible. Presentation timestamps and codecs still require checks. The output has only video. |
| OpenCV 4.12.0.88 | Rotates and resizes arrays and draws overlays. FFmpeg filters or Pillow could handle parts of the work. Image-space movement cannot establish metre-based speed. |
| psutil 7.2.2 | Samples worker memory in analysis reports. Operating system counters are alternatives. Sampled peak resident memory can miss a short spike. |
| pytest, FastAPI TestClient/httpx, Node test runner, Playwright | Backend assertions, in-process HTTP tests, TypeScript-compatible frontend logic tests, and browser workflows. The core manifest requests pytest 8.x. The combined audit environment ran pytest 9.2.0 from the existing vision environment. Vitest or other automation frameworks are alternatives. Coverage is limited to exercised cases. |

Supplementary dependencies include python-multipart for uploaded form data, pytest-asyncio in the core manifest, and pydantic-settings in the manifest even though active settings read the environment directly. Lockfile versions and environment observations serve different purposes. Selection rationales above describe engineering fit. They are not claims that the team benchmarked every alternative.

## 05 Vision fundamentals

- **Computer vision** uses algorithms to infer meaning from images. A camera produces a grid of **pixels**, normally with channels for color intensity. OpenCV in Nexus uses blue, green and red channel order for image arrays. At 1920 × 1080 there are 2,073,600 pixels per frame. Resolution describes that grid, while field of view describes what the camera sees.
- A video is a time series of **frames**. Frames per second (fps) describes how often images are recorded. Inference can run at 5 samples per second even when the video contains about 30 frames per second. Video can also have timestamp spacing that varies.
- **Classification** answers what a crop contains. **Detection** answers what is present and where by attaching a class and bounding box to each candidate. **Tracking** connects repeated candidates into a trajectory with a persistent ID. A box is an axis-aligned rectangle with $(x_1,y_1,x_2,y_2)$ in this project.
- A **confidence score** ranks a detector's predictions. A car score of 0.65 need not mean that 65% of equally scored detections are correct. A threshold trades missed detections against accepted noise.
- **Intersection over Union (IoU)** is $|A\cap B|/|A\cup B|$. If both boxes have area 100 and overlap by 60, their IoU is $60/(100+100-60)=0.429$. Detector **non-maximum suppression (NMS)** keeps stronger boxes and suppresses highly overlapping duplicates in the relevant class grouping. Tracking uses overlap for a different purpose, association across consecutive times.
- An obscured car is **occluded**. A shadow detected as a car is a **false positive (FP)**. A missed real car is a **false negative (FN)**. A correct matched detection or crossing is a **true positive (TP)** under explicitly stated matching rules. Precision $TP/(TP+FP)$ asks how many predictions were right. Recall $TP/(TP+FN)$ asks how many known events were found. For 12 correct predictions, 3 extras and 8 misses, precision is 80% and recall is 60%. This is an illustrative example, independent of Nexus results.
- **Training** adjusts model weights using examples and a loss. **Inference** uses fixed weights on new data. **Pretraining** supplies weights from prior training. Fine-tuning would modify those weights using domain examples. Nexus uses a pretrained checkpoint and neither trains nor fine-tunes it.

## 06 YOLO11n

YOLO is a single-stage detector because feature extraction and dense box/class prediction are part of one learned forward pipeline. A two-stage detector such as Faster R-CNN first proposes regions then classifies/refines those proposals. NMS after YOLO predictions is post-processing. The **backbone** extracts spatial features at different scales using operations such as learned convolutions, small filters applied across the image. Deeper feature maps usually have lower spatial resolution but carry more context. The **neck** merges coarse semantic context with finer local features. The **head** predicts box locations and class scores at multiple scales. The checked model uses the Ultralytics detection task. The application does not implement feature layers or the training loss. The letter **n** is nano, the compact variant suited to local central processing unit (CPU) inference. YOLO11 is the model family, while Ultralytics 8.3.230 is a package version. [Ultralytics YOLO11 documentation](https://docs.ultralytics.com/models/yolo11/)

The checked Ultralytics architecture specification uses three detection feature scales with pixel strides 8, 16 and 32. A stride of 8 retains finer spatial detail for small objects. The deeper scales give larger receptive fields. Upsampling and concatenation combine features across levels. The nano scale uses declared depth multiplier 0.50 and width multiplier 0.25, with approximately 2.62 million parameters in the package architecture summary. These are third-party model properties, separate from the Nexus confidence, crop and sampling settings.

In backend/backend/vision/engine.py, Engine loads a local .pt, checks the four required labels from Common Objects in Context (COCO), and passes their class IDs to model.predict. Classes are car, motorcycle, bus and truck. The standard model uses IDs 2, 3, 5 and 7 respectively. Confidence defaults to 0.10 and image size to 640. The code sets half=False, save=False and verbose=False. It uses the library's suppression behavior rather than setting a separate inference IoU threshold. Full-frame inference uses square preprocessing with rect=False. Calibrated v2 geometry can generate equal-sized padded crops for rectangular batched inference. Crop padding is $2\max(8,\operatorname{round}(0.025\max(W,H)))$ added to the largest bounding width and height, clamped to the frame. The code falls back to full frame if the biggest crop dimension reaches 80% of the source's biggest dimension or total crop area reaches frame area. It shifts crop detections back into source coordinates and keeps a detection only if its bottom center belongs to that crop's approach. In full-frame calibrated mode it still filters by roadway before tracking. Finite coordinates, positive area, class membership and usable confidences are checked. Export observations are clamped to source bounds.

The effective sample rate is $\min(\text{source fps},\text{requested rate})$, default request 5/s. Due timestamps determine sampling. Video decoding, export frame rate and inference size are independent settings. PyAV reads presentation timestamps (PTS). The timeline is rebased to the beginning and nonmonotonic or missing times fall back to previous time plus $1/\text{fps}$. Fallback is disclosed and interrupts calibrated continuity. Input orientation is corrected for multiples of 90 degrees. A graphics processing unit (GPU) can be requested with auto or cuda. The worker probes a forward pass and CUDA NMS before committing to it, then records a warning and uses CPU if the probe fails. This fallback is for vision hardware. SUMO failure has a separate error path.

### Worked example 1 · From pixels to detections

Illustrative upright frame 1920 × 1080. Suppose YOLO returns a car box [900,500,970,580] at 0.72 and a bus at 0.11. A person is outside the allowed classes and a 0.08 truck falls below the detector floor. If the car center-bottom at $(935/1920,580/1080)\approx(0.4870,0.5370)$ lies inside its roadway, the car survives. The low-score bus may assist an existing track if it survives geometry and library association. Its score alone is below new-track admission. This example illustrates the flow, not a detector accuracy measurement.

## 07 ByteTrack

Detection alone would repeatedly count a visible car in every sampled frame. ByteTrack predicts where existing tracks should be, matches boxes, and can use weaker detections to rescue an existing track. A Kalman filter estimates present state from a motion model and measurements, then updates that prediction when a matching observation arrives. Cost based on predicted box overlap is useful even when appearance is ambiguous, but a long occlusion, abrupt motion or crowded scene can break it. The original method is described by Zhang et al. [ByteTrack paper](https://arxiv.org/abs/2110.06864)

The Ultralytics implementation used here separates higher-score association from a second association with lower-score boxes. It maintains tracked, lost and removed state and confirms new sightings before exposing ordinary mature tracks. A temporarily lost track may be matched again. An ID switch assigns an established track to the wrong car, while fragmentation gives one car several IDs. The application calls BYTETracker.update once per sampled frame, including empty detection sets. Application settings are high 0.25, low 0.10, new 0.25, track_buffer 30, match_thresh 0.8 and fuse_score=False. The pinned library uses 0.5 for the secondary low-confidence association and 0.7 for confirmation of unconfirmed tracks. It associates by linear assignment over overlap costs. The Kalman state tracks box center x/y, aspect ratio and height, plus four corresponding velocities. New tracks initialize from sufficiently strong unmatched boxes, with zero initial velocity estimates. At the default effective 5 Hz the pinned tracker computes a five-update lost buffer from $\lfloor5/30 \times 30\rfloor$. This is an update budget, not a guaranteed exact wall-clock lifetime. Threshold boundaries and removal rules are library behavior. The track buffer parameter itself is not 30 observed seconds.

The archived nighttime integration fused confidence into the first-stage overlap cost. With confirmation cost at most 0.70, a box at score 0.28 could never confirm under $1-\text{IoU}\times0.28$, even at perfect overlap. Overlap-only matching eliminates that mathematical barrier and preserves the admission confidence thresholds. tests/test_video_pipeline.py verifies the dim-track regression.

### Worked example 2 · One vehicle across samples

Illustrative sequence. At 0.2 s a 0.61 moving car appears. A concordant 0.54 observation at 0.4 s confirms a track, say 7. At 0.6 s a 0.19 detection with adequate overlap can associate to the established track even though it is too weak to initiate one. At 0.8 s there is no detection and the track may be lost. At 1.0 s a strong box close to its prediction can recover the ID if still eligible. A new ID is possible if recovery fails. A validated gate event for ID 7 contributes once. Two different IDs for one physical vehicle can still yield a duplicate if both independently satisfy all crossing checks. Conversely, a visible ID may never cross. unique_vehicles in the job response is a count of observed IDs, not verified physical entries.

## 08 Calibration and demand

**Diagram 5 · From decoded frame to counted event**

~~~mermaid
flowchart LR
  F[Upright sampled frame] --> Y[Filtered YOLO boxes]
  Y --> T[ByteTrack IDs]
  T --> B[Clamped box bottom center]
  B --> R[Road region and continuity]
  R --> G[Directed finite gate and margin]
  R --> A[Stationary anchor and stop line]
  G --> C[Count once per track]
  A --> Q[Queue peak and observed waiting]
  C --> D[Demand coverage checks]
~~~

The frame is upright before inference. Road filtering already applies at detection time under v2, and is checked again for tracked boxes. Track IDs connect sightings. The bottom center estimates where a vehicle meets the road. Region ownership determines the supplied North, South, East or West approach. A gate supplies the direction of entry. The anchor detects bounded displacement. The stop line separates upstream queue observations from downstream stopped vehicles. Counts and valid sampled time feed demand estimation.

In CalibrationEditor.tsx an operator chooses the same fixed camera/view, captures a preview frame, defines a road polygon per approach and two directed lines inside it, and validates/saves the file. Compass names identify incoming origins and are assigned by the operator. They are not inferred from the motion angle or a compass sensor. Image $x$ increases to the right and $y$ down. For a clamped box the reference is $((x_1+x_2)/(2W),y_2/H)$. Normalized points are in [0,1]. Aspect-aware displacement uses $(xA/\sqrt{A^2+1},y/\sqrt{A^2+1})$ for display aspect $A$. This expresses image distance as a fraction of the diagonal. Rotation, matched framing and line orientation matter. A one-percent aspect-ratio check is only a shape check and cannot establish camera identity.

Version 2 supports one to four distinct disjoint roadway polygons with a gap, finite directed gate and stop line per approach and reference upright dimensions. The validator rejects repeated or intersecting edges, repeated vertices, zero area, invalid coordinates, touching roads, and lines outside their region. Line midpoints must be strictly inside. An entire movement segment must stay in the region for continuity, including concave shapes. Version 1 is accepted as legacy calibration metadata without v2 measurement. Saving a valid calibration stores it in endpoint-scoped localStorage. Import/export is portable JSON (JavaScript Object Notation).

For ordered line endpoints $a,b$, $s(p)=(b_x-a_x)(p_y-a_y)-(b_y-a_y)(p_x-a_x)$. The gate detector arms on the negative side outside the deadband, records finite segment intersection from negative to nonnegative, and credits after a positive exit beyond the deadband. Reverse endpoints if traffic moves the wrong way in this sign convention. The margin is the lesser of 0.001 image diagonals and one twentieth of line length. Gate gap is $\min(1,\text{max gap})$ seconds. A missing track, wrong approach, invalid timestamp, too large gap or path outside the polygon breaks continuity. The confirmation timestamp is the observation timestamp at positive exit, without interpolation to the exact crossing instant. The counted-ID set is job-wide.

Stop logic uses displacement from a stationary anchor, with default radius 0.003 image diagonals, dwell 1.0 s and max gap 0.75 s. It accumulates the whole qualifying dwell on initial declaration and then subsequent observed increments. A stopped track on the negative side of the stop line is queued. Peaks are maxima of simultaneous sampled counts in each approach. Waiting vehicle-seconds are summed stationary time for observed track episodes and are separate from upstream-only queue counts. There is no camera-to-ground distance mapping, speed measurement in metres per second, or wait extrapolation through a lost track.

Usable duration is the sum of positive consecutive valid sample gaps within the gate gap. Timestamp fallback breaks continuity even on unsampled frames. The adapter requires duration at least 10 seconds, coverage at least 90% of clip duration, usable seconds no greater than clip duration or valid-samples-minus-one (with numerical tolerance), a nonzero sample total, and invalid sampled timestamps at most 5%. Per approach, a valid measurement, observed tracks, at least two confirmed entries and counts no greater than observed tracks are required. Eligible rate $r=\operatorname{round}(3600 C/T_{\mathrm{usable}},2)$ veh/h. The API recomputes it and accepts the measured field only within absolute tolerance $10^{-9}$. Unsupported directions require explicit manual inputs.

| Case | Meaning and application behavior |
|---|---|
| Calibrated approach with zero crossings | A measured zero event count, possibly with observed tracks. The rate is excluded. |
| Approach absent or no calibrated measurement | Geometry/data does not support the measurement. Uncalibrated analysis has no demand handoff. An omitted approach gets an exclusion when some calibrated results exist. |
| Too short, timestamp problems, too few events or inconsistent totals | Evidence is insufficient. UI explains omissions. Submission referencing an analysis with no eligible rate is rejected. |
| Actual zero traffic | Cannot be established from missing or short footage. A manual zero is an explicit simulation assumption and schedules no arrivals for that direction. |

### Worked example 3 · Turn two events into an hourly rate

If East has two confirmed entries in 13.638625 s of usable observation from a 13.805 s clip, coverage is about 98.8%. With enough valid samples and no excessive fallbacks, $2\times3600/13.638625=527.912\ldots$, displayed as 527.91 veh/h. North, South and West must be entered explicitly if excluded. Entering 120 on each is a demonstration assumption. The two events represent a very short sample and the expanded rate has substantial sampling uncertainty. This is the historical daytime measurement arithmetic.

**Daytime evidence.** Archived overhead run used CPU, image size 960, 5 Hz and 720p export. It recorded 69 valid samples, 20 IDs, two East events and 527.91 veh/h, with no runtime warnings and 102.98 s elapsed. Its geometry was chosen on the same clip. N and S lacked observed tracks and W lacked a confirmed inbound event. Treat this as a worked demonstration.

**Nighttime evidence.** The 82.3 s input had 412 sampled frames. Original job d0618932ce294028a2829ff87a0a649f had 34 IDs and N/S/E/W counts 0/0/1/1, hence no usable demand. Reviewed job 835d7798c3bf4605bd93844e0df7a185 used cropped 640 with overlap-only tracking, found 137 IDs and 0/20/3/9 events. S/E/W rates were 875.75/131.36/394.09 veh/h. The selected method matched 6 of 19 manually checked four-wheel crossings in four selected windows, with one unmatched prediction in those windows. None of the four checked North crossings was recovered. The total across the entire clip was never exhaustively hand-labelled. Higher track counts do not establish improved accuracy by themselves. Local wall runs of 258.89 and 251.59 seconds reflect different loads. Dark lighting, occlusion, small boxes, geometry and tracking breaks all matter.

**Historical media benchmark.** One paired Tesla T4 Colab trial, with 162.62 s GPU 4K and 41.27 s GPU 720p, compared with a separately reported 185.46 s CPU 4K baseline. Encoding/muxing fell from 129.91 s to 13.10 s between the GPU outputs. Mean detection was 14.40 ms at GPU 4K and 14.23 ms at GPU 720p. Both produced 69 samples and 45 IDs and identical frames.jsonl bytes, with no runtime warnings. The results demonstrate that changing export size can dominate the wall-clock time for that clip. They do not estimate accuracy or repeatability.

## 09 SUMO

Simulation of Urban MObility is a microscopic simulator. It keeps individual vehicle position, speed and interactions. A macroscopic model would describe traffic as aggregate flow/density, often without tracking a particular car. SUMO was suitable because it can execute microscopic traffic and exposes live control through TraCI. A browser image is only a rendering of already measured states. The engine does not learn. Nexus explicitly chooses how signals are controlled.

In backend/backend/sumo/network.py, NetworkGenerator writes XML (Extensible Markup Language) node, edge and connection files, and calls netconvert with no turnarounds. Nodes mark physical points. A directed edge is a road segment, a lane is a traversable strip on it, and a connection joins two lanes through the junction. The traffic-light node is at (0,0) in the source geometry. The endpoints are (0,100), (0,-100), (100,0), (-100,0) metres. The compiler normalizes world coordinates, placing the center at (100,100) in the observed build. Each direction has one incoming and one outgoing lane. Eight explicit non-internal edges have one lane, speed 11.11 m/s (about 40 km/h), edge priority 75 and right spread. Generated SUMO 1.28.0 XML measured all eight at **92.80 m** after junction cuts. Internal links connect lanes. The source does not explicitly set lane width or manually tune a car-following or lane-change model. One inbound lane per approach removes choice among parallel inbound lanes. SUMO still manages insertion, spacing, acceleration, braking, following and route motion.

| Incoming origin | Straight exits | Left exits | Right exits |
|---|---|---|---|
| North | South | East | West |
| South | North | West | East |
| East | West | South | North |
| West | East | North | South |

These are the twelve routes in _ROUTE_MAP. For example route_north_left joins edge_N_in to edge_E_out in right-hand traffic. Each route file has one car type: length 4.5 m, width 1.8 m, minimum gap 2.0 m, maximum speed 11.11 m/s, acceleration 2.6 m/s², deceleration 4.5 m/s², sigma 0, speedFactor 1. The generated route XML assigns a long initial stop with endPos 0.6 m before inbound lane end, startPos 0.1 m before endPos and duration 1,000,000 s. It acts as an admission gate until resume. A netconvert-generated traffic-light program exists in the network, but the runner supplies complete state strings rather than relying on that schedule.

TrafficDemandGenerator models each incoming stream using independent exponential gaps. For rate $r>0$, mean gap $3600/r$ seconds, rate parameter $r/3600$ per second, and cumulative gaps create a Poisson arrival process for a constant rate. The pseudorandom stream is NumPy default_rng with seed $4s+i$, for compass index $i$ ordered N, S, E, W. The deterministic per-direction turn cycle is straight, right, left, straight, left, right, rotated by direction index. Crossings in recorded video do not determine these proportions. The complete schedule contains IDs, approach, turn and time, excludes arrivals at or past the horizon, and is sorted by time. Scheduled departure is when SUMO may try to insert the car. Space and simulator rules can delay or prevent insertion within the horizon.

### Worked example 4 · Demand and arrivals

At 300 veh/h the mean interarrival interval is 12 s and a 120 s horizon has expected count 10 per approach. Four equal approaches therefore have expected total 40. An individual seeded schedule can differ. Seed 42 yields per-direction stream seeds 168, 169, 170 and 171. The first North turns in the routing cycle are straight, right and left. Zero demand skips the exponential draw entirely.

Simulation time ticks by 0.1 s and the loop advances floor(duration/0.1) full ticks with a small numerical tolerance. A nonmultiple can have a replay that stops before the requested horizon. Metrics integrate the last queue across the fractional tail. The form allows 0.1–600 s. Server schema requires positive duration and service caps 600 s. The documented UI and API also guard expected scheduled arrivals of 20,000 per run.

## 10 TraCI

**Diagram 6 · TraCI control and measurement**

~~~mermaid
sequenceDiagram
  participant P as Python runner
  participant S as SUMO process
  participant C as Controller
  participant H as Supervisor
  P->>S: Start process with files and local port
  P->>S: Connect and subscribe
  loop Each 0.1 second tick
    P->>S: simulationStep
    S-->>P: Vehicles and simulation events
    P->>C: Queues and waits at decision boundaries
    C-->>P: Timing or next approach
    P->>H: Time, occupants and requested intent
    H-->>P: Signal state and release eligibility
    P->>S: Set signal state or resume vehicle
  end
  P->>S: Close connection and reap process
~~~

TraCI stands for Traffic Control Interface. It is a protocol over a local TCP (Transmission Control Protocol) socket in this application. Python starts a headless SUMO with the generated network and routes, loopback port, 0.1 s step and seed modulo $2^{31}$. It subscribes to vehicle lane, lane position, speed, coordinates, angle and stop state near the junction and subscribes to inserted/arrived vehicle, collision and teleport events. A context subscription radius of 250 m covers the modeled junction. Explicit state maps red/amber/green to r/y/G per validated controlled link. SUMO supplies movement and observations, the policy supplies preference, and the interlock authorizes access. [Eclipse SUMO TraCI documentation](https://sumo.dlr.de/docs/TraCI.html)

Simplified control flow for backend/backend/sumo/runner.py::_step, preserving the key ordering:

~~~text
compile network and routes, launch SUMO, connect and subscribe
start North green; get initial duration from the controller with zero observations
capture t=0 if replay is enabled
for each full tick:
    check cancellation and advance SUMO
    read subscribed positions, speeds, stop states and events
    fail on collision, teleport, multiple occupancy or an unauthorized occupant
    clear the current reservation only after the reserved vehicle exits the zone
    find inbound leaders, stopped counts and consecutive stopped time per vehicle
    accumulate aggregate stopped time and newly arrived-at-route-end IDs
    advance amber and all-red supervisor timers
    on new green, calculate its duration from current observations
    at expiry, defer an upstream released car or request the next phase
    if a full second remains, grant one reservation to an eligible stopped leader
    resume that vehicle and apply changed light state
    append replay frame and periodically report progress
integrate the fractional tail, return metrics and replay
close TraCI and reap SUMO, then clean temporary files
~~~

SUMO logs go to a per-run temporary file. Startup retries are bounded, with a 10 s connect window and 5 s socket timeout. Shutdown tries close and waits up to 2 s before killing an unclosed process. The runner observes lane changes between inbound/internal/outbound lanes. It does not use a camera signal state to command SUMO.

## 11 Fixed Time

Fixed-Time uses a pre-set cycle independent of measurements. FixedTimeController returns 12 s green and rotates N → S → E → W → N. Both policies begin on North. With zero initial observations, baseline Mamdani fires only LOW/LOW/SHORT, giving the symmetric SHORT centroid of 5 s and an 11 s north-green request. Fixed-Time starts with 12 s. Amber, also called yellow, is 3 s. All-red is at least 2 s and requires clearance. Green means one authorized approach, amber stops new admissions from the ending phase, and all-red gives already released vehicles time to clear. Clock-based service is predictable and can suit symmetric traffic. It can waste time on empty roads under skewed demand. The reservation constraint also limits throughput regardless of controller.

### Worked example 5 · Nominal fixed signal cycle

Assume a clear junction at each boundary and no upstream expiry deferral. North green 0–12 s, amber 12–15 s, all-red 15–17 s. South green 17–29, amber 29–32, all-red 32–34. East green 34–46, amber 46–49, all-red 49–51. West green 51–63, amber 63–66, all-red 66–68. North then returns. This 68 s calculation describes the unobstructed nominal case. An occupied zone may extend all-red and an already released upstream vehicle can defer expiry.

## 12 Fuzzy logic

Boolean logic assigns a predicate true or false, for example “queue is at least 7.” A crisp value is a number such as 4 stopped vehicles. A fuzzy set maps a crisp value to a degree of fit in [0,1]. The linguistic variable *queue* has terms LOW, MED and HIGH. At 4 vehicles, LOW and MED can both be active. This is a statement about definitions of words, independent of the probability of a future arrival. Degrees need not sum to one. Fuzzy rules let humans encode qualitative trade-offs and respond smoothly to overlap.

A trapezoid T(a,b,c,d) rises linearly from a to b, equals 1 across b to c, falls linearly from c to d, and is zero outside. Rising grade is $(x-a)/(b-a)$, falling grade $(d-x)/(d-c)$. Equal endpoints create a shoulder without division by zero. A triangle Δ(a,b,c) is T(a,b,b,c). In fuzzy **fuzzification**, crisp inputs become grades. A rule's **firing strength** is the conjunction of its antecedent grades. Here AND is minimum. OR can be represented by maximum in common fuzzy logic, but these antecedents use AND only. **Implication** clips the rule's output set to its strength. **Aggregation** takes the pointwise maximum across clipped outputs. **Defuzzification** returns a numeric output through the centroid.

For grade function $A(z)=\max_r \min(\alpha_r,\mu_r(z))$, centroid is $z^*=\int z A(z)\,dz/\int A(z)\,dz$. Nexus uses NumPy trapezoidal integration on a fixed discrete grid and returns 0 if the integrated area is zero. A triangular set symmetric around 5 stays centered at 5 even after a symmetric clip. A shoulder is asymmetric, so changing its strength can change its centroid.

| Method | Core idea and role in Nexus |
|---|---|
| Conventional crisp rule | Discrete conditions and actions, as in the safety interlock. |
| Fuzzy rules | Smooth categories and graded human-authored rules, used in Mamdani. |
| Supervised machine learning | Learns from examples with labels. Pretrained detector weights originate from third-party training. |
| Deep learning | Neural networks with many layers learn features. YOLO is the deep model in this project. |
| Reinforcement learning | A policy learns from reward over interactions. Nexus does not train a signal agent. |
| Sugeno inference | Rules usually output constants or functions combined by weighted averaging. Mamdani was a fit for explainable output sets and a teachable centroid. No benchmark against Sugeno was run here. |

## 13 Mamdani

**Diagram 7 · Mamdani decision path**

~~~mermaid
flowchart LR
  I[Measured SUMO queues and waits] --> F[Fuzzify clipped inputs]
  F --> X[27 extension rules]
  F --> P[9 priority rules per candidate]
  X --> C[Clip max and centroid]
  P --> R[Centroid and rank]
  C --> G[Base plus extension with cap]
  R --> N[Next approach request]
  G --> H[Timing and safety boundary]
  N --> H
~~~

Queues and waits are crisp simulator inputs. Fuzzification produces overlapping labels. The extension and priority systems use similar inference but different output universes. One estimates additional seconds and the other returns a dimensionless ranking. Neither writes lights directly.

**Exact membership curves.** Each tuple below defines the plotted vertices in order. Use a ruler between corner points to reproduce the curve, with membership ordinates 0/1/1/0 for T and 0/1/0 for Δ.

| Universe and grid | Label | Shape and breakpoints |
|---|---|---|
| Queue in vehicles, clipped 0–20 | LOW / MED / HIGH | T(0,0,2,5) / Δ(3,7,11) / T(9,14,20,20) |
| Consecutive stopped time, clipped 0–60 s | SHORT / MOD / LONG | T(0,0,10,20) / Δ(15,30,45) / T(40,50,60,60) |
| Extension seconds, 0–16 with 161 points at 0.1 s | ZERO / SHORT / MEDIUM / LONG | T(0,0,1,3) / Δ(2,5,8) / Δ(6,9,12) / T(10,13,16,16) |
| Unitless priority, 0–100 with 201 points at 0.5 | VERY_LOW / LOW / MEDIUM / HIGH / CRITICAL | T(0,0,10,25) / Δ(15,30,45) / Δ(35,50,65) / Δ(55,72,88) / T(78,91,100,100) |

**Diagram 8 · Queue membership landmarks**

~~~mermaid
xychart-beta
  title "Queue membership landmarks in vehicles"
  x-axis [0, 2, 3, 5, 7, 9, 11, 14, 20]
  y-axis "Membership" 0 --> 1
  line [1, 1, 0.667, 0, 0, 0, 0, 0, 0]
  line [0, 0, 0, 0.5, 1, 0.5, 0, 0, 0]
  line [0, 0, 0, 0, 0, 0, 0.4, 1, 1]
~~~

Lines in order are LOW, MED and HIGH. The category-axis chart shows sampled grades. Use the exact numeric coordinates in the membership table for proportional horizontal spacing and all four universes.

**Full extension rule base.** The inputs are current stopped queue $q_a$, maximum queue among the other three $q_c$ and longest consecutive stopped time among the other three $w_c$. The two competitor maxima can come from different approaches. Each cell below is a distinct rule with three AND antecedents. This gives $3^3=27$ rules.

| Active queue | Competing queue | Short wait | Moderate wait | Long wait |
|---|---|---|---|---|
| LOW | LOW | SHORT | ZERO | ZERO |
| LOW | MED | ZERO | ZERO | ZERO |
| LOW | HIGH | ZERO | ZERO | ZERO |
| MED | LOW | LONG | MEDIUM | ZERO |
| MED | MED | MEDIUM | SHORT | ZERO |
| MED | HIGH | SHORT | ZERO | ZERO |
| HIGH | LOW | LONG | LONG | SHORT |
| HIGH | MED | LONG | MEDIUM | SHORT |
| HIGH | HIGH | MEDIUM | SHORT | ZERO |

The first three rows generally leave little green for a lightly queued approach. Middle rows extend more when competition is light and retreat when competitors wait. The final three rows favor discharging a heavy active queue unless the competition is also substantial or waiting long. ZERO is a fuzzy set, so its centroid is usually positive. A controller call clamps $G=\min(6+z^*,24)$ s. With the extension universe capped at 16, 22 s is an upper bound even before accounting for the finite centroids. The configured cap is 24 s and nominal lower bound 6 s. Safety deferral may hold green past its requested deadline. Older architecture notes report an 8 s base and are stale.

**Full candidate priority rule base.** Evaluate each non-current approach's own queue and wait. Rank by its centroid. Ties use N, S, E, W order under ruleset-v1. Even empty candidates are evaluated.

| Candidate queue | Short wait | Moderate wait | Long wait |
|---|---|---|---|
| LOW | VERY_LOW | LOW | HIGH |
| MED | LOW | MEDIUM | HIGH |
| HIGH | MEDIUM | HIGH | CRITICAL |

The runner determines duration on green entry and next direction at reservation-safe green expiry. The per-tick observations are fresh. The duration is not continuously recomputed each tick. The rules and membership shapes are fixed. The cached priority helper saves recomputation, and has no learning effect.

### Worked example 6 · Balanced queues

Assume North becomes green with current queue 4, competing max 4 and longest competing wait 8 s. Both queue vectors are (LOW 1/3, MED 1/4, HIGH 0). Wait is (SHORT 1, MOD 0, LONG 0). Active/competitor pairs LOW/LOW, LOW/MED, MED/LOW, MED/MED fire at 1/3, 1/4, 1/4, 1/4 respectively, yielding SHORT, ZERO, LONG, MEDIUM. Aggregation is the pointwise max of these four clipped curves. The grid gives area 4.3483333 and first moment 33.7575, so extension 7.7633193 s and requested green **13.7633193 s**. There is no cap clipping. With clear occupancy at expiry, the first tick at or past the deadline triggers transition, approximately after 13.8 s. With all alternative queues 4 and waits 8 at selection, each priority is 20.0233333 and South wins the tie for current North.

### Worked example 7 · Heavy active approach

Use $(q_a,q_c,w_c)=(12,2,8)$. Active HIGH 0.6 is the only nonzero active grade. Competing LOW and wait SHORT are both 1. Only HIGH/LOW/SHORT fires, output LONG at 0.6. The aggregated output is that one clipped LONG curve. Area 3.06 and moment 41.077 yield 13.4238562 s extension and **19.4238562 s** requested green. At the first eligible tick this would be about 19.5 s if uninterrupted. If all competitors are queue 2, wait 8, priority is 9.2833333 for each. South wins when North is active, assuming those later observations still hold.

### Worked example 8 · Competing road has waited

Use $(10,12,43)$. Active queue MED 0.25 and HIGH 0.20. Competitor queue HIGH 0.60. Wait MOD $2/15=0.1333333$ and LONG 0.30. MED/HIGH/MOD gives ZERO at 0.1333333, MED/HIGH/LONG gives ZERO at 0.25, HIGH/HIGH/MOD gives SHORT at 0.1333333, and HIGH/HIGH/LONG gives ZERO at 0.20. Aggregate max retains ZERO clipped at 0.25 and SHORT clipped at 0.1333333. Area 1.3458333 and moment 4.4576667 give extension 3.3121981 s and **9.3121981 s** requested green. If the competing approach has queue 12/wait 43 at the later selection, its priority rules HIGH/MOD→HIGH (0.1333333) and HIGH/LONG→CRITICAL (0.30) yield 82.4277692. It exceeds an alternative at 7/10 (30) or 12/8 (50). This promotes service but does not permit immediate conflicting green. Amber, clearance and admission checks still apply.

All three numerical outputs were evaluated using _FuzzyInferenceSystem.evaluate, activation capture and _priority. The example observations are selected teaching inputs, independent of traffic-run evidence. Fuzzy inference adapts decisions to observations. It does not update rules or weights.

## 14 Safety

The intersection is modeled as one shared exclusive conflict zone. SUMO models motor vehicles moving along lanes and routes. The Nexus supervisor adds an intentionally conservative extra interlock. Conflict-zone detection combines internal lanes, early outbound lane positions below 4.5 m, and an oriented full-vehicle overlap test against a square centered on the compiled junction. Its half width is the larger of 7 m and the greatest axis span from the junction center to a boundary point. For this generated junction it is 7.20 m. TraCI observations report front bumper centers. The overlap test shifts backward by half a car length to check the body, which avoids clearing a reservation while the tail still occupies the zone.

- Every incoming route has a required stop. The runner finds the frontmost vehicle per direction from lane position. Only a leader with the simulator's stop-state flag can receive admission, only on its authorized green, only when no reservation exists, and only if at least one second remains before the planned deadline. A low speed used for metrics and the stop-state flag used for release are distinct checks.
- Admission reserves the zone, then calls vehicle.resume. Other vehicles still have their stops. An already released car upstream at expiry can defer the green change so it can reach the signal. At yellow no new admission is granted. The reserved car may finish while lights change.
- Amber lasts at least 3 s at tick boundaries, followed by at least 2 s all-red. New green requires empty occupancy and no active reservation. A reservation is cleared only when the same car is outbound and outside the occupancy test. An unexpected disappearance before clearance, multiple occupants, unreserved occupant, collision, or teleport fails the run. Automatic time-to-teleport is disabled.
- TraCI commands are emitted only when the full signal string changes. The runner validates that controlled links cover precisely the expected twelve movements. All movements of the one selected approach receive green capacity under the signal map, but the gate admits one vehicle. SUMO continues to handle physical following and nominal spacing.

~~~text
if phase == GREEN and approach authorized and no reservation
   and leader has reached its programmed stop and remaining budget >= 1 s:
    reserve leader, then resume it
if latest policy requests different approach:
    GREEN -> AMBER -> ALL_RED
if all-red timer >= 2 s and occupants empty and reservation empty:
    ALL_RED -> next GREEN
~~~

**Starvation.** Fixed-Time cycles through all directions barring persistent clearance blockage. In baseline Mamdani, long wait usually lowers extension while increasing next-approach priority. The 60 s value is input saturation, not a hard bound on service wait. Baseline has no proven maximum waiting time. API-selectable experimental ruleset-v2-retention may renew green by up to 2 s per eligible decision and caps its continuous renewal budget at 24 s, only with a nonempty current stopped queue and neither competing stopped demand nor inbound leaders. ruleset-v3-fair-selection adds presence and admission history. Its default 45 s service-age threshold marks a present noncurrent approach overdue at selection, with oldest ages and rotating ties among present candidates. TRAFFIC_FAIR_WAIT_S can override it or disable the overdue guard with off. These are backend experiments, not browser controller options or absolute deadline guarantees.

This is an educational simulation invariant and failure detector. A public-road controller needs jurisdictional phase and clearance engineering, hardware interlocks and watchdogs, independent validation, sensor fault handling, permits and operational accountability.

## 15 Fair comparison

**Diagram 9 · Matched Fixed-Time versus Mamdani**

~~~mermaid
flowchart LR
  B[Common demand seed duration network and video ID] --> S[Identical generated schedules]
  S --> F[Fixed-Time run]
  S --> M[Mamdani run]
  F --> V[Pair validation]
  M --> V
  V --> D[Metric differences and winner labels]
~~~

Browser requestFor builds each controller request from one base. The service regenerates a deterministic schedule for each run. The comparison service checks that the left run is Fixed-Time and the right run Mamdani. It verifies both succeeded, and checks exact demand, seed, duration, network ID, video provenance, normalized network hash, SUMO version and each scheduled vehicle tuple. Vehicle type, safety, simulator configuration and metric definitions are shared in the runner. The schedules match before physical insertion. Congestion can change which scheduled vehicles fit. Merely comparing two random runs with unrelated arrivals would mix controller effects with input variation. Holding one seed fixed gives repeatability for that scenario in a compatible environment. Studying several seeds tests sensitivity.

The archive in backend/docs/evaluation/EVALUATION.md and evaluation.json reports 82 matched pairs in SUMO 1.28.0 spanning balanced, North–South-heavy, East–West-heavy, North-dominant and zero demand at 120 and 300 s. The eight nonzero scenario-duration cells ran ten seeds each. Two zero-demand pairs are excluded from pooled nonzero figures. Across the 80 nonzero pairs the recorded runs used 6,387 scheduled vehicles and 16,800 simulated seconds per controller. Fixed-Time completed 2,226 trips and Mamdani 2,602. The archive reports −8.59% pooled stopped time per scheduled arrival and +16.89% throughput, while Mamdani had higher stopped time in six nonzero pairs. No safety violations were recorded in this archive. These are historical experimental results, descriptive for the stated configurations. No claim of statistical significance or universal superiority follows.

Fixed-Time can outperform Mamdani where arrivals happen to line up with its cycle, or where rotating evenly avoids time lost switching away from roads that will shortly become busy. Fuzzy policy only sees present observations and has hand-designed rules and a conservative shared gate. A short measurement horizon can reward earlier releases without showing what would happen later.

## 16 Metrics

**Diagram 10 · Simulation replay and result generation**

~~~mermaid
flowchart LR
  T[Measured traffic at each tick] --> F[Timestamped signals and poses]
  T --> C[Metric accumulator]
  F --> P[Replay pages]
  P --> S[Browser frame selection and SVG]
  C --> R[Run summary]
  R --> M[Matched comparison]
  M --> U[Results table and bars]
~~~

The metric accumulator receives counts from physical SUMO observations. Replay records time, the four lights, and vehicle IDs, approach, turn, position and heading. It does not record speed in the API trajectory. The browser fetches replay pages independently of the summary and selects frames according to the playhead. The results table consumes the confirmed pair. Scalable Vector Graphics (SVG) renders the replay, while markup and CSS render demand and stopped-time bars.

| Quantity | Where, units and exact meaning | Interpretation |
|---|---|---|
| Input demand | N/S/E/W veh/h, supplied or eligible measured rates | Exogenous requested intensity. |
| Scheduled arrivals $N$ | Count of generated entries with time below run horizon | Denominator includes entries still queued outside the network, unfinished, and completed. |
| Inbound stopped count $Q_k$ | Number on inbound lanes at speed ≤ 0.1 m/s on observed tick $k$ | Runner's queue definition, used for decisions and measurement. |
| Consecutive stopped wait | Stopped ticks for one inbound vehicle × 0.1 s, reset when not stopped or absent from inbound observation | Longest per direction feeds Mamdani. Distinct from total trip delay. |
| Stopped vehicle-seconds $S$ | $\sum_k Q_k\Delta t$ plus last $Q_k$ times any tail | An internal total. A count of four stopped for 2 s contributes 8 vehicle-seconds. |
| Stopped seconds per scheduled arrival | $S/N$, rounded to 4 decimals, or null if $N=0$ | Lower is favorable. It differs from mean wait per completed trip and excludes time outside simulated inbound observation. |
| Mean stopped queue | $S/T$ for requested horizon $T$, rounded to 4 decimals | Lower is favorable. It averages the total inbound queue over time. |
| Completed trips $E$ | Sum of SUMO arrived-at-route-end events by the horizon | Higher is favorable when other scenario factors match. |
| Throughput | Browser computes $3600E/T$ veh/h | Higher is favorable. This is completion rate over the horizon, not input demand or junction capacity. |
| Inserted/departed | SUMO departure events; runner tracks inserted_vehicles internally | Distinct from scheduled entries. Not a results-table metric. |
| Vehicles on network | Number of tracked simulation records in the replay frame | Current displayed network population, not queue length. |
| Incomplete scheduled trips | $N-E$ in offline evaluation | Includes vehicles never inserted. A vehicle still driving at the horizon is not completed. |
| Peak queue, stopped and wait from footage | Max simultaneous sampled upstream stationary tracks, max stationary tracks, total observed stationary time per approach | Display measurements of image evidence, not SUMO's aggregated metric or a camera physical queue length. |
| Percentage difference | $100(M-F)/F$ if corresponding metrics exist and $F\ne0$ | Negative favors Mamdani for stopped time and mean queue. Positive favors it for completions and throughput. |

LiveViews.tsx displays numbers with up to two decimal places and em dashes for null. The pair table preserves direction of the difference rather than labeling its raw sign as improvement. Exact equality gives Tie. If baseline is zero, a difference and winner may still be displayed but percentage is unavailable. Missing values yield no comparison for that metric. Identically zero queues or throughput can be valid, while stopped time per arrival for zero schedules is undefined. The chart scales stopped-time bars to the maximum available value. There is no simulator maximum-queue result, per-trip travel-time delay against free-flow travel time, or final per-vehicle waiting summary in the public simulation result. Body stop, slow motion and waiting forced outside the network are distinct.

The offline evaluation tools distinguish scheduled, inserted, incomplete, and in-network-at-end counts. If I vehicles were inserted, in-network-at-end is I-E and never inserted is N-I. Occupied steps count simulator ticks with at least one zone occupant and peak occupancy is the maximum simultaneous zone count. These are diagnostics, alongside admitted movements, phase durations and safety failure reports. The experimental fairness evaluation also records inbound presence seconds, largest service ages, admission share (directional admissions divided by all admissions) and admissions per present minute (60 times directional admissions divided by its presence seconds). These denominators may be undefined, and tie counts or approach service ages alone cannot establish individual fairness.

Vision diagnostic metrics are a different family. Mean detection or tracking latency is 1000 times that stage's total seconds divided by sampled frames, and effective processing fps is sampled frames divided by total wall seconds including decode, output and verification. The worker tracks memory using process resident set size and records peak device allocation on CUDA. Stage timings and warning fields explain runtime and fallback, while class counts reflect track IDs by reported class.

### Worked example 9 · Compare observed simulation outputs

Illustrative matched scenario with 40 scheduled arrivals and horizon 120 s. Suppose Fixed-Time produces 760 stopped vehicle-seconds and 11 completions, Mamdani 640 and 13. Stopped seconds per arrival are 19 and 16; mean queues are 6.3333 and 5.3333. Throughput is 330 and 390 veh/h. Incomplete counts are 29 and 27. The stopped-time difference is −3 s/arrival or −15.79%, and completed trips differ by +2, +18.18%. A throughput normalization does not mean 390 vehicles actually passed. The higher speed of the browser playback does not alter any of these numbers.

## 17 Backend and API

FastAPI entry point backend/backend/main.py::create_app wires router groups under /api/v1. Its lifespan initializes one SimulationService and one AnalysisService, then shuts them down through a thread-pool helper. RequestValidationError and domain BackendError become a typed error envelope. Unexpected errors are logged and yield a generic 500. Default Cross-Origin Resource Sharing (CORS) allows loopback HTTP origins with optional ports, GET and POST and allowed content/idempotency headers. TRAFFIC_CORS_ORIGINS adds explicit extra origins. Requests remain local in the intended setup. There is no authentication, persistent jobs database or deployed queue broker.

**Diagram 11 · Job lifecycle**

~~~mermaid
stateDiagram-v2
  [*] --> Queued: Accepted POST
  Queued --> Running: Worker starts
  Queued --> Cancelled: Cancel before start
  Queued --> Failed: Worker setup error
  Running --> Succeeded: Valid finished output
  Running --> Failed: Engine or validation failure
  Running --> Cancelled: Cancellation
  Succeeded --> [*]
  Failed --> [*]
  Cancelled --> [*]
~~~

Queued means accepted. Each service has a single worker and a lock-protected registry. A running job can return progress as a fraction. Simulation checks cancellation between major setup stages and ticks and waits for worker cleanup in the cancel endpoint. Video cancellation marks the state and terminates a running subprocess, cleaning unsuccessful artifacts. On terminal state a repeat cancellation returns that state. Completed simulation outputs stay in process memory. One server instance may run one analysis worker concurrently with one simulation worker. Two simulations in a comparison are separately queued. Progress is based on simulated/decoded time and does not predict exact completion wall time.

Video uploads are read in 1 MiB chunks into per-job temporary directories using an internal input name. Invalid files are removed. The worker sends JSON progress lines to its parent. pipeline.run stages exports into a new directory, writes metadata, fully decodes the finished video to verify count and timeline, then publishes by directory rename. Input and temporary calibration copies are removed after work. Completed output directories survive the server's session. The report JSON stores video metadata, checkpoint and environment, class/track summary, timings, warnings, optional calibration and measurements. The API status returns a much smaller typed summary. The in-page annotated player is rendered in the calibrated-measurements section. An uncalibrated run still offers the annotated download. Status unique_vehicles is ID count. The whitelist protects artifact paths. Content-Disposition defaults to attachment and inline playback can request inline=true.

SimulationService accepts an optional Idempotency-Key of 1–128 chars. Repeating an identical request with the same key returns its original queued acknowledgment and ID. A changed request with the same key returns 409. Completed replay is paginated 100 frames per page, with an optional decimal offset cursor up to eight characters, a null end and 422 for invalid offsets. Zero is the initial frame. State responses use source="backend" and status as a discriminator. Queued and cancelled need the ID. Running has nullable progress, succeeded has result, failed has error. A worker failure can be HTTP 200 on the status read with status failed. An admission failure may be an HTTP 4xx or 503.

A uniform reference for product endpoints follows. Each path is relative to /api/v1. Swagger UI at /docs, ReDoc at /redoc and /openapi.json are framework documentation routes outside this prefix. There is no separate health endpoint, background websocket, calibration database or standalone metrics-write endpoint.

| Method and route | Request | Success | Typical other statuses and caller |
|---|---|---|---|
| POST /simulations | SimulationRequest JSON and optional Idempotency-Key | 202 queued with ID | 404 missing video, 409 unready/ineligible video or idempotency conflict, 422 schema/settings/evidence mismatch, 503 missing SUMO/netconvert or shutdown. LiveSimulation via useLiveWorkspace. |
| GET /simulations/{job_id} | Path ID, no body | 200 simulation status and result if succeeded | 404 missing job. Workspace hook and Dashboard indirectly. |
| POST /simulations/{job_id}/cancel | Path ID, no body | 200 current simulation status | 404 missing job. JobCards through workspace hook. |
| GET /simulations/{job_id}/replay | Path ID and optional cursor query | 200 source, run_id, frames and next_cursor | 404 unknown ID, 409 run not succeeded, 422 invalid cursor. LiveReplay through loadReplay. |
| POST /comparisons | fixed_run_id and adaptive_run_id JSON | 200 source, runs IDs, network, demand, duration, seed and fixed/adaptive metrics | 404 missing job, 409 incomplete or mismatch, 422 invalid body or same ID. Results via workspace hook. |
| POST /analysis-jobs | multipart video part, optional JSON string calibration and output_height 720/original | 202 queued video status | 400 empty upload, 413 too large, 415 wrong extension, 422 bad form/calibration, 503 shutting down. RecordedAnalysis. |
| POST /analysis-jobs/calibration/validate | form field calibration containing JSON text | 200 {"valid":true} | 422 invalid or missing calibration. CalibrationEditor. |
| GET /analysis-jobs/{job_id} | Path ID, no body | 200 video status and summary when complete | 404 unknown job. RecordedAnalysis. |
| POST /analysis-jobs/{job_id}/cancel | Path ID, no body | 200 video status | 404 unknown job. RecordedAnalysis. |
| GET /analysis-jobs/{job_id}/artifacts/{name} | Path ID and whitelisted filename, optional inline | 200 bytes, possibly 206 range playback | 404 missing/unready artifact, 422 invalid query. Video/download links. |

**Representative JSON.** A full valid manual request uses all required keys, including null analysis_job_id. A video request replaces null with a completed analysis ID and sends exactly its accepted directional rates plus user-filled omissions.

~~~json
{
  "network_id": "junction-v1",
  "demand": {"north": 300, "south": 300, "east": 300, "west": 300},
  "seed": 42,
  "duration_s": 120,
  "controller": {"kind": "fixed_time", "plan_id": "plan-v1"},
  "analysis_job_id": null
}
~~~

~~~json
{"source":"backend","id":"example-fixed","status":"queued"}
~~~

~~~json
{"source":"backend","id":"example-fixed","status":"running","progress":0.5}
~~~

~~~json
{"source":"backend","run_id":"example-fixed","next_cursor":null,"frames":[{"time_s":0,"signals":{"north":"green","south":"red","east":"red","west":"red"},"vehicles":[]}]}
~~~

The replay shape above is a compact schema example. An actual 120 s run returns many frames and a next cursor on its first page. A vehicle record contains vehicle_id, approach, turn, x_m, y_m and heading_deg. Signals require four compass keys. A comparison uses {"fixed_run_id":"example-fixed","adaptive_run_id":"example-adaptive"} with actual IDs. A failed status adds "error", while the immediate HTTP error uses just the error envelope.

~~~json
{"error":{"code":"sumo_unavailable","message":"SUMO or netconvert is unavailable. Check SUMO_HOME and restart the backend."}}
~~~

~~~json
{"source":"backend","id":"example-video","status":"succeeded","result":{"duration_s":3.0,"unique_vehicles":1,"observed_demand":{}}}
~~~

A compact comparison response uses this structure, with metrics and demand from the balanced audit pair and shortened illustrative IDs.

~~~json
{
  "source": "backend",
  "runs": {"fixed_run_id": "example-fixed", "adaptive_run_id": "example-adaptive"},
  "network_id": "junction-v1",
  "demand": {"north": 300, "south": 300, "east": 300, "west": 300},
  "duration_s": 120,
  "seed": 42,
  "fixed": {"mean_stopped_s": 20.9474, "mean_queue_vehicles": 6.6333, "exited_vehicles": 14},
  "adaptive": {"mean_stopped_s": 23.0237, "mean_queue_vehicles": 7.2908, "exited_vehicles": 13}
}
~~~

The earlier video example is illustrative and uncalibrated, meaning the worker can succeed without supporting a simulation input. Calibrated success appends traffic_measurements and demand_exclusions. The artifacts endpoint may publish a calibration file even if an older metadata-only version did not calculate demand.

## 18 Frontend

- **Entry and layout.** frontend/index.html sets the browser title and favicon. src/main.tsx mounts App, holds the file and preview URL, renders the active view and shared sidebar. src/nexus.svg is the junction logo in both browser surfaces. CSS establishes the existing light palette, desktop sidebar and mobile bottom navigation.
- **State.** React hooks hold local controls and request state. useLiveWorkspace.restore validates usable pieces of browser state by endpoint. Session storage tracks video job ID and simulation batch/latest references under existing compatibility keys. Calibration uses local storage and survives tab closure. These stores do not contain simulation physics, authentication or an archived job database.
- **Transport.** api/client.ts wraps browser fetch, validates requests and responses with api/contracts.ts, and raises the structured backend error message. Endpoint is VITE_TRAFFIC_API_URL or http://127.0.0.1:8000/api/v1. Response failures, unavailable engines, disconnected backends and corrupted wire data have separate messages. An obsolete demo preference is unused.
- **Polling.** Simulation status normally polls every 650 ms, backs off on transient errors, and stops after three errors or a missing run. An abort controller prevents obsolete responses on refresh. Video status normally uses 750 ms on active jobs and retries transient failure after 2 s. Comparing a pair is an HTTP request after both succeed. Polling timers are browser concerns. The backend continues accepted work when switching pages.
- **Replay.** LiveReplay requests sequential pages through replay.ts::loadReplay, which rejects wrong run IDs, duplicate IDs in a sample, nonmonotonic timestamps and repeating/nonterminating cursors. It warns about missing coverage. Playback uses requestAnimationFrame elapsed wall time and 0.5×/1×/2×/4× multipliers. Hiding the document pauses it. Scrubbing pauses and sets a time directly. Restart seeks the beginning. The latest recorded frame at or before the time sets lights. Positions interpolate only between close observations with gaps ≤0.35 s, a matching vehicle and movement ≤15 m/s × interval. Heading takes the shortest angular difference. Large or absent jumps hold the last pose. Reduced-motion preference disables interpolation and suppresses applicable CSS animation.
- **Projection.** projectVehicle shifts the front bumper backward by 2.25 m along heading, scales by 4.5 SVG units/m and centers at (150,150). For heading $\theta$ clockwise from north, $x'=150+4.5(x-2.25\sin\theta)$ and $y'=150-4.5(y-2.25\cos\theta)$ after interpolation. It returns angle $\theta-180^\circ$ for the car sprite. Junction.tsx crops rendering outside its compact scene while frame counts can include vehicles outside the visible crop. Current trajectories originate in the API. Internal demo render support and routes.ts remain available for development and test dependencies.
- **Results.** LiveViews.tsx has the three live view components, metric labels, job cards, table, graphical bars and replay controls. live.ts supplies typed roles, presets, rate restoration and signed delta with winner. It does not run the controllers.
- **Accessibility and branding.** Heading order, navigation aria-current, keyboard focus, labeled progress and scrub option, signal labels, error alerts and status semantics support interaction. TeamCredits.tsx exposes a button with aria-expanded/controls, toggles a nonmodal credits panel, dismisses on outside interaction or Escape and restores the trigger focus on Escape. It shows the three team members and class inside the panel. This audit tested interaction and responsive widths, not full accessibility conformance.

## 19 Project tree

Application and viva evidence below. Dependency directories, caches, environments and generated outputs are omitted.

~~~text
Nexus/
  README.md, PRODUCT.md, DESIGN.md, AGENTS.md
  frontend/
    index.html, package.json, package-lock.json, tsconfig.json, vite.config.js
    src/
      main.tsx, LiveViews.tsx, useLiveWorkspace.ts, live.ts
      RecordedAnalysis.tsx, CalibrationEditor.tsx
      Junction.tsx, replay.ts, routes.ts, demo.ts
      TeamCredits.tsx, nexus.svg, style.css, vite-env.d.ts
      api/                   client.ts, contracts.ts
    docs/                    wire schema, workflow and historical planning
    tests/                   api.test.mjs, live.test.mjs, trace.test.mjs
  backend/
    requirements.txt, requirements-vision.txt, README.md
    models/                  local model checkpoint
    backend/
      main.py
      core/                  config.py, exceptions.py
      api/routers/           analysis.py, simulations.py, comparisons.py
      schemas/               models.py
      services/              analysis_service.py, simulation_service.py,
                             comparison_service.py, video_demand.py
      vision/                __main__.py, engine.py, pipeline.py, calibration.py,
                             measurements.py, overlays.py
      controllers/           base.py, fixed_time.py, fuzzy.py, safety_supervisor.py,
                             retention.py, fair_selection.py
      sumo/                  network.py, runner.py, decision_trace.py
      traffic/               generator.py
      metrics/               collector.py
      evaluate.py, evaluate_retention.py, evaluate_fair.py, trace_pair.py
    docs/
      demo/                  daytime/nighttime calibration and checked events CSV
      evaluation/            baseline experiment report and JSON
      fair_evaluation/       experimental comparison evidence
      backend-planning/      historical plans/audits
      PHASE_4_1_COLAB.ipynb, PHASE_4_1_RECORDED_VIDEO.md
      PHASE_4_2_CAMERA_MEASUREMENT.md, NIGHTTIME_VALIDATION.md
      PHASE_3_2A_RETENTION.md, PHASE_3_2B_FAIR_SELECTION.md, retention_results.json
      DECISION_TRACING.md, DEMONSTRATION.md, SYSTEM_ARCHITECTURE.md
      VERIFICATION.md, VIVA_GUIDE.md
    tests/                   test_api.py, test_sumo.py, test_controllers.py,
                             test_decision_trace.py, test_fair_selection.py,
                             test_retention.py, test_traffic_measurements.py,
                             test_video_pipeline.py, test_video_jobs.py,
                             test_video_demand.py
  NEXUS_COMPLETE_VIVA_GUIDE.md
~~~

| Group | Entry point, dependency and viva priority |
|---|---|
| frontend/index.html and main.tsx | Vite resolves the module entry, which mounts the React workspace. Show for page routing and branding. |
| frontend/src/LiveViews.tsx and useLiveWorkspace.ts | Views delegate data retrieval, submission, recent job storage and comparison orchestration to a hook. |
| frontend/src/RecordedAnalysis.tsx and CalibrationEditor.tsx | Capture and submit geometry and video, poll worker, review artifacts and pass scenario data. Show the handoff. |
| frontend/src/api/client.ts and contracts.ts | Fetch and Zod. Schemas align with Python wire data and are exercised by tests. |
| frontend/src/live.ts, replay.ts and Junction.tsx | Presets and delta, replay validation and projection, plan drawing. Show why playback is a visualization. |
| frontend/src/demo.ts and routes.ts | Internal synthetic trace code and SVG route utilities retained for tests/compatibility. |
| frontend/src/TeamCredits.tsx, style.css, nexus.svg | Credits popup, presentation rules and junction symbol. vite-env.d.ts exposes Vite types. |
| frontend/vite.config.js, tsconfig.json, manifests | Tailwind plugin, strict ES2022 TypeScript configuration, build scripts and locked packages. |
| backend/backend/main.py and core | Uvicorn imports app. FastAPI creates service state. Settings locate SUMO/netconvert. exceptions.py supplies domain error values. |
| backend/backend/api/routers and schemas/models.py | Validate and serialize analysis, simulation, comparison and replay requests. |
| backend/backend/services | Worker lifecycle, in-memory simulation and replay, video subprocess and demand validation. Show assess_demand and compare_runs. |
| backend/backend/vision | Run as python -m backend.vision. pipeline.run orchestrates, Engine loads models, calibration validates geometry, TrafficMeasurements.update decides events, overlays draws cues. |
| backend/backend/sumo/network.py and runner.py | Generate network/routes, supervise process and step through TraCI. No hand editing of generated network required. |
| backend/backend/controllers | Base interface, fixed timing, _FuzzyInferenceSystem and MamdaniFuzzyController, SafetySupervisor, experimental API policies. |
| backend/backend/traffic/generator.py and metrics/collector.py | Seeded schedule and stopped-time/completion formulas. Show for fairness. |
| backend/backend/evaluate*.py, trace_pair.py, sumo/decision_trace.py | Offline experiments and explanation utilities, distinct from ordinary browser use. Use new output locations if running them. |
| backend/docs and frontend/docs | Evidence, calibration, wire schema and earlier plans. Historical documents can describe settings or features that changed. |
| Requirements and backend/models | Core server, media dependencies and local checkpoint. The directory can need fresh setup. |
| backend/tests and frontend/tests | Assertions run through pytest and npm test. Review test scope in section 22. |

Empty __init__.py files establish packages. Calibration files are used when appropriately supplied. The root does not require a bespoke startup script.

## 20 Installation

Use Windows, Python 3.12, Node.js 24 with npm, a recent Chromium-based browser and SUMO 1.28.0 including netconvert. The intended setup can run on CPU. Initial dependency and model acquisition requires internet access. Use the actual install locations on the lab machine. Set up an independent environment if reusing a colleague's project.

**From the Nexus root in PowerShell**

~~~powershell
Set-Location backend
python -m venv .venv
$nexusPy = (Resolve-Path '.venv/Scripts/python.exe').Path
& $nexusPy -m pip install -r requirements.txt
& $nexusPy -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
& $nexusPy -m pip install -r requirements-vision.txt
New-Item -ItemType Directory -Force models | Out-Null
$env:SUMO_HOME = 'C:\Program Files (x86)\SUMO'
& "$env:SUMO_HOME/bin/sumo.exe" --version
& "$env:SUMO_HOME/bin/netconvert.exe" --version
~~~

Place the provided YOLO11n checkpoint at backend/models/yolo11n.pt. A fresh machine can obtain the official yolo11n.pt checkpoint from the Ultralytics assets release v8.3.0 if the project copy is absent. Verify by running Get-FileHash models/yolo11n.pt -Algorithm SHA256 from backend. Expected and locally observed hash is 0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1. The audit reused the existing matching file during runtime verification and the fresh CPU preflight. [Official model asset](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt)

From Nexus/frontend run npm.cmd ci to install locked frontend packages. This keeps the package versions in the manifest and lockfile.

**Start backend from Nexus/backend**

~~~powershell
$env:SUMO_HOME = 'C:\Program Files (x86)\SUMO'
$env:TRAFFIC_MODEL = (Resolve-Path 'models/yolo11n.pt').Path
$env:TRAFFIC_VISION_DEVICE = 'cpu'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
~~~

**Start frontend from Nexus/frontend in a second terminal**

~~~powershell
$env:VITE_TRAFFIC_API_URL = 'http://127.0.0.1:8000/api/v1'
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
~~~

Open http://127.0.0.1:5173/. The API docs are http://127.0.0.1:8000/docs and the schema is http://127.0.0.1:8000/openapi.json. These are the standard setup ports and the API default points to 8000. If occupied, choose free ports and change the frontend API URL. The audit ran isolated ports 5181/8011 to preserve the earlier instance. Start from backend because it contains the inner Python package.

~~~powershell
# Backend tests, from Nexus/backend
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp="$env:TEMP/nexus-local-tests" tests

# Frontend tests and build, from Nexus/frontend
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
~~~

Choose a fresh pytest temporary path if the shared one has a permissions problem. Set TRAFFIC_MODEL and TRAFFIC_SMOKE_VIDEO to absolute paths for the optional model smoke test. Use an MP4 showing tracked vehicles. The static production build is emitted to frontend/dist by default and needs an HTTP server plus a reachable API. Set the API URL before building if changing it and permit any nondefault frontend origin in backend settings.

| Symptom | Check and recovery |
|---|---|
| Could not import backend | Use the installed Python environment and start from Nexus/backend. |
| SUMO or netconvert unavailable | Set SUMO_HOME or correct PATH, remove a stale SUMO_BINARY override and restart. Missing tools return 503. |
| Backend unreachable or wire data incompatible | Check port, /api/v1 suffix, CORS and matching app copies. Open /openapi.json to check route availability. |
| Python dependency conflict | Use a fresh venv and install the core, Torch pair and vision pins. |
| Model missing | Check TRAFFIC_MODEL, hash and .pt extension. Ensure vision dependencies are installed in the worker interpreter. |
| CUDA probe failure | Use CPU explicitly. The recorded warning identifies a failed GPU probe. |
| Preview or media rejection | Use an H.264 MP4 with supported dimensions and duration. Select the correct upright camera calibration. |
| Old job missing after restart | Jobs live in the server session. Run again, or show exported historical evidence clearly as such. |
| Video has no eligible approach | Read the exclusion. Choose manual input or a different calibrated clip with sufficient visible crossings. |

## 21 Demonstration

### A · Manual traffic

1. Start both services. On Dashboard say, “The homepage checks the server for previous successful run summaries. The illustration introduces the junction.”
2. Open Simulation and choose **Balanced Traffic**. Check $300,300,300,300$ veh/h in N/S/E/W order, seed 42, duration 120 s. Select Fixed-Time and **Run SUMO** for one run, or **Compare controllers** to submit both regardless of the single-run selector.
3. Watch the status cards. Choose a successful replay and press Play. Observe North starting green, a vehicle stopping before admission, and amber/all-red around a transition. Pause, move the slider and restart. Say, “The browser displays server-recorded poses and signals.”
4. Open Results. Explain the denominator and signed differences. At seed 42 for 120 s the audit observed these matched API results.

| Scenario and metric | Fixed-Time | Mamdani |
|---|---:|---:|
| Balanced, stopped s/arrival | 20.9474 | 23.0237 |
| Balanced, mean queue | 6.6333 | 7.2908 |
| Balanced, completed trips | 14 | 13 |
| North–South Heavy, stopped s/arrival | 25.0740 | 23.0200 |
| North–South Heavy, mean queue | 10.4475 | 9.5917 |
| North–South Heavy, completed trips | 13 | 14 |

5. Return to Simulation and choose **North–South Heavy** (600/540/180/180), seed 42 and duration 120 s. Compare. Point out how the policy can respond to uneven queues. The balanced example is a counterexample to universal improvement.

### B · Recorded-video traffic

1. Use 16480297_3840_2160_24fps.mp4 beside the project on this machine. This is the daytime overhead 13.805 s clip. Its SHA-256 is 967089b3921c1ed77bfcc20a8c0a691223506432565c5418fd7253903db98b7f.
2. In Video Analysis choose the MP4 and seek to a clear preview frame. Open Camera calibration, capture a frame to inspect the geometry and import backend/docs/demo/overhead-intersection.calibration.json. Inspect the East counting gate, then select **Validate and save**.
3. Check **Use saved calibration for this clip**, keep 720p export and select **Analyze MP4**. Review the annotated player, measurements and downloads. JSON Lines (JSONL) frame observations are one JSON object per sampled frame. In the annotated MP4, arrows on the gates show the positive direction and sample timestamps identify when the latest measurement applies. The review table suppresses misleading numeric zeros when an approach has no observed tracks or is unconfigured.
4. Using default cropped 640 inference on CPU at 5 Hz, the audit run took 48.25 s of worker wall time. It observed 23 IDs, 69 valid samples, zero invalid sampled timestamps and two confirmed East entries, giving 527.91 veh/h. N and S lacked tracks, and W had no confirmed entry. The older 960-profile demo produced 20 IDs. Report only the rates that the current run admits.
5. Select **Use in simulation**, leave East read-only and enter 120 veh/h for N, S and W. Say, “East came from the clip. The other three rates are scenario assumptions.” Use seed 42, 120 s, Compare controllers. The audit verified 18.9871 vs 15.6032 stopped s/arrival, 4.9050 vs 4.0308 mean queue, and 11 vs 13 completed trips for this pair. These are simulation outputs. If the analysis excludes every rate, show the reasons and use manual demand.
6. Inspect both replays and Results. Explain how the new seeded schedule differs from playing the recorded traffic.

**Backup.** Prepare the analysis ahead of time, keep the API running and download important evidence. If the video dependency fails, demonstrate manual input. If SUMO fails, show its error, fix its local setup or explain saved evidence with its context. There is no in-app synthetic fallback.

### C · Source explanation

1. Open backend/backend/controllers/fuzzy.py::_FuzzyInferenceSystem.evaluate and _infer. Explain 4/4/8, min/max/centroid and the 6 s base.
2. Open backend/backend/sumo/runner.py::_step and controllers/safety_supervisor.py::try_grant_admission. Explain the policy and authorization boundary.
3. Open backend/backend/vision/engine.py::Engine.process and vision/measurements.py::TrafficMeasurements.update. Distinguish a box, ID and crossing.
4. Show services/video_demand.py::assess_demand and ::validate_video_demand. Calculate 527.91 and explain omitted directions.
5. Show traffic/generator.py::TrafficDemandGenerator.generate_schedule and services/comparison_service.py::compare_runs. Point to metrics/collector.py::compute for denominator choices.
6. Show frontend/src/replay.ts::sampleReplay if asked about animation, or frontend/src/LiveViews.tsx::Comparison for the display metrics.

## 22 Verification

The current source was exercised with separate temporary outputs and ports and unmodified tests. The completed post-cleanup baseline was 152 backend and 26 frontend passes. The audit reproduced the totals.

| Check performed for this audit | Outcome |
|---|---|
| Full backend suite with pretrained model smoke fixture and SUMO | 152 passed, 0 failed, 0 skipped in 181.46 s. One existing Starlette TestClient deprecation warning about httpx with a recommendation for httpx2. |
| Frontend Node suite | 26 passed, 0 failed, 0 skipped. |
| TypeScript and production build | Passed. Third-party Lucide module directive and Zod pure-comment warnings, plus build notice for a temporary output directory outside the repo. |
| Playwright in Chrome on isolated services | All four pages at 1440 and 390 CSS pixels, no document overflow, credits interaction, legacy demo preference ignored, balanced and uneven manual comparisons, a real calibrated upload, a video-based comparison, and a separate single manual run with play, pause, resume, restart, scrub and speed controls. No unexpected network or console errors. |
| Direct HTTP checks | Balanced and heavy 120 s pairs and the video-based 120 s pair succeeded. Analysis and t=0 replay data matched documented shapes. |
| Fresh environment checks | In standalone temporary locations, npm ci and a production build succeeded, and a fresh Python venv installed core requirements, imported Nexus Backend and discovered SUMO/netconvert. The prescribed CPU Torch pair and vision requirements also installed and passed the calibrated clip preflight with the existing checkpoint at image size 640. |
| Computation checks | Three fuzzy examples evaluated by actual controller code. All eight external lane lengths obtained from freshly compiled XML. Model and daytime footage hashes verified. |
| Verification limits | Local scripted checks. Physical devices, multiple browsers, full accessibility conformance, statistical detector accuracy, and deployment-grade signal safety have separate validation requirements. |

Key tests in beginner language:

- test_sumo.py compiles all 12 routes and runs close-following trajectories. It checks engine observations, replay and reservation constraints using real SUMO.
- test_controllers.py checks controller behavior and the supervisor. test_decision_trace.py checks that tracing records decisions without affecting the result.
- test_retention.py and test_fair_selection.py exercise experimental API-only policies under selected queues and service ages.
- test_api.py uses requests to check response schemas, a real pair, replay, cancellation, shutdown, cleanup, idempotency, validation and missing SUMO.
- test_traffic_measurements.py covers directed crossings, deduplication and stationary episodes. test_video_pipeline.py covers timestamps, scaled export, filtering, dim track association and optional real model inference.
- test_video_demand.py rejects unreliable or modified input and checks provenance. test_video_jobs.py exercises job handling with controlled inputs.
- Frontend api.test.mjs checks validation and transport. live.test.mjs checks replay pagination, statistics and video fields. trace.test.mjs exercises the retained synthetic trace utility independently of the live app.

Historical reports citing 149 or 61 passes have earlier or narrower scope. The previous browser verification also tested a backend with a missing SUMO executable and confirmed the expected 503 and lack of fallback replay. This audit reran that error path in the backend suite.

## 23 Limitations

| Limit | Why it matters | Possible future work |
|---|---|---|
| One idealized one-lane junction and exclusive vehicle admission | Limits geometric realism and throughput. Network performance or mixed lane behavior cannot be inferred. | Import measured network geometry, code verified lane movements, then repeat matched experiments. |
| Fixed rates and assumed turn proportions | Short footage rates omit bursts, vehicle mix, signals, turning intent and queues outside the view. | Longer labelled clips, time-dependent arrival models and calibrated turn observations. |
| Fixed image geometry | Camera motion, cropping or a different viewpoint changes the meaning of coordinates. | Add registration or camera health checks, and calibrate new cameras independently. |
| Occlusion, lighting and general pretrained weights | Detector and tracker can miss, split or swap vehicles, especially at night. | Use representative local labels to measure performance by direction, lighting and class before testing alternatives. |
| Short observation and simple eligibility gates | Scaling two events can look precise despite weak coverage. Gates support admission rather than a statistical confidence claim. | Longer samples, uncertainty bounds, precision/recall with complete event annotation and robust track diagnostics. |
| Image-space stationary estimate | Bounding box movement and perspective affect the anchor. It provides neither calibrated physical speed nor true road-space queue distance. | Survey road points and validate a geometric transform or use other sensors. |
| CPU and offline workflow | Video work can take longer than the source duration. The worker encodes then verifies the whole output. | Profile independent stages and compare accuracy/runtime on more clips. |
| Fixed fuzzy sets and rules | Membership breakpoints and policy are human-designed for this example. Adaptiveness covers decisions, not learning. | Test sensitivities, alternatives or offline tuning on held-out scenarios. |
| No hard starvation deadline under browser policy | Long competing wait biases the score, and a reservation or clearance can defer any intended change. | Evaluate service-age guards and prove bounded behavior under explicit conditions. |
| In-process jobs and session-scoped storage | Restart loses references and job outputs. Larger runs require replay memory and separate workers for concurrency. | Persistent metadata/object storage, retention limits and asynchronous queue infrastructure. |
| Local research system | Real signals need authority, hazard analysis, sensor failures, timing design and safety certification. | Independent simulation, hardware-in-the-loop, and authorized deployment validation with fail-safe controls. |

The educational objective remains reproducible: students can explain the detector/tracker/geometry chain, follow a real step loop, calculate fuzzy decisions and defend a controlled comparison.

## 24 Question bank

Practice the short answer first. Then explain the mechanism, give a number or a counterexample, and name the implementation boundary. The follow-up notes after question 165 show how to handle deeper challenges.

### Basic project and AI

1. **What is Nexus?** A local application for measuring aspects of recorded traffic and comparing two signal policies on the same simulated junction.
2. **Why did we build it?** To study adaptive timing under controlled arrivals and make each step from observations to results explainable.
3. **Why can a fixed signal waste time?** It can hold green for an empty road while another has stopped cars.
4. **Where exactly is the AI?** YOLO11n uses learned weights to locate vehicles. Mamdani uses symbolic fuzzy rules for signal decisions. ByteTrack performs motion-based association as part of the perception pipeline.
5. **Is SUMO AI?** In Nexus it is a microscopic physical/behavioral simulation engine executing configured routes and signals.
6. **What did the team build?** The application, model integration, calibration and directional measurement, demand validation, scenarios, policies and safety orchestration, replay and comparison.
7. **How many production engines are available?** One, SUMO. Fixed-Time and Mamdani are policies within that engine.
8. **Why remove Demo Synthetic?** It was a separate illustrative browser simulation. The application now presents one consistent production path.
9. **Can recorded video control a physical signal?** The implemented handoff supplies scenario demand only. There is no physical signal connection.
10. **What is the difference between learning and adaptation?** Learning changes a model from data or feedback. This controller adapts its output to new observations using fixed rules.

### Vision fundamentals and YOLO

11. **What does resolution measure?** Pixel width and height, such as 1920 × 1080. It does not determine metres per pixel.
12. **What is a video frame?** One image at a presentation instant.
13. **What is fps?** Frames per second. Source, inference sampling and rendered replay rates have separate meanings.
14. **Classification versus detection?** Classification predicts a label. Detection also places a bounding rectangle for each candidate.
15. **Detection versus tracking?** Detection sees objects independently. Tracking links sightings through time.
16. **What does xyxy mean?** Left, top, right and bottom box coordinates.
17. **What does detector confidence mean?** A model score used for ranking and filtering. It should not be treated as a calibrated probability.
18. **What is IoU?** Intersection area divided by union area for two boxes.
19. **What does NMS do?** It suppresses overlapping duplicate candidates in a detection step using scores and overlap.
20. **Give a false positive and a false negative.** A reflection classified as a car is a false positive. A real car missed in shadows is a false negative.
21. **What is precision?** Correct matched predictions divided by all predictions, with a stated matching policy.
22. **What is recall?** Correct matched predictions divided by all labelled objects or events.
23. **What is inference?** Running the fixed model to produce predictions on new footage.
24. **Did you train YOLO?** We use a pretrained Ultralytics checkpoint. No Nexus training or fine-tuning was performed.
25. **What does YOLO stand for?** You Only Look Once.
26. **Why call it single-stage?** One learned forward network predicts boxes and classes without a separately proposed region stage.
27. **What does nano mean?** The name n identifies the compact model variant.
28. **Why select YOLO11n?** The compact detector supports local inference and a ready vehicle label set. A larger model could trade more compute for possible gains.
29. **What do backbone, neck and head do?** Extract features, combine feature scales, and predict object boxes and labels.
30. **Which classes survive?** Car, motorcycle, bus and truck.
31. **What detection threshold is used?** 0.10 by default. Tracking admission has separate 0.25 thresholds.
32. **What inference size is used?** 640 by default, with optional calibrated roadway crops.
33. **Why use roadway crops?** A small distant car occupies more model input pixels when the model sees a smaller road region. Geometry also filters off-road candidates.
34. **What happens to a crop-local box?** Add the crop offset to its coordinates and validate ownership in the upright source frame.
35. **Is export resolution inference resolution?** They are independent. The 720p cap scales output pixels, while inference uses original upright frame data or its crops.
36. **How often do you run inference?** At most the requested sampling rate and no faster than source fps. Default request is 5/s.
37. **Why is sampling timestamp-driven?** A frame index alone assumes constant spacing. Presentation timestamps describe recorded timing.
38. **When is GPU used?** On an auto/cuda request if the CUDA inference and suppression probe succeeds. Failure warns and uses CPU.
39. **What was the 14.23 ms result?** Mean detector timing of one Tesla T4 720p-export run. It excludes much of the end-to-end work and is not accuracy.
40. **How do you identify the exact weights?** The analysis report includes the checkpoint filename and SHA-256 digest.

### ByteTrack and calibration

41. **Why do we need ByteTrack?** To associate repeated detections so a path can yield one crossing and a dwell estimate.
42. **What does a Kalman filter contribute?** It estimates and predicts motion state, then adjusts using matched measurements.
43. **Why use low-score boxes?** Partial occlusion can drop confidence. A weak box may help maintain an established compatible track.
44. **What are the key tracker settings?** High 0.25, low 0.10, new 0.25, buffer 30, match threshold 0.8 and score fusion off.
45. **What does 0.8 mean here?** The configured matching cost threshold for a stage. It is not a minimum box IoU of 0.8 or the detector NMS threshold.
46. **Why did confidence fusion hurt?** At score 0.28, even IoU 1 gives a fused cost of 0.72, beyond the 0.70 confirmation cutoff.
47. **When is a track lost?** When association misses it under tracker rules. It can sometimes be recovered within the lost-update window.
48. **What is an ID switch?** The tracker carries an identity onto another vehicle.
49. **What is fragmentation?** A physical car gets different IDs over portions of its visible trajectory.
50. **Can a car be counted twice?** One ID can count once. Fragmentation can cause two separate IDs to count if each independently crosses validly.
51. **Why are all observed IDs not entries?** Some tracks never cross, and some cars may split into IDs or be missed.
52. **Why calibrate?** Boxes alone cannot say which inbound approach or line matters.
53. **What are normalized coordinates?** Image coordinates divided by width and height so positions range between 0 and 1.
54. **What point represents a vehicle?** The clamped bounding box bottom center approximates where it meets the road.
55. **What do north, south, east and west mean?** Operator-assigned incoming origins that map to simulation approach names.
56. **Why use disjoint polygons?** To assign each observation to one roadway and support an unambiguous crop owner.
57. **Why separate stop line and counting line?** A gate measures entries. The stop line classifies stationary sightings as queued upstream.
58. **How can you reverse counting direction?** Reverse the order of the two line endpoints.
59. **Why require a finite gate intersection?** Crossing an infinite extension beyond the intended lane should not count.
60. **What is the deadband?** A narrow signed-distance margin that reduces near-line jitter events.
61. **When does geometry continuity break?** On missing or invalid observations, excessive gap, changed approach or a path segment leaving the polygon.
62. **What does v1 calibration do?** Legacy metadata can load. The actual traffic measurement system requires v2.
63. **Can a different camera use the same calibration if aspect matches?** A matching aspect alone gives no assurance. Camera position, crop and road geometry must match.

### Traffic measurement and SUMO

64. **How is video demand calculated?** Eligible count times 3,600 divided by usable observed seconds, rounded to two decimals.
65. **Give a real rate example.** Two East entries over 13.638625 useful seconds give 527.91 veh/h.
66. **What makes an approach eligible?** Appropriate observation coverage, observed tracks and at least two confirmed entries consistent with the track total.
67. **Why is a short video uncertain?** Random variation and missed counts dominate small samples, then scaling magnifies them.
68. **What are the coverage thresholds?** At least 10 usable seconds and 90% duration coverage, at most 5% invalid sampled timestamps, plus internal consistency checks.
69. **What does an actual zero demand field do?** A manual zero causes that direction to schedule no arrivals.
70. **Why not fill an unobserved approach with zero?** Missing evidence does not establish that no cars arrive.
71. **How do you measure stationary time in the video?** Track bounded displacement from an anchor and integrate the qualifying observed interval.
72. **What is the default stop rule?** Radius 0.003 image diagonals, dwell 1 s and continuity gap 0.75 s.
73. **Why can you not say the camera measured speed?** The camera uses image coordinates without a surveyed ground mapping or validated metres scale.
74. **What found demand in the latest daytime audit?** East alone. N and S had no observed tracks and W had zero confirmed ingress.
75. **What found demand in the improved night run?** South, East and West. North remained unsupported by counted entries.
76. **Was the nighttime accuracy 6/19 for the entire clip?** Six matches belong to four manually checked windows and the restricted four-wheel criteria. The whole clip has no comprehensive ground truth.
77. **What does SUMO stand for?** Simulation of Urban MObility.
78. **Microscopic versus macroscopic?** Microscopic follows individual vehicles. Macroscopic describes aggregate quantities such as density and flow.
79. **Which object is a directed road segment?** An edge. A lane is a strip within it and a connection joins lanes.
80. **What is the current intersection geometry?** Four 100 m source axes, a central traffic-light node and one inbound/outbound lane per approach.
81. **How long is a compiled external lane?** 92.80 m with the audited SUMO 1.28.0 compilation.
82. **What turns are supported?** Left, straight and right from each of four directions, 12 movements total.
83. **What is the car's configured size?** 4.5 m long, 1.8 m wide, minimum gap 2.0 m.
84. **What is the modeled speed limit?** 11.11 m/s on the explicit road edges, with that maximum for the car type.
85. **Did you tune the car-following model?** The project sets vehicle parameters and relies on SUMO's vehicle behavior. It does not explicitly select a custom car-following algorithm.
86. **How are arrivals generated?** Independent seeded exponential gaps with mean $3600/r$ seconds for rate $r$.
87. **What happens when a car is due but the lane is full?** SUMO may defer insertion. Scheduled arrival and actual insertion are distinct.
88. **Are simulated turns measured from the footage?** They come from a deterministic balanced turn sequence.

### TraCI, Fixed-Time and fuzzy logic

89. **What does TraCI stand for?** Traffic Control Interface.
90. **How is it connected?** Python starts SUMO with a local port and opens a TraCI connection to that process.
91. **How long is a simulation step?** 0.1 s of simulated time.
92. **How are measurements obtained efficiently?** A junction context subscription returns vehicle variables, and a simulation subscription returns lifecycle events.
93. **How does TraCI change signals?** It sends a validated state string via setRedYellowGreenState for center when the required state changes.
94. **What does vehicle.resume do here?** It releases a leader from its programmed approach stop after a reservation.
95. **What gets checked for every step?** Cancellation, arrivals/departures, collision/teleport reports, occupants, reservation and traffic observations.
96. **How does the runner clean up?** Close TraCI, reap or kill SUMO, and remove its temporary files.
97. **What is the fixed approach order?** North, South, East, West, repeat.
98. **How much fixed green?** Requested duration 12 s. Upstream clearance deferral can lengthen actual green.
99. **What are amber and all-red timings?** 3 s amber, minimum 2 s all-red plus any extra clearance requirement.
100. **Nominal fixed cycle length?** 68 s for four 17 s phases with no deferral.
101. **Why might balanced traffic suit Fixed-Time?** Predictable rotation divides service opportunities without relying on noisy instantaneous queues.
102. **What is a crisp input?** An exact observed value, e.g. a stopped count of four.
103. **What is a fuzzy degree?** A 0–1 fit to a defined linguistic set.
104. **Is a degree a probability?** “Queue is medium to degree 0.25” describes category fit, independent of random outcome likelihood.
105. **What does fuzzification do?** Evaluates membership curves for a crisp input.
106. **What is a rule antecedent?** The IF conditions, such as active queue HIGH and competition LOW and wait SHORT.
107. **What is a rule consequent?** A target fuzzy output label, such as LONG extension.
108. **How are AND and OR represented?** This rule base uses min for AND. Max is a common fuzzy OR and is used here to combine consequents.
109. **What is implication?** Clip each output membership to the rule firing strength.
110. **What is aggregation?** Take the maximum across clipped rule outputs at each output value.
111. **What is centroid defuzzification?** Divide the first moment of the aggregated set by its area.
112. **What does the integration grid do?** Samples set membership at fixed points and approximates integrals by trapezoids.
113. **How is fuzzy logic different from reinforcement learning?** Fuzzy Nexus evaluates hand-authored graded rules. Reinforcement learning would optimize a policy from reward feedback.
114. **Why Mamdani over Sugeno?** Linguistic output shapes are directly teachable and interpretable. Sugeno could be faster, but this project does not benchmark it.
115. **Does Mamdani update itself during a run?** The signals respond to observations. The inference rules and membership parameters remain fixed.

### Mamdani, safety and mathematics

116. **What are the extension inputs?** Active stopped queue, largest competing stopped queue and longest competing consecutive stopped time.
117. **What are the input ranges?** Queue clamps to 0–20 vehicles and wait to 0–60 s.
118. **Can max competitor queue and wait come from different roads?** Yes. They are independent maxima.
119. **How many rules and why?** 27 extension rules, all combinations of three categories for three inputs. A separate 3×3 priority table has nine rules.
120. **What are the output universes?** Extension uses 0–16 s with 161 grid points. Priority uses 0–100 dimensionless with 201 points.
121. **What is the current base green?** 6 s. Earlier architecture prose saying 8 is stale.
122. **How do 24 and 22 seconds differ?** 24 is the cap in the formula. Base 6 plus the upper end of the extension universe bounds the baseline recommendation at 22, with actual centroid usually below 16.
123. **Does output ZERO equal exactly zero?** Its membership is a shoulder from 0 to 3 s, so the centroid of this set is positive when it fires alone.
124. **What is the 4/4/8 extension?** 7.7633193 s and a 13.7633193 s total request.
125. **When do you evaluate duration?** On initialization and each new green. Next approach is selected at eligible expiry from fresh data.
126. **How are ties resolved?** ruleset-v1 uses N, S, E, W order after excluding the current one.
127. **Does 60 s clamp guarantee no starvation?** It saturates one numerical input. No hard service guarantee exists for the default browser policy.
128. **Where is the stronger starvation experiment?** fair_selection.py, API ruleset-v3-fair-selection, which prioritizes some overdue present approaches at selection.
129. **What is a reservation?** One vehicle ID granted exclusive conflict-zone admission.
130. **What prevents a trailing vehicle entering behind it?** The follower still has its programmed stop. Admission requires frontmost stopped leader, eligible green and no outstanding reservation.
131. **Can two greens exist at the same time?** The supervisor constructs an exclusive state and the runner verifies its mapped links.
132. **Can a car be crossing on all-red?** An already admitted car can finish. New green waits for clearance.
133. **Why check the entire vehicle footprint?** A front leaving the junction does not imply its tail cleared.
134. **What happens when SUMO detects a collision or teleport?** The runner fails the job rather than returning it as a successful comparison.
135. **What is stopped vehicle-seconds?** Sum stopped queue × elapsed time over observed ticks and the partial tail convention.
136. **Why divide by scheduled arrivals?** It uses a shared denominator including work left unfinished. It must be interpreted alongside completions.
137. **What if scheduled arrivals equal zero?** Stopped seconds per arrival is null. Zero queue and zero throughput can still be meaningful.
138. **How is throughput computed?** $3,600$ times completed trips divided by requested duration seconds.
139. **How is comparison percentage computed?** $100(M-F)/F$ when both metrics exist and $F\ne0$.
140. **What if the baseline is zero?** The percentage is undefined. Finite delta can still indicate a winner or tie.

### Backend, frontend and API

141. **Why return 202 for a new job?** It is accepted and queued. It will complete asynchronously.
142. **What update mechanism does the browser use?** HTTP polling with abort and backoff. No websocket is needed.
143. **What can status failed on HTTP 200 mean?** The status fetch succeeded while the recorded job failed.
144. **What does an idempotency key protect?** An identical retry can recover the same simulation job ID. A changed body with the key conflicts.
145. **What does 503 mean if SUMO is missing?** Required engine tools are unavailable and no synthetic result is produced.
146. **What happens after upload at a high level?** The server writes a temporary input, launches a worker, decodes and measures, verifies outputs, stores a typed terminal state, and exposes approved artifacts.
147. **Where are previous results stored?** Job outputs in the current backend; browser storage holds references or calibration. Downloads survive independently.
148. **What is the usual replay page length?** Up to 100 frames with offset cursor and null end.
149. **How does Zod help?** It verifies received JSON at runtime before the UI interprets it.
150. **How does replay draw positions?** It associates the same vehicle across adjacent recorded frames, projects coordinates to SVG and uses a bounded interpolation when supported.
151. **How does the browser route between pages?** A change to the URL hash selects one of four views.
152. **Does clicking credits pause computation?** It only changes local display state and leaves jobs running.
153. **What does CORS do?** It permits the browser to read approved cross-origin API requests, such as Vite and FastAPI on different loopback ports.
154. **Why send both the video ID and rates?** The ID proves provenance and allows the server to recompute accepted rates. Other directions are explicit input assumptions.

### Experiment, results, testing and future work

155. **What makes comparison fair?** Matched schedules, demand, seed, duration, provenance, engine and network, with shared vehicle and safety parameters.
156. **What's the strongest falsification of universal Mamdani improvement here?** The balanced seed-42 audit pair favored Fixed-Time on stopped time and completions. Six archived nonzero pairs also had higher Mamdani stopped time.
157. **Are the comparison results real traffic measurements?** The simulator generates them. The selected video may provide some input rates estimated from real footage.
158. **Can lab evaluation establish street safety?** It verifies stated constraints for exercised simulations. Street use requires reliability and formal safety validation beyond this scope.
159. **Did you test missing dependencies and cancellation?** The backend suite covers missing SUMO and real child-process cancellation and cleanup.
160. **How many tests passed currently?** 152 backend and 26 frontend, with zero skips and failures in this audit, plus successful typecheck and build.
161. **What don't passing tests prove?** General detector accuracy, performance across arbitrary scenarios, cross-browser device coverage or real-signal compliance.
162. **What would you improve first for nighttime?** Build an independently labelled, representative full-event dataset, then diagnose misses by geometry, resolution, score and association.
163. **What would real deployment require?** Qualified traffic engineering, validated field measurements, authorized infrastructure, fail-safe hardware, standards compliance and independent safety assessment.
164. **How would you scale to multiple intersections?** Add a road network, define safe local control and coordination, model spillback and upstream coupling, and move jobs/artifacts to durable scalable services.
165. **Why is this a useful AI project with limitations?** Its real perception, fuzzy inference and safety boundaries are inspectable, and experiments isolate the policy change with matched inputs.

### Deeper examiner follow-ups

| Question | Say first | Detailed follow-up to prepare | Common mistake |
|---|---|---|---|
| 4 · Where is AI? | Vision and fuzzy inference. | Which weights came from Ultralytics, which rules are authored, and why is the supervisor crisp? | Calling each simulator or renderer an AI model. |
| 24/28 · Did you train and why nano? | We ran fixed pretrained nano weights. | Explain runtime suitability and what representative labelled data would be required to compare larger models. | Claiming a local fine-tune or performance result for a model never tested. |
| 41/50 · Can tracking double-count? | Deduplication applies per ID. | Draw how fragmentation can occur between two independently valid paths. Explain gate direction and continuity checks. | Calling unique_vehicles ground truth. |
| 64/68 · Is 527.91 accurate? | It is a rate estimate from two accepted East events. | Reproduce 7200/13.638625 and explain the coverage gates, geometry and short-sample variance. | Reporting it as 528 observed cars. |
| 70 · How handle missing directions? | Explicit manual values. | Explain absence of camera support versus zero, and why server validation blocks rate edits on supported fields. | Silently imputing zero. |
| 114/115 · Why fixed rules? | Explainability and reproducibility. | Describe membership overlap, centroid output and how a learning alternative would require training data/reward and safety evaluation. | Saying Mamdani is pretrained or optimizes itself online. |
| 119/124 · Why this many rules? | The categories give a complete Cartesian product. | Show four active rules for 4/4/8, their strengths and moment/area. Explain why a ZERO label can defuzzify above zero. | Ignoring partial activation or averaging output names. |
| 127/128 · Starvation? | The default biases long waits, with no hard deadline. | Contrast service-age override in the experimental API rule set with the base controller. Show how clearance can still delay service. | Calling the 60 s input clamp a guaranteed maximum wait. |
| 129/132 · Safety? | Policy requests, supervisor authorizes. | Walk a stopped leader and an already admitted car through amber and all-red. Describe when multiple occupancy fails. | Claiming green alone releases every vehicle. |
| 136 · Denominator? | All scheduled arrivals. | Cite a congested run with uninserted or unfinished vehicles and compare throughput beside stopped time. | Removing incomplete trips from the common denominator. |
| 155/156 · Is the experiment fair? | Both policies get the same scheduled cars. | Explain why actual insertion can differ, why one seed is a demonstration and why the historical matrix is still bounded. | Generalizing one result or saying schedule equality implies identical movement. |
| 145 · What happens without SUMO? | The real request fails clearly. | Distinguish immediate 503 from a later startup failure state. | Pointing to the retained test fixture as an automatic fallback. |
| 163 · Deploy now? | This is local simulation research. | Discuss independent validation, supervised testing, legal approval, operational fallbacks and physical sensors. | Claiming certified safety from a successful simulation. |

## 25 Rapid revision

**The workflow in ten steps**

1. Open the local React workspace and choose a traffic input.
2. Enter manual rates, or choose an MP4 and configure its matching camera geometry.
3. For video, YOLO detects vehicles and ByteTrack links observations.
4. Measure directed crossings, stationary intervals and usable time.
5. Admit eligible rates and explicitly fill other directions.
6. Choose a seed and horizon and submit one controller or both.
7. Generate the seeded arrivals and compile the SUMO network and routes.
8. Step SUMO with TraCI; apply controller intents through the interlock.
9. Record position/signal samples and integrate stopped queue and completed trips.
10. Replay, confirm matching conditions and interpret the comparison.

**Diagram 12 · One-minute architecture**

~~~mermaid
flowchart LR
  V[MP4 plus calibration] --> R[Estimated directional rates]
  M[Manual rates] --> A[Validated scenario]
  R --> A
  A --> S[Seeded SUMO run via TraCI]
  C[Fixed-Time or Mamdani] --> H[Safety interlock]
  H --> S
  S --> U[Replay and matched metrics]
~~~

The two demand sources converge at validation. SUMO moves cars. The controller supplies signal intent through the interlock. The browser renders replay and metrics.

**Terms to recall.** AI artificial intelligence; CV computer vision; YOLO You Only Look Once; COCO Common Objects in Context; ByteTrack a multi-object tracker; IoU Intersection over Union; NMS non-maximum suppression; CPU central processing unit; GPU graphics processing unit; PTS presentation timestamp; fps frames per second; SUMO Simulation of Urban MObility; TraCI Traffic Control Interface; XML Extensible Markup Language; HTTP Hypertext Transfer Protocol; API application programming interface; JSON JavaScript Object Notation; JSONL JSON Lines; SVG Scalable Vector Graphics; CORS Cross-Origin Resource Sharing; FIS fuzzy inference system; TP/FP/FN true positive/false positive/false negative.

**Formulas**

| Recall | Formula |
|---|---|
| Detector or tracking box overlap | intersection / union |
| Precision and recall | $TP/(TP+FP)$ and $TP/(TP+FN)$ |
| Ground reference | $((x_1+x_2)/(2W),y_2/H)$ |
| Directed crossing sign | $(b-a)\times(p-a)$ in the image plane |
| Video rate | $3600C/T_\text{usable}$, round two decimals |
| Arrival gap mean, seed per road | $3600/r;\ 4s+i$ |
| Mamdani firing and aggregation | min of antecedents; $A=\max_r\min(\alpha_r,\mu_r)$ |
| Centroid and duration | $\int zA/\int A;\ \min(6+z^*,24)$ |
| Stopped seconds and queue | $S=\sum Q_k\Delta t+\textrm{tail};\ S/N;\ S/T$ |
| Exits and relative change | $E$ route-end events; $3600E/T;\ 100(M-F)/F$ |

**Numbers under pressure.** Four approaches, 12 movements, 100 m source arms, 92.80 m compiled outside lanes, 11.11 m/s edge/car maximum, car 4.5×1.8 m, minimum gap 2 m, accel 2.6 and decel 4.5 m/s². SUMO steps 0.1 s, stopped ≤0.1 m/s, form horizon 0.1–600 s. Fixed-Time 12 s green, 3 s amber, ≥2 s all-red. One second remaining for admission; one reservation; mask geometry half-width 7.2 m in this network. Mamdani base 6 s, configured cap 24 s, extension [0,16] at 0.1 s grid, priority [0,100] at 0.5 grid. Queues [0,20], waits [0,60]; 27 extension and 9 priority rules. Camera measurement requires ≥10 usable seconds, ≥90% coverage, ≤5% invalid samples and ≥2 confirmed crossings. Image size 640, default rate 5 Hz and confidence 0.10, tracker 0.25/0.10/0.25, 30 nominal buffer, 0.8 match, score fusion off, output 720p cap or original. Replay pages 100 frames. The [Mamdani tables](#13-mamdani) give every membership vertex and rule, and [the configuration appendix](#27-appendix) records lower-level values.

**Paths and endpoints to point to.** Controllers in backend/backend/controllers/fuzzy.py and fixed_time.py. Safety in safety_supervisor.py and backend/backend/sumo/runner.py::_step. Model in backend/backend/vision/engine.py::Engine. Gate in measurements.py::TrafficMeasurements.update. Adapter in backend/backend/services/video_demand.py::assess_demand. Replay in frontend/src/replay.ts::loadReplay and sampleReplay. Network in backend/backend/sumo/network.py::NetworkGenerator. Main API calls under /api/v1 are POST /simulations, GET /simulations/{id}, GET /simulations/{id}/replay, POST /comparisons, POST /analysis-jobs, GET /analysis-jobs/{id} and GET /analysis-jobs/{id}/artifacts/{name}. See [API table](#17-backend-and-api) for cancellation and calibration.

**30 most likely questions.** Use the numbered [question bank](#24-question-bank) for responses. 1 purpose, 2 motivation, 4 AI locations, 6 team contribution, 7 engine, 8 demo removal, 15 detection vs tracking, 18 IoU, 19 NMS, 24 training, 28 nano, 30 classes, 41 ByteTrack, 50 duplicates, 52 calibration, 64 rate, 70 missing versus zero, 77 SUMO, 89 TraCI, 91 step, 97 fixed order, 99 clearance, 103 membership, 111 centroid, 116 inputs, 119 rules, 129 reservation, 138 throughput, 145 unavailable engine, 155 fair comparison.

**15 hardest.** 39 benchmark scope, 46 fusion defect, 63 aspect versus camera identity, 67 short-sample uncertainty, 76 incomplete ground truth, 87 insertion, 104 membership versus probability, 122 effective bound, 123 ZERO centroid, 124 rule calculation, 127 starvation, 133 trailing vehicle, 136 denominator, 156 mixed results, 163 field deployment.

**Avoid these mistakes.** Saying trained, counting IDs as true traffic, treating absence as zero, confusing observed rate with number actually counted, using video wait as controller input, calling a render a simulation, assuming 8 s base green, interpreting a 60 s input clamp as a guarantee, counting unfinished trips as exits, and claiming a universal improvement.

**Two-minute explanation.** “Nexus takes a traffic scenario and runs the same scheduled cars twice. You can enter the four rates or borrow eligible rates from video. On a recorded file, pretrained YOLO11n supplies vehicle boxes and ByteTrack links detections. Our calibrated gates count validated inbound crossings and usable time supports an hourly estimate. Missing directions are assumptions you enter explicitly. The simulator creates new arrivals under one random seed and a fixed turn cycle.

“In SUMO, TraCI reads vehicles at each tenth-second tick. Fixed-Time rotates on a 12-second green request. Our Mamdani controller fuzzifies stopped queues and competing stopped time, then uses 27 rules for extension and nine for priority. The centroid yields a number. Both policies go through the same supervisor. One reservation, amber and all-red prevent conflicting admissions in our model. The browser plots recorded positions and signals and compares time spent stopped, queues, completions and throughput. We show a balanced pair where Fixed-Time won and a heavy pair where Mamdani did better. Video estimates, the simple junction and the tested scenarios bound the conclusions.”

## 26 Study plan

Every student should run both handoffs and explain the end-to-end boundary. Rotate roles during practice so everyone can answer perception, control and experimental questions.

| Time | Sequence and deliverable |
|---|---|
| Two hours | 20 min introduction/diagrams. 25 min YOLO, ByteTrack and counts. 35 min recompute 4/4/8, plus the safety sequence. 25 min run or review manual and video demo evidence. 15 min rapid oral practice from the hardest questions. |
| Six hours | 45 min architecture/pages. 75 min perception/calibration. 100 min fuzzy logic, all rule tables and the three examples. 45 min SUMO, TraCI and safety. 55 min demos and interpretation with a partner. 40 min API/tests and examiner practice. |
| One day | 60 min project and browser rehearsal. 100 min vision concepts and event hand calculation. 110 min fuzzy mathematics, all three cases and phase timing. 75 min SUMO/TCP/replay and safety. 60 min metrics and evidence review. 45 min installation/backup and architecture. 60 min three mock vivas rotating responsibility. Add breaks between blocks. |

Before finishing, each student should answer “where is the AI?”, draw the observation-to-policy path, compute one rate and one fuzzy centroid, state the interlock limits and interpret an unfavorable result without hedging.

## 27 Appendix

### Configuration and smaller implementation details

| Area | Current value or behavior |
|---|---|
| Simulator identifiers | junction-v1 network, plan-v1 fixed, ruleset-v1 browser adaptive. ruleset-v2-retention and ruleset-v3-fair-selection accepted in backend. |
| API constraints | Finite nonnegative directional demand, seed 0–9,007,199,254,740,991, positive duration capped at 600, expected arrivals ≤20,000, UUID hex server IDs. SUMO seeds use modulo $2^{31}$, while arrival substreams use $4s+i$ from the input seed. |
| SUMO subprocess | Loopback port allocation, 10 s startup window, 5 s socket timeout, 2 s exit grace, netconvert timeout 15 s. Gate stop duration 1,000,000 s, end offset 0.6 m, stop interval starts another 0.1 m upstream. Junction collision checks on, collision action warn with event-based job failure, time-to-teleport -1, no step log and no XML validation inside SUMO command. |
| Experimental fairness | Threshold 45 s configurable or off. Retention renews a maximum of 2 s at one decision, planned continuous renewal cap 24 s. Source-level choice is per rule-set ID. |
| Calibration form | 64 KiB JSON limit, v2 one to four approaches, v1 one to 64 regions, 3–64 vertices, unique IDs, camera ID 1–100 printable chars, dimensions 1–16384, max aspect mismatch 1%. Stop radius 0.0001–0.1, stop dwell 0.1–60 s, max gap 0.05–10 s. Geometry EPS $10^{-9}$, minimum line length $10^{-4}$ in normalized coordinates. |
| Input video | Default max 250 MiB and 600 s. MP4 extension plus ftyp header, rejects QuickTime brand. First video stream only. Width/height each ≤4,096 and area ≤4,096×2,160, valid average fps ≤240, rotation in quarter turns. Worker disables external data references. |
| Inference knobs | TRAFFIC_MODEL, TRAFFIC_VISION_PYTHON, TRAFFIC_VISION_DEVICE, TRAFFIC_VISION_IMAGE_SIZE, TRAFFIC_VISION_CONFIDENCE, TRAFFIC_VISION_RATE. Image size 32–1280 in multiples of 32, rate (0,240], confidence (0,1]. Offline flags disable model auto-installs and require the .pt. |
| Source detector NMS | Engine does not pass an iou override. Pinned installation's default.yaml sets 0.7, which is different from the explicit 0.5 CUDA kernel probe and ByteTrack costs. |
| Media options | TRAFFIC_VIDEO_MAX_MB, TRAFFIC_VIDEO_MAX_DURATION, TRAFFIC_VISION_OUTPUT_HEIGHT. Upload supports 720 or original; CLI accepts original or even height 2–4096. Output avoids upscaling, adjusts sample aspect ratio, uses video-only H.264, libx264 fast, yuv420p with even dimensions or yuv444p otherwise. PTS clock 1/90,000 s and full frame/duration verification tolerance max(0.05 s, 1/fps). |
| Other environment variables | SUMO_HOME and SUMO_BINARY for engine discovery, TRAFFIC_CORS_ORIGINS for extra HTTP origins, TRAFFIC_FAIR_WAIT_S for experimental fairness. OMP_NUM_THREADS and MKL_NUM_THREADS are optional numeric library performance knobs. |
| Progress | Simulation emits about every simulated second. Video emits every ten decode frames starting with the first and caps in-progress fraction at 0.99. Progress can be missing/null and does not estimate wall-clock time. |
| Browser transport | VITE_TRAFFIC_API_URL; default http://127.0.0.1:8000/api/v1. Browser state keyed by endpoint. Replay guards a maximum of 120 cursor transitions, 0.35 s interpolation gap and 15 m/s movement bound. The plan's coordinate scale is display units, not camera calibration. |

Vision CLI entry point is python -m backend.vision with preflight, analyze and benchmark. Preflight checks source, model and codec without processing all frames. Analyze and benchmark use the same pipeline with report timing. A fresh output directory is required. From backend, using the installed environment and matching demo video, a non-overwriting example is:

~~~powershell
$out = Join-Path $env:TEMP ('nexus-preflight-' + [guid]::NewGuid())
.\.venv\Scripts\python.exe -m backend.vision preflight '..\..\16480297_3840_2160_24fps.mp4' $out --calibration 'docs/demo/overhead-intersection.calibration.json' --device cpu
~~~

### Worked example 10: Directed line geometry

For teaching, take an upright square image and a horizontal gate from a=(0.3,0.5) to b=(0.7,0.5) inside a polygon containing the path. A tracked bottom center p=(0.5,0.48) gives signed orientation 0.4 times -0.02 = -0.008. At the next valid sample 0.2 s later, p=(0.5,0.53) gives +0.012. The intersection falls at (0.5,0.5) on the finite gate. In aspect-adjusted image units the signed distances are approximately -0.01414 and +0.02121, beyond both sides of the 0.001 margin. The gap is below 0.75 s. The code can add one count and marks the track ID counted for this job. A passage across y=0.5 at x=0.9 would intersect only the infinite extension and fails the finite gate check.

### Technical claim verification matrix

| Claim | Authoritative evidence and verification |
|---|---|
| One production engine, four pages, Nexus and ASZ. | frontend/src/main.tsx, TeamCredits.tsx, index.html and useLiveWorkspace.ts. Browser audit included legacy demo storage seed. |
| Config and tool versions | frontend/package.json/lock, installed packages, requirements*.txt, Python/Node/SUMO version output, vision analysis environment metadata. Specify pinned, installed or historical version. |
| Controller timings and 27+9 rules | backend/backend/controllers/fuzzy.py, fixed_time.py, safety_supervisor.py. Recomputed rule activation, area, moment and duration in the existing environment. |
| Starvation semantics | backend/backend/controllers/fair_selection.py, retention.py, and sumo/runner.py. API supports the experiments; browser requestFor uses ruleset-v1. |
| Physical route geometry and safety | backend/backend/sumo/network.py::_ROUTE_MAP and runner.py::Junction / _step. Generated XML checked lane lengths and center geometry. Tests exercised all movements. |
| Arrival matching | backend/backend/traffic/generator.py and services/comparison_service.py. Direct HTTP submitted and compared seeded pairs. |
| Metrics and chart | backend/backend/metrics/collector.py, sumo/runner.py, frontend/src/live.ts and LiveViews.tsx. Separate display throughput and signed delta formulas from raw metrics. |
| System API and lifecycle | backend/backend/api/routers, schemas/models.py, services, main.py, frontend/src/api. Current OpenAPI, actual requests and suite cross-validation support the descriptions. |
| Device, tracking, sampling and codec | backend/backend/vision/engine.py, pipeline.py and __main__.py, pinned ByteTrack package config and current worker report. App settings and dependency defaults are distinct. |
| Camera coordinates and demand eligibility | backend/backend/vision/calibration.py, measurements.py, services/video_demand.py, schema and supplied example JSONs. Daytime upload and tests verify handoff and key thresholds. |
| Historical evidence | backend/docs/PHASE_4_1_RECORDED_VIDEO.md, NIGHTTIME_VALIDATION.md and evaluation/EVALUATION.md; daytime and nighttime calibration files and checked-window CSV. These reports describe prior experiments, not a new GPU or nighttime accuracy run. |
| Test and build outcomes | Current backend and frontend suites, temporary Vite build, local HTTP/Playwright workflows and compiler output summarized in section 22. |

### Discrepancies and boundaries found

- README step 3 still mentions an old Demo mode. Current source and browser confirm its removal. demo.ts remains for retained tests. Earlier frontend planning and audits belong to a previous architecture.
- The older architecture page reports an 8 s base. The current Mamdani source uses 6 s. Earlier policy descriptions may also show an earlier next-direction heuristic. The current implementation runs the nine-rule fuzzy priority system.
- The API field unique_vehicles is the number of observed track IDs. It is not the physically unique vehicle count. Current daytime configuration observed 23 IDs; a historical 960 run observed 20 with the same admitted East rate.
- The configured 24 s cap is not a promise about actual continuous signal time. Baseline requested duration is mathematically restricted by the 6+16 bound, while engine clearance deferral is a separate operation.
- The static comparison response does not expose analysis_job_id even though matching validates that provenance. Look at the attached simulation job request or the originating analysis to see the ID.
- The training dataset provenance comes from the pretrained model family and checkpoint label set. The audit verified installed hash and compatibility but did not inspect training runs or underlying annotation data.
- Measured confidence, waiting or throughput cannot be generalized to untested environments. The original GPU and controller evaluation matrices were read as historical evidence. The audit did not rerun the GPU pair, reproduce the full 82-run-pair archive, inspect public-road hardware, or verify full-clip nighttime ground truth.

