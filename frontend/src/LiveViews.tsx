import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Activity, ArrowRight, MapPin, Pause, Play, RotateCcw } from "lucide-react";
import type { ComparisonResult, Metrics, SimulationRequest, SimulationStatus, TrafficDemand } from "./api/contracts";
import { Junction } from "./Junction";
import { compass, controllerNames, isActive, liveError, percentDifference, realPresets, roles, videoDemandFields, videoSource, type Completed, type Role } from "./live";
import { loadReplay, sampleReplay, type WireFrame } from "./replay";
import type { LiveWorkspace } from "./useLiveWorkspace";

const display = (value: number | null) => value === null ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
const cap = (value: string) => value[0].toUpperCase() + value.slice(1);
const clock = (seconds: number) => [Math.floor(seconds / 60), Math.floor(seconds % 60)]
  .map(value => String(value).padStart(2, "0")).join(":");
const signals = { green: "#479d62", amber: "#b58113", red: "#cb5a51" };

export function LiveDashboard({ live }: { live: LiveWorkspace }) {
  const observation = live.latest && live.observations[live.latest.id];
  const completed = observation?.status?.status === "succeeded" && !observation.error ? observation.status : undefined;
  const result = completed?.result;
  return <>
    <div className="project">
      <div className="project-copy">
        <h2>Traffic junction</h2>
        <p>{result ? live.latest?.scenario + " · " + controllerLabel(result.request)
          : live.latest && !observation ? "Checking your latest run…" : "No completed runs in this session."}</p>
        <a className="action-link" href="#/simulation">Open simulation <ArrowRight size={16} /></a>
      </div>
      <div className="project-plan"><Junction real poster /></div>
    </div>
    <div className="project-data">
      <section>
        <div className="section-title"><h3>Input demand</h3><small>VEH / H</small></div>
        {result ? <DemandBars demand={result.request.demand} /> : <p>Demand from your latest completed run will appear here.</p>}
      </section>
      <section>
        <h3>Latest results</h3>
        {observation?.error && <p role="alert" className="error">{observation.error}</p>}
        {result ? <>
          <p>Seed {result.request.seed} · {result.request.duration_s} s</p>
          <MetricList metrics={result.metrics} duration={result.request.duration_s} />
          <a href="#/results">View results &rarr;</a>
        </> : <p>Run SUMO to measure stopped time, queues and completed trips.</p>}
      </section>
    </div>
  </>;
}

function controllerLabel(request: SimulationRequest) {
  return controllerNames[request.controller.kind === "fixed_time" ? "fixed" : "adaptive"];
}

function DemandBars({ demand }: { demand: TrafficDemand }) {
  const maximum = Math.max(1, ...Object.values(demand));
  return <>{compass.map(direction => <div className="demand-row" key={direction}>
    <span>{cap(direction)}</span>
    <div aria-hidden="true"><i style={{ width: (100 * demand[direction] / maximum) + "%" }} /></div>
    <b>{display(demand[direction])}</b>
  </div>)}</>;
}

function MetricList({ metrics, duration }: { metrics: Metrics; duration: number }) {
  return <dl className="readiness">
    <dt>Stopped s / arrival</dt><dd>{display(metrics.mean_stopped_s)}</dd>
    <dt>Mean queue</dt><dd>{display(metrics.mean_queue_vehicles)} veh</dd>
    <dt>Completed trips</dt><dd>{display(metrics.exited_vehicles)}</dd>
    <dt>Throughput</dt><dd>{display(metrics.exited_vehicles * 3600 / duration)} veh/h</dd>
  </dl>;
}

