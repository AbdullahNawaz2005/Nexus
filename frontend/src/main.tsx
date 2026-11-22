import React, { useState, useEffect, useMemo, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  ScanLine,
  Waypoints,
  ChartNoAxesCombined,
  Plus,
  ArrowRight,
  Upload,
  FolderOpen,
  Activity,
  PanelLeft,
  RotateCcw,
  Play,
  Pause,
  MapPin,
} from "lucide-react";
import {
  advance,
  demo,
  presets,
  directions,
  controllers,
  counts,
  sampleDemand,
  duration,
  matched,
  type Demand,
} from "./demo";
import { Junction } from "./Junction";
import { LiveDashboard, LiveResults, LiveSimulation } from "./LiveViews";
import { useLiveWorkspace } from "./useLiveWorkspace";
import "./style.css";
const pages = ["Dashboard", "Video Analysis", "Simulation", "Results"],
  paths = ["dashboard", "analysis", "simulation", "results"],
  icons = [LayoutDashboard, ScanLine, Waypoints, ChartNoAxesCombined];
function route() {
  return Math.max(0, paths.indexOf(location.hash.slice(2)));
}
function go(i: number) {
  location.hash = "/" + paths[i];
}
const clock = (t: number) =>
  [Math.floor(t / 60), Math.floor(t % 60)]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");
