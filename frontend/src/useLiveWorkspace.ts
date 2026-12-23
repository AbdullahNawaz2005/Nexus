import { useEffect, useRef, useState } from "react";
import { ApiError, createTrafficApi } from "./api/client";
import type { ComparisonResult, SimulationStatus } from "./api/contracts";
import { compass, isActive, liveError, requestFor, roles, type BaseRequest, type Role, type VideoScenario } from "./live";

type Ids = Partial<Record<Role, string>>;
type Batch = { scenario: string; base: BaseRequest; requested: Role[]; ids: Ids; submission?: string };
type Workspace = { batch?: Batch; latest?: { id: string; scenario: string }; video?: VideoScenario & { pending: boolean } };
type Observation = { status?: SimulationStatus; error?: string; missing?: boolean };
// A relative URL such as /api/v1 targets the server that delivered the page.
export const endpoint = new URL(import.meta.env.VITE_TRAFFIC_API_URL || "http://127.0.0.1:8000/api/v1", window.location.origin).href;
const storageKey = "traffic.ai.live.v1:" + endpoint;
export const api = (() => {
  try { return createTrafficApi(endpoint); }
  catch { return null; }
})();

function restore(): Workspace {
  try {
    const state: Workspace = JSON.parse(sessionStorage.getItem(storageKey) || "{}");
    if (state.video && (!state.video.id || typeof state.video.id !== "string" ||
      typeof state.video.pending !== "boolean" || !state.video.demand ||
      Object.entries(state.video.demand).length === 0 ||
      !Object.entries(state.video.demand).every(([key, value]) => compass.some(d => d === key) && Number.isFinite(value) && value > 0))) {
      delete state.video;
    }
    if (state.batch) {
      const base = state.batch.base;
      if (!base || base.network_id !== "junction-v1" || (base.analysis_job_id !== null && (typeof base.analysis_job_id !== "string" || !base.analysis_job_id)) ||
          !Number.isSafeInteger(base.seed) || base.seed < 0 ||
          !Number.isFinite(base.duration_s) || base.duration_s < 0.1 || base.duration_s > 600 ||
          !compass.every(direction => Number.isFinite(base.demand?.[direction]) && base.demand[direction] >= 0))
        return {};
      if (typeof state.batch.scenario !== "string" ||
          !Array.isArray(state.batch.requested) || !state.batch.requested.length ||
          !state.batch.requested.every(role => roles.includes(role)) ||
          (state.batch.submission !== undefined && !/^[0-9a-f]{32}$/.test(state.batch.submission)) ||
          !state.batch.ids || !roles.every(role => state.batch?.ids[role] === undefined ||
            typeof state.batch.ids[role] === "string" && !!state.batch.ids[role]))
        return {};
    }
    if (state.latest && (!state.latest.id || typeof state.latest.id !== "string" ||
      typeof state.latest.scenario !== "string")) return {};
    return state;
  } catch { return {}; }
}

const pollDelay = (interval: number, signal: AbortSignal) => new Promise<void>(resolve => {
  const finish = () => { clearTimeout(timer); signal.removeEventListener("abort", finish); resolve(); };
  const timer = setTimeout(finish, interval);
  signal.addEventListener("abort", finish, { once: true });
  if (signal.aborted) finish();
});
const requestSignal = (signal: AbortSignal) => AbortSignal.any([signal, AbortSignal.timeout(12_000)]);