function JobCards({ live, onReplay }: { live: LiveWorkspace; onReplay?: (id: string) => void }) {
  const { batch } = live;
  if (!batch?.requested.some(role => batch.ids[role]) && !live.busy) return null;
  return <div className="job-list">
    <h3>{batch?.scenario} runs</h3>
    {batch?.requested.map(role => {
      const id = batch.ids[role];
      const status = id ? live.observations[id]?.status : undefined;
      const error = id ? live.observations[id]?.error : undefined;
      const missing = id && live.observations[id]?.missing;
      const label = !id ? live.busy ? "Submitting" : "Awaiting submission"
        : missing ? "Unavailable" : !status ? "Checking status" : statusLabel(status);
      return <div key={role} className="job-row">
        <div><strong>{controllerNames[role]}</strong><small role="status">{label}</small></div>
        {status?.status === "running" && <progress
          aria-label={controllerNames[role] + " progress"} max={1} value={status.progress ?? undefined} />}
        {error && <p className="error" role="alert">{error}</p>}
        {status?.status === "failed" && <p className="error" role="alert">{status.error.message}</p>}
        {id && !missing && isActive(status) && <button type="button"
          disabled={live.cancelling.includes(id)} onClick={() => void live.cancel(id)}>
          {live.cancelling.includes(id) ? "Cancelling…" : "Cancel " + controllerNames[role]}
        </button>}
        {status?.status === "succeeded" && !error && onReplay &&
          <button type="button" onClick={() => onReplay(status.id)}>Replay {controllerNames[role]}</button>}
      </div>;
    })}
  </div>;
}

function statusLabel(status: SimulationStatus) {
  if (status.status === "succeeded") return "Completed";
  if (status.status === "running" && status.progress !== null) return "Running · " + Math.round(status.progress * 100) + "%";
  return cap(status.status);
}

export function LiveSimulation({ live }: { live: LiveWorkspace }) {
  const batch = live.batch;
  const draft = live.video;
  const hasVideo = draft && (draft.pending || batch?.base.analysis_job_id === draft.id);
  const [scenario, setScenario] = useState(hasVideo ? videoSource
    : batch?.scenario === videoSource ? "Custom" : batch?.scenario ?? "Balanced Traffic");
  const [demand, setDemand] = useState(() => hasVideo ? videoDemandFields(draft, batch?.base)
    : compass.map(d => String((batch?.base.demand ?? realPresets["Balanced Traffic"])[d])));
  const video = scenario === videoSource ? draft : undefined;
  const [role, setRole] = useState<Role>(batch?.requested[0] ?? "fixed");
  const [seed, setSeed] = useState(String(batch?.base.seed ?? 42));
  const [duration, setDuration] = useState(String(batch?.base.duration_s ?? 120));
  const [formError, setFormError] = useState("");
  const [selected, setSelected] = useState<string>();
  const available = roles.flatMap(role => {
    const id = batch?.ids[role];
    const observation = id ? live.observations[id] : undefined;
    return observation?.status?.status === "succeeded" && !observation.error ? [observation.status] : [];
  });
  const run = available.find(item => item.id === selected)
    ?? available.find(item => item.result.request.controller.kind === (role === "fixed" ? "fixed_time" : "mamdani"))
    ?? available[0];
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    const values = demand.map(Number), seconds = Number(duration), runSeed = Number(seed);
    if (demand.some(value => !value.trim()) || values.some(value => !Number.isFinite(value) || value < 0)
      || !seed.trim() || !Number.isSafeInteger(runSeed) || runSeed < 0
      || !duration.trim() || !Number.isFinite(seconds) || seconds < 0.1 || seconds > 600) {
      setFormError("Enter nonnegative demand, a nonnegative whole-number seed, and a duration of 0.1–600 seconds.");
      return;
    }
    if (values.reduce((a, b) => a + b, 0) * seconds / 3600 > 20_000) {
      setFormError("Reduce demand or duration to keep expected arrivals at or below 20,000.");
      return;
    }
    const pair = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "pair";
    setSelected(undefined);
    void live.start(scenario, {
      network_id: "junction-v1", seed: runSeed, duration_s: seconds, analysis_job_id: video?.id ?? null,
      demand: { north: values[0], south: values[1], east: values[2], west: values[3] },
    }, pair ? roles : [role]);
  }
  const locked = live.busy || live.active;
  const missingSubmission = batch?.requested.some(item => !batch.ids[item]);
  return <div className="simgrid live-simgrid">
    <LiveReplay key={run?.id ?? "empty"} run={run} api={live.api} />
    <section className="live-settings">
      <h2 className="section-heading">Simulation settings</h2>
      <form onSubmit={submit}>
        <fieldset disabled={locked}>
          <label>Traffic source
            <select value={scenario} onChange={event => {
              const value = event.target.value;
              setScenario(value);
              if (value === videoSource && draft) setDemand(videoDemandFields(draft, batch?.base));
              else if (Object.hasOwn(realPresets, value)) setDemand(compass.map(d => String(realPresets[value][d])));
            }}>
              {Object.keys(realPresets).map(name => <option key={name}>{name}</option>)}
              <option>Custom</option>
              {draft && <option>{videoSource}</option>}
            </select>
          </label>
          {video && <p className="measurement-note">
            Video rates are estimates from the clip. Enter a manual rate for each other approach, including an explicit zero where appropriate.
          </p>}
          <div className="fields">
            {compass.map((direction, i) => {
              const measured = video?.demand[direction] !== undefined;
              return <label key={direction}>{cap(direction)} (veh/h)
                <input type="number" required min={0} step="any" value={demand[i]} readOnly={measured}
                  onChange={event => {
                    const value = event.target.value;
                    setDemand(previous => previous.map((entry, j) => i === j ? value : entry));
                    if (!video) setScenario("Custom");
                  }} />
                {video && <small>{measured ? "From video" : "Manual rate required"}</small>}
              </label>;
            })}
          </div>
          <div className="fields run-fields">
            <label>Seed<input type="number" min={0} max={Number.MAX_SAFE_INTEGER} required step={1} value={seed}
              onChange={e => setSeed(e.target.value)} /></label>
            <label>Duration (s)<input type="number" min={0.1} max={600} required step="any" value={duration}
              onChange={e => setDuration(e.target.value)} /></label>
          </div>
          <label>Signal controller<select value={role} onChange={event => setRole(event.target.value as Role)}>
            {roles.map(role => <option value={role} key={role}>{controllerNames[role]}</option>)}
          </select></label>
          <div className="live-actions">
            <button className="primary" type="submit" value="single">Run SUMO <ArrowRight /></button>
            <button type="submit" value="pair">Compare controllers</button>
          </div>
        </fieldset>
      </form>
      {(formError || live.commandError) && <p className="error" role="alert">{formError || live.commandError}</p>}
      <JobCards live={live} onReplay={setSelected} />
      <div className="live-actions">
        {!live.busy && missingSubmission && <button onClick={() => void live.retrySubmission()}>Retry submission</button>}
        {batch && Object.values(batch.ids).some(id => live.observations[id]?.error) &&
          <button onClick={live.reconnect}>Reconnect</button>}
        {available.length > 0 && <a href="#/results">View results &rarr;</a>}
      </div>
    </section>
  </div>;
}

