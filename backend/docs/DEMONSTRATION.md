# Local demonstration

Use the [README](../../README.md) to install and start Nexus. Both the browser and model run on the demonstration machine. A Colab account or runtime is unnecessary after setup.

## Before the viva

- Keep `16480297_3840_2160_24fps.mp4` beside the repository. Its SHA-256 is `967089b3921c1ed77bfcc20a8c0a691223506432565c5418fd7253903db98b7f`.
- Keep the matching [overhead intersection calibration](demo/overhead-intersection.calibration.json). This is a calibration for the supplied clip and crop. The East counting line was placed across the observed East inbound movement. Two other artifacts, `traffic-run-e635b446.zip` and the [Phase 4.1 benchmark records](PHASE_4_1_RECORDED_VIDEO.md), retain the original measurements.
- Start with `TRAFFIC_VISION_DEVICE=cpu` and the default detector settings. The earlier demonstration used full-frame 960 inference. Its reference numbers can differ from a fresh run with the current tracking and crop settings. The 720p export cap changes only the output size.
- Run preflight once from `backend` if you want to check the model, codec and input before opening the UI.

```powershell
.\.venv\Scripts\python.exe -m backend.vision preflight '..\..\16480297_3840_2160_24fps.mp4' 'vision-output/demo-preflight' --device cpu --calibration 'docs/demo/overhead-intersection.calibration.json'
```

If the file has been moved, pass its actual absolute path. The MP4 can take over a minute on CPU. Complete the analysis before the presentation if time is limited, and keep the backend running so the browser can reopen the result. Save the analysis artifacts from Video Analysis for portable evidence.

## Video to a matched comparison

1. Open **Video Analysis** and use **Choose file** to select the supplied MP4.
2. Open **Camera calibration**, capture the preview frame, and import `overhead-intersection.calibration.json`. Select **East** and **Counting line** to show the gate. Select **Validate and save**.
3. Check **Use saved calibration for this clip** and leave **Annotated export** at **720p (default)**. Select **Analyze MP4**. Once complete, play the annotated result and review the demand table.
4. Select **Use in simulation**. Keep the derived demand read-only. Enter **120 veh/h** in each blank approach for this demonstration. These are explicit scenario assumptions. Use seed **42** and duration **120 s**, then select **Compare controllers**.
5. The reference CPU run observed two East crossings over 13.64 usable seconds and populated East with 527.91 veh/h. North, South and West required manual entries. These values describe this demonstration clip and calibration.
6. After both jobs complete, select **Replay Mamdani** or **Replay Fixed-Time**. Scrub through the phase changes, then open **Results**. Explain that both runs received the same seeded arrivals and all decisions remained subject to the safety supervisor.
7. Switch **Traffic source** to **Balanced Traffic** to show manual operation. It restores 300 veh/h on every approach and clears video provenance for the next run.

A different clip or inference setting may yield no eligible approaches. Review the displayed reason and either use the matching fixed-camera calibration with suitable footage or choose a manual simulation. Keep the historical counters distinct from the local demonstration.
