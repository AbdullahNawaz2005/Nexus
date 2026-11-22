import type { z } from "zod";
import type { replayPage, vehicleTrajectory } from "./api/contracts.ts";
import type { Api } from "./live.ts";

export type WireFrame = z.infer<typeof replayPage>["frames"][number];
type Vehicle = z.infer<typeof vehicleTrajectory>;
export type ReplaySample = { frame: WireFrame; next?: WireFrame; fraction: number };
export const PLAN_CENTER = 150;
export const UNITS_PER_METRE = 4.5;
export const CAR_LENGTH_M = 4.5;

export async function loadReplay(api: Pick<Api, "replay">, id: string, signal: AbortSignal) {
  const frames: WireFrame[] = [];
  const visited = new Set<string>();
  let cursor: string | undefined;
  do {
    signal.throwIfAborted();
    const page = await api.replay(id, cursor, signal);
    signal.throwIfAborted();
    if (page.run_id !== id) throw new Error("The replay belongs to a different run.");
    if (page.frames.length === 0 && page.next_cursor)
      throw new Error("Replay pagination returned an empty page before the end.");
    for (const frame of page.frames) {
      if (frames.length && frame.time_s <= frames[frames.length - 1].time_s)
        throw new Error("Replay timestamps are duplicated or out of order.");
      if (new Set(frame.vehicles.map(car => car.vehicle_id)).size !== frame.vehicles.length)
        throw new Error("A replay frame contains duplicate vehicle IDs.");
      frames.push(frame);
    }
    cursor = page.next_cursor ?? undefined;
    if (cursor) {
      if (visited.has(cursor) || visited.size >= 120) throw new Error("Replay pagination did not terminate.");
      visited.add(cursor);
    }
  } while (cursor);
  return frames;
}

export function sampleReplay(frames: readonly WireFrame[], time: number): ReplaySample | undefined {
  if (!frames.length) return;
  let low = 0, high = frames.length;
  while (low + 1 < high) {
    const middle = Math.floor((low + high) / 2);
    if (frames[middle].time_s <= time) low = middle;
    else high = middle;
  }
  const frame = frames[low], next = frames[low + 1];
  const gap = next ? next.time_s - frame.time_s : 0;
  const fraction = gap > 0 && gap <= 0.35 ? Math.max(0, (time - frame.time_s) / gap) : 0;
  return { frame, next, fraction };
}

export function projectVehicle(car: Vehicle, after?: Vehicle, blend = 0, interval = 0) {
  const nearby = after && Math.hypot(after.x_m - car.x_m, after.y_m - car.y_m) <= 15 * interval;
  const fraction = nearby ? blend : 0;
  const turn = after ? ((after.heading_deg - car.heading_deg + 540) % 360) - 180 : 0;
  const heading = car.heading_deg + turn * fraction;
  const radians = heading * Math.PI / 180;
  const x = car.x_m + (after ? after.x_m - car.x_m : 0) * fraction;
  const y = car.y_m + (after ? after.y_m - car.y_m : 0) * fraction;
  return {
    x: PLAN_CENTER + UNITS_PER_METRE * (x - CAR_LENGTH_M / 2 * Math.sin(radians)),
    y: PLAN_CENTER - UNITS_PER_METRE * (y - CAR_LENGTH_M / 2 * Math.cos(radians)),
    angle: heading - 180,
  };
}
