import { useState, type RefObject } from "react";
import { approaches, cameraCalibration, type CameraCalibration } from "./api/contracts";
import { api, endpoint } from "./useLiveWorkspace";

const storageKey = "traffic.camera.calibration:" + endpoint;
const fields = { polygon: "Road region", counting_line: "Counting line", stop_line: "Stop line" } as const;
const settings = [
  { key: "stop_radius", label: "Stop radius (% of image diagonal)", initial: 0.003, scale: 100, min: 0.01, max: 10 },
  { key: "stop_seconds", label: "Minimum stop (s)", initial: 1, scale: 1, min: 0.1, max: 60 },
  { key: "max_gap_seconds", label: "Maximum sample gap (s)", initial: 0.75, scale: 1, min: 0.05, max: 10 },
] as const;
type Geometry = keyof typeof fields;
type Region = CameraCalibration["regions"][number];
type Point = Region["polygon"][number];

export function readCalibration(): CameraCalibration | undefined {
  try {
    const parsed = cameraCalibration.safeParse(JSON.parse(localStorage.getItem(storageKey) ?? "null"));
    return parsed.success ? parsed.data : undefined;
  } catch {
    return undefined;
  }
}

export function CalibrationEditor({ video, saved, onSave }: {
  video: RefObject<HTMLVideoElement | null>;
  saved?: CameraCalibration;
  onSave: (calibration: CameraCalibration) => void;
}) {
  const [draft, setDraft] = useState<CameraCalibration>(() => saved ?? ({
    schema_version: 2, coordinate_space: "upright_normalized", camera_id: "",
    reference: { width: 0, height: 0 }, regions: [],
  }));
  const [frame, setFrame] = useState<{ src: string; width: number; height: number }>();
  const [approach, setApproach] = useState<Region["approach"]>("North");
  const [geometry, setGeometry] = useState<Geometry>("polygon");
  const [selected, setSelected] = useState<number>();
  const [coordinates, setCoordinates] = useState<[string, string]>(["0.5", "0.5"]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const region: Region = draft.regions.find(r => r.approach === approach) ?? {
    id: approach.toLowerCase(), approach, polygon: [], counting_line: [], stop_line: [],
  };
  const points = region[geometry];
  const limit = geometry === "polygon" ? 64 : 2;

  function change(next: CameraCalibration) {
    setDraft(next);
    setError("");
    setMessage("");
  }

  function updatePoints(next: Point[]) {
    change({ ...draft, regions: [...draft.regions.filter(r => r.approach !== approach),
      { ...region, [geometry]: next }] });
  }

  function place(point: Point) {
    if (selected !== undefined) {
      updatePoints(points.map((old, index) => index === selected ? point : old));
    } else if (points.length < limit) {
      updatePoints([...points, point]);
    } else {
      setError("Select a point to move it, or remove a point before adding another.");
      return;
    }
    setCoordinates([String(point[0]), String(point[1])]);
    setSelected(undefined);
  }

  function captureFrame() {
    setError("");
    const source = video.current;
    if (!source?.videoWidth || source.seeking || source.readyState < 2) {
      setError("Choose an MP4 and wait for its preview before capturing a frame.");
      return;
    }
    const width = source.videoWidth;
    const height = source.videoHeight;
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 1280 / Math.max(width, height));
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    try {
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Frame capture is unavailable in this browser.");
      source.pause();
      context.drawImage(source, 0, 0, canvas.width, canvas.height);
      setFrame({ src: canvas.toDataURL("image/jpeg", 0.9), width, height });
      if (draft.reference.width === 0) change({ ...draft, reference: { width, height } });
    } catch (failure) {
      setError(String(failure));
    }
  }

  const mismatched = !!frame && draft.reference.width > 0 &&
    Math.abs((frame.width / frame.height) / (draft.reference.width / draft.reference.height) - 1) > 0.01;

  async function save() {
    if (!api) return;
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const parsed = cameraCalibration.safeParse(draft);
      if (!parsed.success) throw new Error("Enter valid coordinates, reference dimensions and measurement thresholds.");
      const value = parsed.data;
      await api.validateCalibration(value);
      localStorage.setItem(storageKey, JSON.stringify(value));
      onSave(value);
      setMessage("Calibration validated and saved in this browser.");
    } catch (failure) {
      setError(String(failure));
    } finally {
      setSaving(false);
    }
  }

  async function importFile(file: File) {
    try {
      if (file.size > 64 * 1024) throw new Error("Calibration must be at most 64 KiB.");
      const parsed = cameraCalibration.safeParse(JSON.parse(await file.text()));
      if (!parsed.success) throw new Error("Choose a Phase 4.2 calibration JSON file.");
      setSelected(undefined);
      change(parsed.data);
    } catch (failure) {
      setError(String(failure));
    }
  }

  function download() {
    if (!saved) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(saved, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "calibration.json";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <details className="camera-calibration">
      <summary>Camera calibration</summary>
      <fieldset disabled={saving} className="calibration-fields">
        <legend className="sr-only">Fixed camera geometry</legend>
        <p>Seek to a clear frame in the video preview and capture it. Outline each incoming roadway and set both lines. Reuse a calibration only for the same fixed camera view.</p>
        <div className="calibration-controls">
          <label>Camera ID <input value={draft.camera_id} maxLength={100}
            onChange={e => change({ ...draft, camera_id: e.target.value })} /></label>
          <button type="button" onClick={captureFrame}>Capture preview frame</button>
          <label>Import calibration <input type="file" accept=".json,application/json"
            onChange={e => { const file = e.target.files?.[0]; if (file) void importFile(file); e.target.value = ""; }} /></label>
        </div>
        <div className="calibration-controls">
          <label>Approach <select value={approach} onChange={e => {
            setApproach(e.target.value as Region["approach"]);
            setSelected(undefined);
          }}>{approaches.map(name => <option key={name}>{name}</option>)}</select></label>
          <label>Geometry <select value={geometry} onChange={e => {
            setGeometry(e.target.value as Geometry);
            setSelected(undefined);
          }}>{Object.entries(fields).map(([name, label]) => <option key={name} value={name}>{label}</option>)}</select></label>
          <button type="button" disabled={!draft.regions.some(r => r.approach === approach)}
            onClick={() => {
              change({ ...draft, regions: draft.regions.filter(r => r.approach !== approach) });
              setSelected(undefined);
            }}>Remove {approach} approach</button>
        </div>
        <p>{geometry === "polygon" ? "Click or tap to add vertices in order around the roadway. The polygon closes automatically." :
          "Add two endpoints across the road. The arrow points inbound. The dashed stop line marks the downstream edge of the queue."}</p>
        {mismatched && <p role="alert">The captured view has a different aspect ratio from the calibration. Import a matching calibration or start a new one.</p>}
        {frame && <div className="calibration-frame" style={{ aspectRatio: frame.width + " / " + frame.height }}>
          <img src={frame.src} alt="Captured fixed-camera frame" />
          <svg aria-hidden="true" viewBox={`0 0 ${frame.width} ${frame.height}`}
            onClick={e => {
              if (mismatched || saving) return;
              const rect = e.currentTarget.getBoundingClientRect();
              place([Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)),
                Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height))]);
            }}>
            {draft.regions.map(r => <CalibrationGeometry key={r.approach} region={r}
              width={frame.width} height={frame.height} active={r.approach === approach ? geometry : undefined} />)}
          </svg>
        </div>}
        <div className="calibration-point-list" aria-label={fields[geometry] + " points"}>
          {points.map(([x, y], index) => <button type="button" key={index} aria-pressed={selected === index}
            aria-label={`Point ${index + 1}, X ${x.toFixed(3)}, Y ${y.toFixed(3)}`} onClick={() => {
              setSelected(index);
              setCoordinates([String(x), String(y)]);
            }}>Point {index + 1}</button>)}
        </div>
        <div className="calibration-controls">
          {(["X", "Y"] as const).map((axis, index) => <label key={axis}>{axis} (0–1)
            <input type="number" min={0} max={1} step="any" value={coordinates[index]} onChange={e => {
              const next: [string, string] = [...coordinates];
              next[index] = e.target.value;
              setCoordinates(next);
            }} />
          </label>)}
          <button type="button" disabled={coordinates.some(v => v === "" || +v < 0 || +v > 1) ||
            (selected === undefined && points.length >= limit)} onClick={() => place([+coordinates[0], +coordinates[1]])}>
            {selected === undefined ? "Add point" : "Move point " + (selected + 1)}
          </button>
          {selected !== undefined && <button type="button" onClick={() => setSelected(undefined)}>Deselect</button>}
          <button type="button" disabled={!points.length} onClick={() => {
            updatePoints(points.filter((_, index) => index !== (selected ?? points.length - 1)));
            setSelected(undefined);
          }}>{selected === undefined ? "Remove last point" : "Remove selected point"}</button>
          {geometry !== "polygon" && <button type="button" disabled={points.length !== 2} onClick={() => {
            updatePoints([...points].reverse());
            setSelected(undefined);
          }}>Reverse direction</button>}
        </div>
        <details className="calibration-options">
          <summary>Measurement thresholds</summary>
          <div className="calibration-controls">
            {settings.map(({ key, label, initial, scale, min, max }) => <label key={key}>{label}
              <input type="number" min={min} max={max} step="any"
                value={Number.isNaN(draft.settings?.[key]) ? "" : Number(((draft.settings?.[key] ?? initial) * scale).toPrecision(8))}
                onChange={e => change({ ...draft, settings: { ...draft.settings, [key]: e.target.valueAsNumber / scale } })} />
            </label>)}
          </div>
        </details>
        <div className="calibration-controls">
          <button type="button" disabled={!api || mismatched || !draft.reference.width} onClick={() => void save()}>
            {saving ? "Validating…" : "Validate and save"}
          </button>
          <button type="button" disabled={!saved} onClick={download}>Download saved calibration</button>
          <button type="button" onClick={() => {
            setSelected(undefined);
            change({ schema_version: 2, coordinate_space: "upright_normalized", camera_id: "",
              reference: frame ? { width: frame.width, height: frame.height } : { width: 0, height: 0 },
              regions: [] });
          }}>New calibration draft</button>
        </div>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
    </details>
  );
}