const fmt = (n: number) => Number(n.toFixed(2)).toLocaleString();
function DemandFields({
  d,
  change,
}: {
  d: Demand;
  change: (v: Demand) => void;
}) {
  return (
    <div className="fields">
      {directions.map((n, i) => (
        <label key={n}>
          {n}
          <input
            type="number"
            min="0"
            max="1200"
            value={d[i]}
            onChange={(e) =>
              change(
                d.map((x, j) =>
                  i === j
                    ? Math.min(1200, Math.max(0, Math.round(+e.target.value)))
                    : x,
                ) as Demand,
              )
            }
          />
        </label>
      ))}
    </div>
  );
}
function App() {
  const [mode, setMode] = useState<"real" | "demo">(() => {
    try { return sessionStorage.getItem("traffic.ai.mode") === "demo" ? "demo" : "real"; }
    catch { return "real"; }
  });
  const live = useLiveWorkspace(mode === "real");
  const [page, P] = useState(route),
    [done, D] = useState(false),
    [sample, S] = useState(false),
    [source, U] = useState("Balanced Traffic"),
    [d, G] = useState<Demand>(presets["Balanced Traffic"]),
    [analysisDemand, AD] = useState<Demand>(sampleDemand),
    [ctrl, C] = useState(0),
    [time, T] = useState(0),
    [playing, B] = useState(false),
    [speed, V] = useState(1),
    [result, R] = useState(false),
    [progress, Q] = useState(-1),
    [cancelled, K] = useState(false),
    [file, F] = useState<File | null>(null),
    [err, E] = useState(""),
    [meta, M] = useState(""),
    [url, URLstate] = useState(""),
    [windowSize, W] = useState("1"),
    [drag, Drag] = useState(false);
  const picker = useRef<HTMLInputElement>(null),
    main = useRef<HTMLElement>(null);
  const traces = useMemo(
      () => mode === "demo" ? [demo.trace(d, false), demo.trace(d, true)] : undefined,
      [d, mode],
    ),
    frame = traces?.[ctrl].frames[Math.floor(time * 10)],
    fixture = matched(d);
  function selectMode(value: "real" | "demo") {
    setMode(value);
    reset();
    try { sessionStorage.setItem("traffic.ai.mode", value); } catch { /* Optional preference. */ }
  }
  function reset() {
    T(0);
    B(false);
  }
  function setup(v: Demand, src: string) {
    G(v);
    U(src);
    reset();
    R(false);
  }
  function load() {
    setup(presets["Balanced Traffic"], "Balanced Traffic");
    Q(-1);
    K(false);
    AD([...sampleDemand]);
    C(0);
    D(true);
    S(true);
    R(true);
  }
  useEffect(() => {
    const fn = () => {
      if (route() !== 2) B(false);
      P(route());
      window.scrollTo(0, 0);
      main.current?.focus();
    };
    window.addEventListener("hashchange", fn);
    return () => window.removeEventListener("hashchange", fn);
  }, []);
  useEffect(() => {
    if (!file) {
      URLstate("");
      return;
    }
    const u = URL.createObjectURL(file);
    URLstate(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  useEffect(() => {
    if (progress < 0 || progress >= 100) return;
    const id = setTimeout(() => Q(progress + 10), 180);
    return () => clearTimeout(id);
  }, [progress]);
  useEffect(() => {
    if (progress === 100) {
      D(true);
    }
  }, [progress]);
  useEffect(() => {
    if (!playing || mode !== "demo") return;
    let last = performance.now(),
      id = 0;
    function tick(now: number) {
      const dt = Math.max(0, now - last) / 1000;
      last = now;
      T((t) => advance(t, dt, speed));
      id = requestAnimationFrame(tick);
    }
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [playing, speed, mode]);
  useEffect(() => {
    if (time >= duration && playing) {
      B(false);
    }
  }, [time, playing]);
  function choose(f?: File) {
    if (!f) return;
    E("");
    M("");
    if (
      !f.size ||
      (!f.type.startsWith("video/") &&
        !/\.(mp4|webm|mov|ogv|m4v)$/i.test(f.name))
    ) {
      F(null);
      E("Choose a non-empty video file.");
      return;
    }
    F(f);
  }
  const processing = progress >= 0 && progress < 100;
  const nav = (
    <nav
      aria-label="Workspace"
      style={{ "--selected": page } as React.CSSProperties}
    >
      <i className="selection" aria-hidden="true" />
      {pages.map((n, i) => {
        const Icon = icons[i];
        return (
          <a
            key={n}
            href={"#/" + paths[i]}
            aria-current={page === i ? "page" : undefined}
          >
            <Icon size={18} />
            <span>{n}</span>
          </a>
        );
      })}
    </nav>
  );
  return (
    <>
      <aside>
        <div className="brand">
          <span className="mark">≋</span> TRAFFIC
          <span className="olive">.AI</span>
        </div>
        <small>WORKSPACE</small>
        {nav}
      </aside>
      <main ref={main} tabIndex={-1}>
        <header>
          <PanelLeft size={16} /> Workspace <span>/</span>
          <b>{pages[page]}</b>
        </header>
        <article key={page}>
          <div className="title">
            <div>
              <h1>{pages[page]}</h1>
              <p>
                {
                  [
                    "Your intersection at a glance.",
                    "Preview a local video.",
                    "Configure traffic and replay the intersection.",
                    "Inspect traffic measurements and compare timing plans.",
                  ][page]
                }
              </p>
            </div>
            <div className="title-actions">
              <label className="mode-picker">
                <span>Mode</span>
                <select value={mode} onChange={event => selectMode(event.target.value as "real" | "demo")}
                  disabled={live.busy}>
                  <option value="real">Real SUMO</option>
                  <option value="demo">Demo (synthetic)</option>
                </select>
              </label>
              {page === 0 && <button className="primary" onClick={() => go(1)}>
                <Plus /> New Analysis
              </button>}
            </div>
          </div>
          {mode === "real" && page === 0 && <LiveDashboard live={live} />}
          {mode === "real" && page === 2 && <LiveSimulation live={live} />}
          {mode === "real" && page === 3 && <LiveResults live={live} />}
          {page === 0 && mode === "demo" && (
            <>
              <div className="project">
                <div className="project-copy">
                  <small>SYNTHETIC DEMO</small>
                  <h2>Traffic junction</h2>
                  <p>
                    {source} &middot; {controllers[ctrl]}
                  </p>
                  <button onClick={() => go(2)}>
                    Open simulation <ArrowRight />
                  </button>
                </div>
                <div className="project-plan">
                  <Junction frame={frame} poster />
                </div>
              </div>
              <div className="project-data">
                <section>
                  <div className="section-title">
                    <h3>Traffic by direction</h3>
                    <small>VEH / H</small>
                  </div>
                  {directions.map((n, i) => (
                    <div className="demand-row" key={n}>
                      <span>{n}</span>
                      <div>
                        <i
                          style={{
                            width: (100 * d[i]) / Math.max(...d, 1) + "%",
                          }}
                        />
                      </div>
                      <b>{d[i]}</b>
                    </div>
                  ))}
                </section>
                <section>
                  <h3>Project details</h3>
                  <dl className="readiness">
                    <dt>Your video</dt>
                    <dd>{file?.name || "No file selected"}</dd>
                    <dt>Sample analysis</dt>
                    <dd>
                      {done
                        ? "Available"
                        : processing
                          ? "Processing"
                          : "Not run"}
                    </dd>
                    <dt>Playback</dt>
                    <dd>
                      {playing
                        ? "Playing"
                        : time === duration
                          ? "Completed"
                          : time
                            ? "Paused at " + clock(time)
                            : "Ready"}
                    </dd>
                    <dt>Comparison</dt>
                    <dd>
                      {result ? (
                        <a href="#/results">View results &rarr;</a>
                      ) : (
                        "Not run"
                      )}
                    </dd>
                  </dl>
                  {!sample && (
                    <button onClick={load}>
                      Load sample project <ArrowRight />
                    </button>
                  )}
                </section>
              </div>
            </>
          )}
          {page === 1 && (
            <div className="workgrid">
              <section>
                <h3>Your video</h3>
                <input
                  hidden
                  type="file"
                  accept="video/*,.mov,.webm"
                  ref={picker}
                  onChange={(e) => {
                    choose(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
                <div
                  className={"drop " + (drag ? "drag" : "")}
                  onDragOver={(e) => {
                    e.preventDefault();
                    Drag(true);
                  }}
                  onDragLeave={() => Drag(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    Drag(false);
                    choose(e.dataTransfer.files[0]);
                  }}
                >
                  {file && url ? (
                    <>
                      <video
                        key={url}
                        src={url}
                        controls
                        onError={() =>
                          E(
                            "This video could not be decoded. Try an H.264 MP4 or WebM file.",
                          )
                        }
                        onLoadedMetadata={(e) => {
                          let v = e.currentTarget;
                          M(
                            v.videoWidth +
                              " × " +
                              v.videoHeight +
                              " · " +
                              (Number.isFinite(v.duration)
                                ? clock(v.duration)
                                : "Duration unavailable"),
                          );
                        }}
                      />
                      <strong key={file.name}>{file.name}</strong>
                      <p>
                        {fmt(file.size / 1048576)} MB · {meta || "Video file"}
                      </p>
                      <button onClick={() => picker.current?.click()}>
                        Replace
                      </button>{" "}
                      <button
                        onClick={() => {
                          F(null);
                          E("");
                          M("");
                        }}
                      >
                        Remove
                      </button>
                    </>
                  ) : (
                    <>
                      <Upload />
                      <h3>Drop a video here</h3>
                      <p>Choose a video your browser can play.</p>
                      <button onClick={() => picker.current?.click()}>
                        <FolderOpen /> Choose file
                      </button>
                    </>
                  )}
                </div>
                {err && (
                  <p role="alert" className="error reveal">
                    {err}
                  </p>
                )}
              </section>
              {mode === "real" ? <section>
                <h3>Traffic detection unavailable</h3>
                <p>Video detection is still in development. Your file stays in this browser for preview. Run SUMO with manually entered demand, or use Demo mode to explore a sample count.</p>
                <button onClick={() => go(2)}>Open Simulation <ArrowRight /></button>
              </section> : <section>
                <small>SAMPLE DATA</small>
                <h3>Sample analysis</h3>
                <p>
                  Explore ten minutes of sample traffic from the north approach. Your video is for preview only.
                </p>
                <label>
                  Volume chart interval
                  <select
                    value={windowSize}
                    onChange={(e) => W(e.target.value)}
                  >
                    <option value="1">1 minute</option>
                    <option value="2">2 minutes</option>
                  </select>
                </label>
                {processing ? (
                  <>
                    <progress aria-label="Sample analysis progress" max="100" value={progress} />
                    <button
                      onClick={() => {
                        Q(-1);
                        K(true);
                      }}
                    >
                      Cancel
                    </button>
                  </>
                ) : (
                  <button
                    className="primary"
                    onClick={() => {
                      Q(0);
                      K(false);
                    }}
                  >
                    Start sample analysis <ArrowRight />
                  </button>
                )}
                <p role="status">
                  {processing
                    ? "Loading sample · " + progress + "%"
                    : cancelled
                      ? "Replay cancelled"
                      : done
                        ? "Sample analysis complete"
                        : ""}
                </p>
              </section>}
              {mode === "demo" && done && (
                <section className="wide reveal">
                  <small>SAMPLE DATA · NORTH APPROACH</small>
                  <h3>
                    {counts.reduce((a, b) => a + b)} vehicles counted in 10 minutes
                  </h3>
                  <p>
                    Arrivals per {windowSize}-minute interval, starting at
                    minute 0
                  </p>
                  <div className="bars">
                    {counts
                      .filter((_, i) => i % +windowSize === 0)
                      .map((_, i) => {
                        let v = counts
                          .slice(i * +windowSize, (i + 1) * +windowSize)
                          .reduce((a, b) => a + b);
                        return (
                          <div
                            key={i}
                            title={
                              "Minute " +
                              i * +windowSize +
                              ": " +
                              v +
                              " vehicles"
                            }
                          >
                            <b>{v}</b>
                            <i style={{ height: v * 4 }} />
                            <small>{i * +windowSize}m</small>
                          </div>
                        );
                      })}
                  </div>
                  <h3>Traffic by direction</h3>
                  <p>
                    The north estimate comes from the sample. Enter hourly counts for the other directions.
                  </p>
                  <DemandFields d={analysisDemand} change={AD} />
                  <button
                    onClick={() => {
                      setup([...analysisDemand], "Sample analysis");
                      go(2);
                    }}
                  >
                    Continue to Simulation <ArrowRight />
                  </button>
                </section>
              )}
            </div>
          )}
          {page === 2 && mode === "demo" && frame && traces && (
            <div className="simgrid">
              <section className="mapbox">
                <div className="maphead">
                  <MapPin size={16} /> Intersection{" "}
                  <small>PLAN VIEW</small>
                </div>
                <Junction
                  frame={frame}
                  frac={(time * 10) % 1}
                  next={traces[ctrl].frames[Math.floor(time * 10) + 1]}
                />
                <div className="signal-strip">
                  {directions.map((n, i) => (
                    <span key={n}>
                      <i
                        style={{
                          background:
                            frame.authorized === i
                              ? "#8ce0ac"
                              : frame.phase === 1 && frame.approach === i
                                ? "#efbc61"
                                : "#fb7b70",
                        }}
                      />
                      {n}
                    </span>
                  ))}
                </div>
                <input
                  className="scrub"
                  aria-label="Replay position in seconds"
                  type="range"
                  min="0"
                  max={duration}
                  step=".1"
                  value={time}
                  onChange={(e) => {
                    B(false);
                    T(+e.target.value);
                  }}
                />
                <div className="toolbar">
                  <button
                    className="primary"
                    onClick={() => {
                      if (time >= duration) T(0);
                      B(!playing);
                    }}
                  >
                    {playing ? <Pause /> : <Play />}
                    {playing
                      ? "Pause"
                      : time === 0
                        ? "Play"
                        : time >= duration
                          ? "Replay"
                          : "Resume"}
                  </button>
                  <button aria-label="Restart" onClick={reset}>
                    <RotateCcw />
                  </button>
                  <select
                    aria-label="Playback speed"
                    value={speed}
                    onChange={(e) => V(+e.target.value)}
                  >
                    {[1, 2, 4].map((x) => (
                      <option key={x} value={x}>
                        {x}×
                      </option>
                    ))}
                  </select>
                  <b>{clock(time)} / 02:00</b>
                </div>
                <div className="metrics">
                  <div>
                    <small>Signal phase</small>
                    <strong>
                      {frame.phase === 2
                        ? "All red"
                        : directions[frame.approach] +
                          (frame.phase === 0 ? " green" : " amber")}
                    </strong>
                  </div>
                  <div>
                    <small>Remaining</small>
                    <strong>{frame.remaining} s</strong>
                  </div>
                  <div>
                    <small>Queued</small>
                    <strong>{frame.queue} veh</strong>
                  </div>
                  <div>
                    <small>Maneuver</small>
                    <strong>
                      {frame.cars.find((c) => c.id === frame.owner)?.turn ||
                        "Clear"}
                    </strong>
                  </div>
                  <div>
                    <small>Departures</small>
                    <strong>{frame.passed}</strong>
                  </div>
                  <div>
                    <small>Total wait</small>
                    <strong>{fmt(frame.delay)} s</strong>
                  </div>
                </div>
              </section>
              <section>
                <small>SIGNAL CONTROL</small>
                <h3>Simulation settings</h3>
                <label>
                  Traffic source
                  <select
                    value={source}
                    onChange={(e) =>
                      setup(
                        presets[e.target.value] || analysisDemand,
                        e.target.value,
                      )
                    }
                  >
                    {Object.keys(presets).map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                    {done && <option>Sample analysis</option>}
                    {source === "Custom" && <option>Custom</option>}
                  </select>
                </label>
                <label>Traffic by direction · veh/h</label>
                <DemandFields d={d} change={(v) => setup(v, "Custom")} />
                <label>
                  Signal controller
                  <select
                    value={ctrl}
                    onChange={(e) => {
                      C(+e.target.value);
                      reset();
                    }}
                  >
                    {controllers.map((c, i) => (
                      <option key={c} value={i}>
                        {c}
                      </option>
                    ))}
                  </select>
                </label>
                <details className="model-note">
                  <summary>How this replay works</summary>
                  <p>
                    One direction gets a green light at a time. Only one vehicle can cross. The next direction waits until the junction is clear.
                  </p>
                </details>
                <p>Synthetic trajectories and sample timing plans &middot; 2 minutes</p>
                <button
                  className="primary"
                  disabled={!fixture}
                  onClick={() => {
                    R(true);
                    go(3);
                  }}
                >
                  Compare controllers <ArrowRight />
                </button>
                {!fixture && (
                  <p>
                    You can replay your own traffic counts. Choose a preset to compare timing plans.
                  </p>
                )}
              </section>
            </div>
          )}
          {page === 3 && mode === "demo" && traces &&
            (result ? (
              <>
                <section>
                  <small>SYNTHETIC DEMO COMPARISON</small>
                  <h3>{fixture}</h3>
                  <p>
                    2 minutes · Same traffic · Sample timing plans
                  </p>
                  <div className="comparison-table">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Metric",
                            "Fixed-Time",
                            "Fuzzy Adaptive",
                            "Difference",
                          ].map((x) => (
                            <th key={x}>{x}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {[
                          "Average delay (s/arrival)",
                          "Average queue (vehicles)",
                          "Throughput (vehicles/run)",
                        ].map((m, i) => {
                          const a = traces[0].metrics[i],
                            b = traces[1].metrics[i],
                            delta = b - a;
                          return (
                            <tr key={m}>
                              <th>{m}</th>
                              <td>{fmt(a)}</td>
                              <td>{fmt(b)}</td>
                              <td>
                                {delta > 0 ? "+" : ""}
                                {fmt(delta)}{" "}
                                <small>
                                  {a ? fmt((delta * 100) / a) + "% · " : ""}
                                  {Math.abs(delta) < 0.0001
                                    ? "Tie"
                                    : delta * (i === 2 ? 1 : -1) > 0
                                      ? "Improved"
                                      : "Regressed"}
                                </small>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <p>
                    Lower delay and queue are favorable. Higher throughput means
                    more vehicles exited during the run.
                  </p>
                </section>
                <section>
                  <h3>Average delay by controller</h3>
                  <p>
                    Stopped seconds per scheduled arrival, including unfinished
                    trips.
                  </p>
                  {controllers.map((c, i) => (
                    <div
                      className="hbar"
                      key={c}
                      title={c + " · " + fmt(traces[i].metrics[0]) + " s"}
                    >
                      <span>{c}</span>
                      <i
                        style={{
                          width:
                            (90 * traces[i].metrics[0]) /
                              Math.max(...traces.map((t) => t.metrics[0]), 1) +
                            "%",
                        }}
                      />
                      <b>{fmt(traces[i].metrics[0])} s</b>
                    </div>
                  ))}
                  <p>
                    Demand (veh/h) ·{" "}
                    {directions.map((n, i) => n + " " + d[i]).join(" · ")}
                  </p>
                  <button onClick={() => go(2)}>
                    Configure simulation <ArrowRight />
                  </button>
                </section>
              </>
            ) : (
              <section>
                <Activity />
                <h3>No comparison yet</h3>
                <p>
                  Choose a traffic preset to compare the two timing plans.
                </p>
                <button onClick={() => go(2)}>
                  Configure simulation <ArrowRight />
                </button>
              </section>
            ))}
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