function LiveReplay({ run, api }: { run?: Completed; api: LiveWorkspace["api"] }) {
  const [frames, setFrames] = useState<WireFrame[]>();
  const [error, setError] = useState("");
  const [attempt, retry] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [time, setTime] = useState(0);
  const [reduced, setReduced] = useState(() => matchMedia("(prefers-reduced-motion: reduce)").matches);
  useEffect(() => {
    const preference = matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(preference.matches);
    preference.addEventListener("change", update);
    return () => preference.removeEventListener("change", update);
  }, []);
  useEffect(() => {
    if (!api || !run) return;
    const load = new AbortController();
    loadReplay({ replay: (id, cursor) =>
      api.replay(id, cursor, AbortSignal.any([load.signal, AbortSignal.timeout(12_000)])) }, run.id, load.signal)
      .then(data => {
        if (!load.signal.aborted) { setFrames(data); setTime(data[0]?.time_s ?? 0); }
      })
      .catch(error => { if (!load.signal.aborted) setError(liveError(error)); });
    return () => load.abort();
  }, [api, run?.id, attempt]);
  const start = frames?.[0]?.time_s ?? 0;
  const end = frames?.at(-1)?.time_s ?? 0;
  const ready = end > start;
  useEffect(() => {
    if (!playing) return;
    let previous = performance.now(), id = 0;
    function tick(now: number) {
      const elapsed = Math.max(0, now - previous) / 1000;
      previous = now;
      setTime(time => Math.min(end, time + elapsed * speed));
      id = requestAnimationFrame(tick);
    }
    const visibility = () => { if (document.hidden) setPlaying(false); };
    document.addEventListener("visibilitychange", visibility);
    id = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(id); document.removeEventListener("visibilitychange", visibility); };
  }, [playing, speed, end]);
  useEffect(() => { if (time >= end) setPlaying(false); }, [time, end]);
  const sample = sampleReplay(frames ?? [], time);
  if (reduced && sample) sample.fraction = 0;
  const active = sample && compass.find(d => sample.frame.signals[d] !== "red");
  const lastGap = frames && frames.length > 1 ? end - frames[frames.length - 2].time_s : 0;
  const incomplete = run && frames?.length && (start > 0 || end > run.result.request.duration_s + 1e-6
    || run.result.request.duration_s - end > Math.min(0.35, Math.max(0.11, lastGap + 1e-6)));
  const hasGaps = useMemo(() => frames?.some((frame, i) => i > 0 && frame.time_s - frames[i - 1].time_s > 0.35), [frames]);
  return <section className="mapbox">
    <div className="maphead"><MapPin size={16} /> Intersection <small>SUMO REPLAY</small></div>
    <Junction real recorded={sample} />
    <div className="signal-strip">{compass.map(direction => {
      const color = sample?.frame.signals[direction];
      return <span key={direction} aria-label={cap(direction) + " " + (color ?? "unavailable")}>
        <i style={{ background: color ? signals[color] : "#a2a6a0" }} />{cap(direction)}
      </span>;
    })}</div>
    <input className="scrub" aria-label="Replay position in seconds" type="range" min={start}
      max={end} step="any" value={time} disabled={!ready}
      onChange={event => { setPlaying(false); setTime(Number(event.target.value)); }} />
    <div className="toolbar">
      <button className="primary" disabled={!ready} onClick={() => {
        if (time >= end) setTime(start);
        setPlaying(!playing);
      }}>{playing ? <Pause /> : <Play />}
        {playing ? "Pause" : ready && time >= end ? "Replay" : time > start ? "Resume" : "Play"}</button>
      <button aria-label="Restart" disabled={!ready} onClick={() => { setPlaying(false); setTime(start); }}><RotateCcw /></button>
      <select aria-label="Playback speed" value={speed} onChange={event => setSpeed(Number(event.target.value))}>
        {[0.5, 1, 2, 4].map(value => <option key={value} value={value}>{value}×</option>)}
      </select>
      <b>{clock(time)} / {clock(end)}</b>
    </div>
    <div className="metrics">
      <div><small>Signal phase</small><strong>{sample ? active ? active + " " + sample.frame.signals[active] : "All red" : "—"}</strong></div>
      <div><small>Vehicles on network</small><strong>{sample?.frame.vehicles.length ?? "—"}</strong></div>
      <div><small>Controller</small><strong>{run ? controllerLabel(run.result.request) : "—"}</strong></div>
    </div>
    <div className="replay-note">
      {!run && <p>Complete a SUMO run to load its replay.</p>}
      {run && !frames && !error && <p role="status">Loading replay…</p>}
      {error && <><p className="error" role="alert">{error}</p><button onClick={() => { setError(""); retry(value => value + 1); }}>Retry replay</button></>}
      {frames?.length === 0 && <p role="status">The run returned no replay frames.</p>}
      {!!incomplete && <p role="status">Replay covers {display(start)}–{display(end)} s of the requested {run.result.request.duration_s} s.</p>}
      {hasGaps && <p>Replay contains gaps. Vehicles hold their last recorded pose between distant samples.</p>}
    </div>
  </section>;
}

