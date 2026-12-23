import junctionLogo from "./nexus.svg";
import { TeamCredits } from "./TeamCredits";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  ScanLine,
  Waypoints,
  ChartNoAxesCombined,
  Plus,
  Upload,
  FolderOpen,
  PanelLeft,
} from "lucide-react";
import { LiveDashboard, LiveResults, LiveSimulation } from "./LiveViews";
import { RecordedAnalysis } from "./RecordedAnalysis";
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
function App() {
  const live = useLiveWorkspace();
  const [page, setPage] = useState(route);
  const [file, F] = useState<File | null>(null);
  const [err, E] = useState("");
  const [meta, M] = useState("");
  const [url, URLstate] = useState("");
  const [drag, Drag] = useState(false);
  const picker = useRef<HTMLInputElement>(null),
    main = useRef<HTMLElement>(null);
  const previewVideo = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const fn = () => {
      setPage(route());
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
  function choose(f?: File) {
    if (!f) return;
    E("");
    M("");
    if (!/\.mp4$/i.test(f.name)) {
      F(null);
      E("Choose a recorded MP4.");
      return;
    }
    if (!f.size) {
      F(null);
      E("Choose a non-empty video file.");
      return;
    }
    F(f);
  }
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
          <img src={junctionLogo} alt="" width="32" height="32" /> Nexus
        </div>
        <small>WORKSPACE</small>
        {nav}
        <TeamCredits />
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
              {page === 0 && <button className="primary" onClick={() => go(1)}>
                <Plus /> New Analysis
              </button>}
            </div>
          </div>
          {page === 0 && <LiveDashboard live={live} />}
          {page === 2 && <LiveSimulation live={live} />}
          {page === 3 && <LiveResults live={live} />}
          {page === 1 && (
            <div className="workgrid">
              <section>
                <h3>Your video</h3>
                <input
                  hidden
                  type="file"
                  accept="video/mp4,.mp4"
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
                        ref={previewVideo}
                        key={url}
                        src={url}
                        controls
                        onError={() =>
                          E(
                            "This browser could not preview the video. Try an H.264 MP4 for playback.",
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
              <RecordedAnalysis file={file} video={previewVideo} onUseScenario={scenario => {
                live.selectVideo(scenario);
                window.location.hash = "/simulation";
              }} />
            </div>
          )}
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
