import { ApiError, type createTrafficApi } from "./api/client.ts";
import type { SimulationRequest, SimulationStatus, TrafficDemand } from "./api/contracts.ts";

export const compass = ["north", "south", "east", "west"] as const;
export type Role = "fixed" | "adaptive";
export const roles: Role[] = ["fixed", "adaptive"];
export const controllerNames = { fixed: "Fixed-Time", adaptive: "Mamdani" };
export type Api = ReturnType<typeof createTrafficApi>;
export const videoSource = "Analyzed video";
export type VideoScenario = { id: string; demand: Partial<TrafficDemand> };
export type BaseRequest = Omit<SimulationRequest, "controller">;
export type Completed = Extract<SimulationStatus, { status: "succeeded" }>;
export const isActive = (status?: SimulationStatus) =>
  !status || status.status === "queued" || status.status === "running";

export const realPresets: Record<string, TrafficDemand> = {
  "Balanced Traffic": { north: 300, south: 300, east: 300, west: 300 },
  "North–South Heavy": { north: 600, south: 540, east: 180, west: 180 },
  "East–West Heavy": { north: 180, south: 180, east: 540, west: 600 },
  "North Dominant": { north: 900, south: 60, east: 180, west: 120 },
  "Zero Demand": { north: 0, south: 0, east: 0, west: 0 },
};

export function videoDemandFields(video: VideoScenario, previous?: BaseRequest) {
  return compass.map(direction => {
    const value = video.demand[direction] ??
      (previous?.analysis_job_id === video.id ? previous.demand[direction] : undefined);
    return value === undefined ? "" : String(value);
  });
}

export function requestFor(base: BaseRequest, role: Role): SimulationRequest {
  return {
    ...base,
    controller: role === "fixed" ? { kind: "fixed_time", plan_id: "plan-v1" }
      : { kind: "mamdani", rule_set_id: "ruleset-v1" },
  };
}

export function percentDifference(fixed: number | null, adaptive: number | null, higherIsBetter = false) {
  if (fixed === null || adaptive === null) return null;
  const delta = adaptive - fixed;
  return {
    delta,
    percent: fixed === 0 ? null : 100 * delta / fixed,
    winner: delta === 0 ? "Tie" : (higherIsBetter ? delta > 0 : delta < 0) ? "Mamdani better" : "Fixed-Time better",
  };
}

export function liveError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 404) return "Run not found. The backend may have restarted. Start a new run.";
    return error.message;
  }
  if (error instanceof TypeError || (error instanceof DOMException && error.name === "TimeoutError"))
    return "Could not reach the backend. Check that FastAPI is running and the API URL is correct.";
  if (error instanceof Error && error.name === "ZodError")
    return "The backend returned data this app could not read. Check that both services use the same API version.";
  return error instanceof Error ? error.message : "Unexpected request failure.";
}