export function useLiveWorkspace() {
  const [workspace, setWorkspace] = useState(restore);
  const workspaceRef = useRef(workspace);
  const [observations, setObservations] = useState<Record<string, Observation>>({});
  const [busy, setBusy] = useState(false);
  const [commandError, setCommandError] = useState("");
  const [cancelling, setCancelling] = useState<string[]>([]);
  const cancelLocks = useRef(new Set<string>());
  const submitLock = useRef(false);
  const [refresh, setRefresh] = useState(0);
  const [comparison, setComparison] = useState<{ key: string; value?: ComparisonResult; error?: string }>({ key: "" });
  const batch = workspace.batch;
  const fixedId = batch?.ids.fixed;
  const adaptiveId = batch?.ids.adaptive;
  const lastId = workspace.latest?.id;
  const tracked = JSON.stringify([...new Set([fixedId, adaptiveId, lastId].filter((id): id is string => !!id))].sort());

  function updateWorkspace(update: (previous: Workspace) => Workspace) {
    const next = update(workspaceRef.current);
    workspaceRef.current = next;
    setWorkspace(next);
    try { sessionStorage.setItem(storageKey, JSON.stringify(next)); } catch { /* Session state is optional. */ }
  }

  useEffect(() => {
    if (!api) return;
    const ids: string[] = JSON.parse(tracked);
    if (!ids.length) return;
    const service = api;
    const controller = new AbortController();
    const { signal } = controller;
    for (const id of ids) {
      void (async () => {
        let errors = 0;
        while (!signal.aborted) {
          try {
            const state = await service.simulation(id, requestSignal(signal));
            if (signal.aborted) return;
            if (state.id !== id) throw new Error("The backend returned a different job ID.");
            setObservations(previous => {
              const existing = previous[id]?.status;
              if (existing && !isActive(existing) && isActive(state)) return previous;
              if (existing?.status === "running" && state.status === "queued") return previous;
              return { ...previous, [id]: { status: state } };
            });
            if (!isActive(state)) {
              const current = workspaceRef.current.batch;
              if (state.status === "succeeded" && current && Object.values(current.ids).includes(id) &&
                  workspaceRef.current.latest?.id !== id) {
                updateWorkspace(previous => ({ ...previous, latest: { id, scenario: current.scenario } }));
              }
              return;
            }
            errors = 0;
          } catch (error) {
            if (signal.aborted) return;
            const missing = error instanceof ApiError && error.status === 404;
            setObservations(previous => ({
              ...previous, [id]: { status: missing ? undefined : previous[id]?.status, error: liveError(error), missing },
            }));
            if (missing || ++errors === 3) return;
          }
          await pollDelay(errors ? 750 * 2 ** errors : 650, signal);
        }
      })();
    }
    return () => controller.abort();
  }, [tracked, refresh]);

  const fixed = fixedId ? observations[fixedId] : undefined;
  const adaptive = adaptiveId ? observations[adaptiveId] : undefined;
  const comparisonKey = fixed?.status?.status === "succeeded" && !fixed.error &&
    adaptive?.status?.status === "succeeded" && !adaptive.error ? fixedId + "/" + adaptiveId : "";
  useEffect(() => {
    if (!api || !comparisonKey || !fixedId || !adaptiveId) return;
    const controller = new AbortController();
    api.compare({ fixed_run_id: fixedId, adaptive_run_id: adaptiveId }, requestSignal(controller.signal))
      .then(value => {
        if (value.runs.fixed_run_id !== fixedId || value.runs.adaptive_run_id !== adaptiveId)
          throw new Error("The comparison belongs to a different pair of runs.");
        if (!controller.signal.aborted) setComparison({ key: comparisonKey, value });
      })
      .catch(error => {
        if (!controller.signal.aborted) setComparison({ key: comparisonKey, error: liveError(error) });
      });
    return () => controller.abort();
  }, [comparisonKey, fixedId, adaptiveId, refresh]);

  const active = (Object.values(batch?.ids ?? {})).some(id => {
    const observation = observations[id];
    return !observation?.missing && isActive(observation?.status);
  });
  async function submit(next: Batch, retryMissing = false) {
    if (submitLock.current || (!retryMissing && active)) return;
    if (!api) { setCommandError("Set VITE_TRAFFIC_API_URL to a valid absolute API URL."); return; }
    submitLock.current = true;
    setBusy(true);
    setCommandError("");
    const submission = next.submission ?? Array.from(crypto.getRandomValues(new Uint8Array(16)),
      byte => byte.toString(16).padStart(2, "0")).join("");
    next = { ...next, submission };
    updateWorkspace(previous => ({ ...previous, batch: next,
      video: previous.video && { ...previous.video, pending: false },
    }));
    try {
      for (const role of next.requested) {
        if (next.ids[role]) continue;
        const state = await api.simulate(requestFor(next.base, role), AbortSignal.timeout(12_000), submission + "-" + role);
        setObservations(previous => ({ ...previous, [state.id]: { status: state } }));
        next = { ...next, ids: { ...next.ids, [role]: state.id } };
        const saved = next;
        updateWorkspace(previous => ({ ...previous, batch: saved }));
      }
    } catch (error) {
      const uncertain = error instanceof TypeError || (error instanceof DOMException && error.name === "TimeoutError");
      setCommandError(liveError(error) + (uncertain ? " Use Retry submission to recover the same job if the server received it." : ""));
    } finally {
      submitLock.current = false;
      setBusy(false);
    }
  }

  async function cancel(id: string) {
    if (!api || cancelLocks.current.has(id)) return;
    cancelLocks.current.add(id);
    setCancelling(value => [...value, id]);
    setCommandError("");
    try {
      const state = await api.cancelSimulation(id, AbortSignal.timeout(15_000));
      if (state.id !== id) throw new Error("The backend returned a different job ID.");
      setObservations(previous => ({ ...previous, [id]: { status: state } }));
      setRefresh(value => value + 1);
    } catch (error) {
      setCommandError(liveError(error));
      if (error instanceof ApiError && error.status === 404)
        setObservations(previous => ({ ...previous, [id]: { error: liveError(error), missing: true } }));
    } finally {
      cancelLocks.current.delete(id);
      setCancelling(value => value.filter(value => value !== id));
    }
  }

  return {
    api, batch, latest: workspace.latest, video: workspace.video, observations,
    selectVideo: (video: VideoScenario) => updateWorkspace(previous => ({ ...previous, video: { ...video, pending: true } })),
    busy, active, cancelling, commandError,
    comparison: comparison.key === comparisonKey ? comparison.value : undefined,
    comparisonError: comparison.key === comparisonKey ? comparison.error : undefined,
    comparing: !!comparisonKey && comparison.key !== comparisonKey,
    reconnect: () => {
      setComparison({ key: "" });
      setRefresh(value => value + 1);
    },
    start: (scenario: string, base: BaseRequest, requested: Role[]) => submit({ scenario, base, requested, ids: {} }),
    retrySubmission: () => batch && submit(batch, true),
    cancel,
  };
}
export type LiveWorkspace = ReturnType<typeof useLiveWorkspace>;