function CalibrationGeometry({ region, width, height, active }: {
  region: Region; width: number; height: number; active?: Geometry;
}) {
  const point = ([x, y]: Point): Point => [x * width, y * height];
  const stroke = Math.max(width, height) / 260;
  const polygon = region.polygon.map(point);
  return (
    <g opacity={active ? 1 : 0.65} strokeWidth={stroke}>
      <polygon points={polygon.map(p => p.join(",")).join(" ")} fill="#f3f2ad22" stroke="#f3f2ad" />
      {polygon[0] && <text x={polygon[0][0]} y={Math.max(stroke * 6, polygon[0][1])}
        fontSize={stroke * 6} fill="white" stroke="black" strokeWidth={stroke / 2} paintOrder="stroke">{region.approach}</text>}
      {(["counting_line", "stop_line"] as const).map(key => {
        const [a, b] = region[key].map(point);
        if (!a || !b) return null;
        const length = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        const dx = (b[0] - a[0]) / length * stroke;
        const dy = (b[1] - a[1]) / length * stroke;
        const x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
        const tip = [x - 8 * dy, y + 8 * dx];
        return <g key={key} stroke={key === "counting_line" ? "#75dcff" : "#ffbc72"} fill="none">
          <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} strokeDasharray={key === "stop_line" ? `${stroke * 6} ${stroke * 3}` : undefined} />
          <polyline points={`${x},${y} ${tip.join(",")} ${tip[0] + 3 * (dx + dy)},${tip[1] + 3 * (dy - dx)}`} />
          <line x1={tip[0]} y1={tip[1]} x2={tip[0] - 3 * (dx - dy)} y2={tip[1] - 3 * (dx + dy)} />
        </g>;
      })}
      {active && region[active].map(point).map(([x, y], index) => <circle key={index} cx={x} cy={y}
        r={stroke * 2} fill="white" stroke="#242825" />)}
    </g>
  );
}