export function LiveResults({ live }: { live: LiveWorkspace }) {
  const completed = roles.flatMap(role => {
    const id = live.batch?.ids[role];
    const observed = id ? live.observations[id] : undefined;
    return observed?.status?.status === "succeeded" && !observed.error ? [observed.status] : [];
  });
  const previous = live.latest && live.observations[live.latest.id];
  const fallback = previous?.status?.status === "succeeded" && !previous.error ? previous.status : undefined;
  const runs = completed.length ? completed : fallback ? [fallback] : [];
  return <>
    {live.comparison ? <Comparison comparison={live.comparison} scenario={live.batch?.scenario ?? ""} /> :
      runs.length ? <div className="live-run-results">{runs.map(run => <section key={run.id}>
        <h3>{controllerLabel(run.result.request)}</h3>
        <p>{completed.length ? live.batch?.scenario : live.latest?.scenario} · Seed {run.result.request.seed} · {run.result.request.duration_s} s</p>
        <MetricList metrics={run.result.metrics} duration={run.result.request.duration_s} />
        <details className="model-note"><summary>Demand by direction</summary><DemandBars demand={run.result.request.demand} /></details>
      </section>)}</div> :
      <section><Activity size={20} /><h2 className="section-heading">No completed runs</h2><p>Run a controller or select Compare controllers in Simulation.</p></section>}
    {!live.comparison && runs.length > 0 && <p className="measurement-note">
      Stopped time counts inbound vehicles at or below 0.1 m/s, divided by scheduled arrivals. Queue averages the same stopped count over the run. Throughput scales completed trips to one observation hour.
    </p>}
    {(live.active || live.busy || live.comparing || live.comparisonError || live.commandError ||
      Object.values(live.batch?.ids ?? {}).some(id => live.observations[id]?.error ||
        ["failed", "cancelled"].includes(live.observations[id]?.status?.status ?? ""))) && <section>
      <JobCards live={live} />
      {live.commandError && <p role="alert" className="error">{live.commandError}</p>}
      {live.comparing && <p role="status">Checking the matched runs…</p>}
      {live.comparisonError && <p role="alert" className="error">{live.comparisonError}</p>}
      {(live.comparisonError || Object.values(live.batch?.ids ?? {}).some(id => live.observations[id]?.error)) &&
        <button onClick={live.reconnect}>Reconnect</button>}
    </section>}
    <section><a className="action-link" href="#/simulation">Configure simulation <ArrowRight size={16} /></a></section>
  </>;
}

