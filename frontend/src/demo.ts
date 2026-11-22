export const directions = ["North", "South", "East", "West"] as const;
export type Demand = [number, number, number, number];
export const presets: Record<string, Demand> = {
  "Balanced Traffic": [300, 300, 300, 300],
  "North–South Heavy": [600, 540, 180, 180],
  "East–West Heavy": [180, 180, 540, 600],
};
export const controllers = ["Fixed-Time sample", "Adaptive sample"] as const;
export const duration = 120;
export const counts = [4, 6, 5, 8, 7, 9, 5, 4, 6, 8]; // distinct synthetic northbound arrivals per minute
export const sampleDemand: Demand = [
  counts.reduce((a, b) => a + b) * 6,
  0,
  0,
  0,
];
import { endOfZone, exitDistance, stop, spacing, type Turn } from "./routes.ts";
export type Vehicle = {
  id: number;
  lane: number;
  pos: number;
  turn: Turn;
  state: "approaching" | "queued" | "traversing" | "exiting";
};
export type Frame = {
  cars: Vehicle[];
  queue: number;
  phase: number;
  remaining: number;
  approach: number;
  authorized: number;
  owner: number | null;
  passed: number;
  delay: number;
  arrivals: number;
};
export interface Trace {
  frames: Frame[];
  metrics: number[];
}
export interface ReplayService {
  trace(d: Demand, adaptive: boolean): Trace;
}
export function matched(d: Demand) {
  return Object.keys(presets).find((k) =>
    presets[k].every((v, i) => v === d[i]),
  );
}
export function advance(t: number, seconds: number, speed: number) {
  return Math.min(duration, t + Math.max(0, seconds) * speed);
}
const intent: Turn[] = [
  "straight",
  "right",
  "left",
  "straight",
  "left",
  "right",
];
export const demo: ReplayService = {
  trace(d, adaptive) {
    const frames: Frame[] = [],
      cars: Vehicle[] = [],
      sequence = [0, 0, 0, 0];
    const avg = d.reduce((a, b) => a + b) / 4;
    const green = d.map((v) =>
      adaptive ? (v > avg ? 16 : v < avg ? 8 : 12) : 12,
    );
    let approach = 0,
      phase = 0,
      until = green[0] * 10,
      owner: number | null = null,
      passed = 0,
      arrivals = 0,
      stoppedTicks = 0;
    for (let tick = 0; tick <= duration * 10; tick++) {
      if (tick >= until) {
        if (phase === 0) {
          phase = 1;
          until = tick + 30;
        } else if (phase === 1) {
          phase = 2;
          until = tick + 20;
        } else if (owner === null) {
          phase = 0;
          approach = (approach + 1) % 4;
          until = tick + 10 * green[approach];
        }
      }
      const authorized = phase === 0 ? approach : -1;
      let queue = 0;
      for (let lane = 0; lane < 4; lane++) {
        const inbound = cars.filter((c) => c.lane === lane && c.pos <= stop);
        if (d[lane] > 0 && tick * d[lane] >= sequence[lane] * 36000) {
          cars.push({
            id: arrivals++,
            lane,
            pos: Math.min(-8, (inbound.at(-1)?.pos ?? 10) - spacing),
            turn: intent[(sequence[lane]++ + lane) % intent.length],
            state: "approaching",
          });
        }
        let leader = Infinity;
        for (const car of cars.filter((c) => c.lane === lane)) {
          const approaching = car.pos <= stop;
          let limit = approaching ? leader - spacing : Infinity;
          if (approaching && (authorized !== lane || owner !== null))
            limit = Math.min(limit, stop);
          const before = car.pos;
          car.pos = Math.min(before + (tick ? 2.4 : 0), limit);
          if (approaching && car.pos > stop) owner = car.id;
          if (car.pos <= stop) {
            car.state = tick && before === car.pos ? "queued" : "approaching";
            leader = car.pos;
          } else if (car.pos <= endOfZone(car.turn)) {
            car.state = "traversing";
            leader = car.pos;
          } else car.state = "exiting";
          if (car.state === "queued") queue++;
        }
      }
      // Release after this tick's admissions so interpolation cannot overlap reservations.
      if (cars.some((c) => c.id === owner && c.state === "exiting"))
        owner = null;
      for (let i = cars.length - 1; i >= 0; i--)
        if (cars[i].pos >= exitDistance(cars[i].turn)) {
          cars.splice(i, 1);
          passed++;
        }
      stoppedTicks += queue;
      frames.push({
        cars: cars.map((c) => ({ ...c })),
        phase,
        approach,
        authorized,
        owner,
        passed,
        arrivals,
        queue,
        remaining: Math.max(0, Math.ceil((until - tick) / 10)),
        delay: stoppedTicks / 10,
      });
    }
    return {
      frames,
      metrics: [
        stoppedTicks / 10 / (arrivals || 1),
        stoppedTicks / 10 / duration,
        passed,
      ],
    };
  },
};
