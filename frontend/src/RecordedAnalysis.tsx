import { useEffect, useState, type RefObject } from "react";
import { CalibrationEditor, readCalibration } from "./CalibrationEditor";
import { approaches } from "./api/contracts";
import { ApiError } from "./api/client";
import type { VideoAnalysisJob } from "./api/contracts";
import { api, endpoint } from "./useLiveWorkspace";
import { compass, type VideoScenario } from "./live";

const storageKey = "traffic.video.job:" + endpoint;
const artifacts = [
  ["annotated.mp4", "Download annotated video"],
  ["analysis.json", "Download analysis summary"],
  ["frames.jsonl", "Download frame observations"],
];

type AnalysisResult = Extract<VideoAnalysisJob, { status: "succeeded" }>["result"];
type MeasurementResult = NonNullable<AnalysisResult["traffic_measurements"]>;

function MeasurementReview({ result, videoUrl }: { result: MeasurementResult; videoUrl: string }) {
  return (
    <div className="measurement-review">
      <h4>Traffic measurements</h4>
      <video controls preload="metadata" playsInline src={videoUrl + "?inline=true"} aria-label="Annotated traffic measurements" />
      <p>{result.valid_samples} timestamped samples{result.observation_s != null &&
        <> across {result.observation_s.toFixed(1)} usable seconds</>}</p>
      {result.invalid_timestamp_samples > 0 && (
        <p>{result.invalid_timestamp_samples} samples skipped for invalid timestamps.</p>
      )}
      {result.valid_samples === 0 ? <p>Measurements require valid presentation timestamps.</p> : (
        <div className="measurement-table" role="region" aria-label="Approach measurements" tabIndex={0}>
          <table>
            <thead><tr>
              <th scope="col">Approach</th>
              <th scope="col" aria-label="Inbound count">Entries</th>
              <th scope="col">Peak queue (veh)</th>
              <th scope="col">Peak stopped (veh)</th>
              <th scope="col">Wait (veh&middot;s)</th>
            </tr></thead>
            <tbody>
              {approaches.map(name => {
                const item = result.approaches[name];
                return <tr key={name}>
                  <th scope="row">{name}</th>
                  {item && item.observed_tracks !== 0 ? <>
                    <td>{item.inbound_count}</td><td>{item.peak_queued_vehicles}</td>
                    <td>{item.peak_stopped_vehicles}</td><td>{item.waiting_vehicle_seconds.toFixed(1)}</td>
                  </> : <td colSpan={4}>{item ? "No observed vehicle tracks" : "Unconfigured approach"}</td>}
                </tr>;
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function ScenarioReview({ result, onUse }: { result: AnalysisResult; onUse: () => void }) {
  const available = Object.keys(result.observed_demand).length > 0;
  if (!result.traffic_measurements) return <p>Apply a camera calibration to estimate simulation demand.</p>;
  return <div className="video-demand">
    <h4>Simulation demand</h4>
    <p>{available
      ? "Rates are extrapolated from the observed clip. Enter manual demand for the other approaches in Simulation."
      : "This clip cannot supply simulation demand. Use manual demand or analyze another clip."}</p>
    <dl className="readiness">
      {compass.map(direction => <div key={direction}>
        <dt>{direction[0].toUpperCase() + direction.slice(1)}</dt>
        <dd>{result.observed_demand[direction] !== undefined
          ? result.observed_demand[direction] + " veh/h"
          : result.demand_exclusions?.[direction] ?? "Reanalyze this clip to assess demand."}</dd>
      </div>)}
    </dl>
    {available && <button className="primary" type="button" onClick={onUse}>Use in simulation</button>}
  </div>;
}

export function RecordedAnalysis({ file, video, onUseScenario }: {
  file: File | null; video: RefObject<HTMLVideoElement | null>;
  onUseScenario: (scenario: VideoScenario) => void;
}) {
  const [calibration, setCalibration] = useState(readCalibration);
  const [calibratedFile, setCalibratedFile] = useState<File | null>(null);
  const [outputHeight, setOutputHeight] = useState<"720" | "original">("720");
  const useCalibration = !!file && calibratedFile === file;
  const artifactUrl = (jobId: string, name: string) =>
    endpoint.replace(/\/$/, "") + "/analysis-jobs/" + encodeURIComponent(jobId) + "/artifacts/" + name;
  const [id, setId] = useState(() => sessionStorage.getItem(storageKey));
  const [job, setJob] = useState<VideoAnalysisJob>();
  const [busy, setBusy] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState("");
  const active = !!id && (!job || job.status === "queued" || job.status === "running");

  useEffect(() => {
    if (!active || !id || !api || cancelling) return;
    const jobId = id;
    const client = api;
    const abort = new AbortController();
    let timer: number;
    async function poll() {
      try {
        const next = await client.analysis(jobId, abort.signal);
        if (abort.signal.aborted) return;
        setJob(next);
        setError("");
        if (next.status === "running" || next.status === "queued") {
          timer = window.setTimeout(poll, 750);
        }
      } catch (failure) {
        if (abort.signal.aborted) return;
        setError(String(failure));
        if (failure instanceof ApiError && failure.status === 404) {
          setId(null);
          setJob(undefined);
          sessionStorage.removeItem(storageKey);
        } else {
          timer = window.setTimeout(poll, 2000);
        }
      }
    }
    void poll();
    return () => {
      abort.abort();
      clearTimeout(timer);
    };
  }, [id, active, cancelling]);

  async function submit() {
    if (!api || !file) return;
    setBusy(true);
    setError("");
    setJob(undefined);
    setId(null);
    sessionStorage.removeItem(storageKey);
    try {
      const next = await api.analyze(file, undefined, {
        outputHeight,
        calibration: useCalibration ? calibration : undefined,
      });
      sessionStorage.setItem(storageKey, next.id);
      setJob(next);
      setId(next.id);
    } catch (failure) {
      setError(String(failure));
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (!api || !id) return;
    setCancelling(true);
    setError("");
    try {
      setJob(await api.cancelAnalysis(id));
    } catch (failure) {
      setError(String(failure));
    } finally {
      setCancelling(false);
    }
  }

  return (
    <section>
      <h3>Vehicle tracking</h3>
      <p>Analyze a recorded MP4 with the local server.</p>
      <CalibrationEditor video={video} saved={calibration} onSave={value => {
        setCalibration(value);
        setCalibratedFile(file);
      }} />
      <div className="calibration-controls analysis-options">
        <label>Annotated export
          <select value={outputHeight} disabled={busy || active}
            onChange={e => setOutputHeight(e.target.value === "original" ? "original" : "720")}>
            <option value="720">720p (default)</option>
            <option value="original">Original resolution</option>
          </select>
        </label>
        {calibration && <label className="calibration-toggle">
          <input type="checkbox" checked={useCalibration} disabled={!file || busy || active}
            onChange={e => setCalibratedFile(e.target.checked ? file : null)} />
          Use saved calibration for this clip
          <span>{calibration.camera_id}</span>
        </label>}
      </div>
      <button disabled={!api || !file || busy || active} onClick={submit}>
        {busy ? "Uploading MP4…" : "Analyze MP4"}
      </button>
      {active && <button disabled={cancelling} onClick={cancel}>Cancel analysis</button>}
      <div role="status">
        {job?.status === "running" ? (
          <>
            <p>Tracking vehicles</p>
            <progress aria-label="Tracking progress" max={1} value={job.progress ?? undefined} />
          </>
        ) : job?.status === "queued" ? "Analysis queued"
          : job?.status === "cancelled" ? "Analysis cancelled"
          : job?.status === "succeeded" ? "Analysis complete"
          : null}
      </div>
      {(error || job?.status === "failed") && (
        <p role="alert">{error || (job?.status === "failed" && job.error.message)}</p>
      )}
      {job?.status === "succeeded" && (
        <>
          <p>
            {job.result.unique_vehicles} observed track {job.result.unique_vehicles === 1 ? "ID" : "IDs"} in{" "}
            {job.result.duration_s.toFixed(1)} seconds
          </p>
          {job.result.traffic_measurements && (
            <MeasurementReview result={job.result.traffic_measurements}
              videoUrl={artifactUrl(job.id, "annotated.mp4")} />
          )}
          <ScenarioReview result={job.result} onUse={() => onUseScenario({ id: job.id, demand: job.result.observed_demand })} />
          {(job.result.traffic_measurements ? [...artifacts, ["calibration.json", "Download run calibration"]] : artifacts).map(([name, label]) => (
            <p key={name}>
              <a href={artifactUrl(job.id, name)}>
                {label}
              </a>
            </p>
          ))}
        </>
      )}
    </section>
  );
}