function Comparison({ comparison, scenario }: { comparison: ComparisonResult; scenario: string }) {
  const { fixed, adaptive, duration_s: duration } = comparison;
  const metrics: { label: string; left: number | null; right: number | null; higher?: boolean }[] = [
    { label: "Stopped time (s/arrival)", left: fixed.mean_stopped_s, right: adaptive.mean_stopped_s },
    { label: "Mean queue (vehicles)", left: fixed.mean_queue_vehicles, right: adaptive.mean_queue_vehicles },
    { label: "Completed trips", left: fixed.exited_vehicles, right: adaptive.exited_vehicles, higher: true },
    { label: "Throughput (veh/h)", left: fixed.exited_vehicles * 3600 / duration, right: adaptive.exited_vehicles * 3600 / duration, higher: true },
  ];
  const delayMax = Math.max(fixed.mean_stopped_s ?? 0, adaptive.mean_stopped_s ?? 0);
  return <>
    <section><small>MATCHED SUMO RUNS</small><h3>{scenario}</h3>
      <p>Seed {comparison.seed} · {duration} s · {comparison.network_id}</p>
      <div className="comparison-table live-comparison">
        <table>
          <thead><tr>{["Metric", "Fixed-Time", "Mamdani", "Difference"].map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>{metrics.map(({ label, left, right, higher }) => {
            const delta = percentDifference(left, right, higher);
            return <tr key={label}><th scope="row">{label}</th><td>{display(left)}</td><td>{display(right)}</td>
              <td>{delta ? <>{delta.delta > 0 ? "+" : ""}{display(delta.delta)}
                {delta.percent !== null && <small>{delta.percent > 0 ? "+" : ""}{display(delta.percent)}%</small>}
                <small>{delta.winner}</small></> : "—"}</td></tr>;
          })}</tbody>
        </table>
      </div>
      <p>Differences are Mamdani minus Fixed-Time. Percentage change is undefined at a zero baseline. A dash indicates an undefined measurement.</p>
    </section>
    <section className="live-chart"><h3>Stopped time by controller</h3>
      {fixed.mean_stopped_s === null || adaptive.mean_stopped_s === null
        ? <p>Stopped time per arrival is undefined because no arrivals were scheduled.</p>
        : <>
          {roles.map((role, i) => {
            const value = (i ? adaptive : fixed).mean_stopped_s!;
            return <div className="chart-row" key={role}>
              <span>{controllerNames[role]}</span>
              <div aria-hidden="true"><i style={{ width: (delayMax ? 100 * value / delayMax : 0) + "%" }} /></div>
              <b>{display(value)} s</b>
            </div>;
          })}
          <div className="chart-axis" aria-hidden="true">
            <div><span>0 s</span>{delayMax > 0 && <span>{display(delayMax)} s</span>}</div>
          </div>
        </>}
      <p>Stopped inbound vehicle-seconds at or below 0.1 m/s are divided by scheduled arrivals, including unfinished trips. Mean queue divides the same numerator by the run duration. Completed trips reached the route end by the horizon.</p>
      <p>Demand (veh/h) · {compass.map(d => cap(d) + " " + display(comparison.demand[d])).join(" · ")}</p>
    </section>
  </>;
}
