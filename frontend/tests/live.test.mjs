import { test } from "node:test";
import assert from "node:assert/strict";
import { createTrafficApi } from "../src/api/client.ts";
import { compass, liveError, percentDifference, realPresets, requestFor } from "../src/live.ts";
import { loadReplay, projectVehicle, sampleReplay } from "../src/replay.ts";

const signals = { north: "green", south: "red", east: "red", west: "red" };
const car = (x, y, heading, id = "car") => ({
  vehicle_id: id, approach: "north", turn: "straight", x_m: x, y_m: y, heading_deg: heading,
});
const frame = (time_s, ...vehicles) => ({ time_s, vehicles, signals });
const page = (frames, next_cursor = null, run_id = "run") => ({ source: "backend", run_id, frames, next_cursor });

test("paired live requests share exact demand, seed, duration and provenance", () => {
  const base = { network_id: "junction-v1", seed: 19, duration_s: 300, analysis_job_id: null,
    demand: realPresets["North Dominant"] };
  const { controller: fixed, ...first } = requestFor(base, "fixed");
  const { controller: adaptive, ...second } = requestFor(base, "adaptive");
  assert.deepEqual(first, base);
  assert.deepEqual(second, base);
  assert.deepEqual(fixed, { kind: "fixed_time", plan_id: "plan-v1" });
  assert.deepEqual(adaptive, { kind: "mamdani", rule_set_id: "ruleset-v1" });
});

test("comparison distinguishes favorable direction, ties, missing values and zero baselines", () => {
  assert.deepEqual(percentDifference(10, 8), { delta: -2, percent: -20, winner: "Mamdani better" });
  assert.equal(percentDifference(10, 8, true).winner, "Fixed-Time better");
  assert.equal(percentDifference(10, 12).winner, "Fixed-Time better");
  assert.equal(percentDifference(10, 12, true).winner, "Mamdani better");
  assert.deepEqual(percentDifference(0, 0), { delta: 0, percent: null, winner: "Tie" });
  assert.deepEqual(percentDifference(0, 8, true), { delta: 8, percent: null, winner: "Mamdani better" });
  assert.equal(percentDifference(null, 0), null);
});

test("replay pages retain actual timestamps, and forward the same abort signal", async () => {
  const controller = new AbortController();
  const calls = [];
  const result = await loadReplay({ replay: async (id, cursor, signal) => {
    calls.push(cursor);
    assert.equal(id, "run");
    assert.equal(signal, controller.signal);
    return cursor ? page([frame(0.17), frame(0.30)]) : page([frame(0)], "next");
  } }, "run", controller.signal);
  assert.deepEqual(calls, [undefined, "next"]);
  assert.deepEqual(result.map(item => item.time_s), [0, 0.17, 0.30]);
});

test("replay aborts and rejects invalid, cross-run, repeated and disordered pages", async () => {
  const controller = new AbortController(), { signal } = controller;
  await assert.rejects(loadReplay({ replay: async () => page([frame(0)], null, "other") }, "run", signal), /different run/);
  await assert.rejects(loadReplay({ replay: async () => page([], "later") }, "run", signal), /empty page/);
  await assert.rejects(loadReplay({ replay: async () => page([frame(0), frame(0)]) }, "run", signal), /timestamps/);
  let i = 0;
  await assert.rejects(loadReplay({ replay: async () => page([frame(i++)], "again") }, "run", signal), /terminate/);
  await assert.rejects(loadReplay({ replay: async () => page([frame(0, car(1, 1, 0), car(2, 2, 90))]) }, "run", signal), /duplicate vehicle/);
  assert.deepEqual(await loadReplay({ replay: async () => page([]) }, "run", signal), []);
  controller.abort();
  await assert.rejects(loadReplay({ replay: async () => assert.fail("aborted transport called") }, "run", signal),
    { name: "AbortError" });
});

test("sampling follows wire intervals and changes lights only at a real frame", () => {
  const frames = [frame(0), { ...frame(0.2), signals: { ...signals, north: "amber" } }, frame(0.9), frame(1.03)];
  const first = sampleReplay(frames, 0.1);
  assert.equal(first.frame.signals.north, "green");
  assert.equal(first.fraction, 0.5);
  const gap = sampleReplay(frames, 0.4);
  assert.equal(gap.frame.signals.north, "amber");
  assert.equal(gap.fraction, 0);
  assert.equal(sampleReplay(frames, 0.9).frame.time_s, 0.9);
  assert.equal(sampleReplay(frames, 1.4).frame.time_s, 1.03);
});

test("SUMO front positions map all inbound headings to right-hand SVG lanes", () => {
  const fixtures = [[-1.6, 20, 180], [1.6, -20, 0], [20, 1.6, 270], [-20, -1.6, 90]];
  for (let i = 0; i < compass.length; i++) {
    const [x, y, h] = fixtures[i];
    const pose = projectVehicle({ ...car(x, y, h), approach: compass[i] });
    assert.equal(pose.angle, h - 180);
    if (i < 2) {
      assert.equal(Math.sign(pose.x - 150), Math.sign(x));
      assert.equal(Math.sign(pose.y - 150), -Math.sign(y));
      assert.ok(Math.abs(pose.y - 150) > Math.abs(y) * 4.5);
    } else {
      assert.equal(Math.sign(pose.x - 150), Math.sign(x));
      assert.equal(Math.sign(pose.y - 150), -Math.sign(y));
      assert.ok(Math.abs(pose.x - 150) > Math.abs(x) * 4.5);
    }
  }
});

test("bounded interpolation follows heading wrap and never extrapolates absent or distant cars", () => {
  const north = car(0, 0, 359);
  const wrapped = projectVehicle(north, car(0, 1, 1), 0.5, 0.1);
  assert.equal(wrapped.angle, 180);
  assert.deepEqual(projectVehicle(north, undefined, 0.8, 0.1), projectVehicle(north));
  assert.deepEqual(projectVehicle(north, car(0, 99, 45), 0.5, 0.1), projectVehicle(north));
});

test("transport and wire failures receive actionable text", async () => {
  const offline = createTrafficApi("http://localhost:8000/api/v1", async () => { throw new TypeError("Failed to fetch"); });
  await assert.rejects(offline.simulation("run"), error => /Check that FastAPI/.test(liveError(error)));
  const malformed = createTrafficApi("http://localhost:8000/api/v1", async () => Response.json(page([frame(-1)])));
  await assert.rejects(malformed.replay("run"), error => /same API version/.test(liveError(error)));
});

test("simulation submissions carry an optional idempotency key without changing their body", async () => {
  const base = { network_id: "junction-v1", seed: 19, duration_s: 300, analysis_job_id: null,
    demand: realPresets["North Dominant"] };
  const request = requestFor(base, "fixed");
  const api = createTrafficApi("http://localhost:8000/api/v1", async (url, options) => {
    assert.equal(url.pathname, "/api/v1/simulations");
    assert.equal(new Headers(options.headers).get("Idempotency-Key"), "test-submission");
    assert.deepEqual(JSON.parse(options.body), request);
    return Response.json({ id: "run", source: "backend", status: "queued" }, { status: 202 });
  });
  assert.equal((await api.simulate(request, undefined, "test-submission")).id, "run");
});

test("invalid requests and obsolete polls stop before transport", async () => {
  const api = createTrafficApi("http://localhost:8000/api/v1", async () => assert.fail("transport was called"));
  const stop = new AbortController();
  stop.abort();
  await assert.rejects(api.simulation("unused", stop.signal), { name: "AbortError" });
  await assert.rejects(api.simulate({ seed: -1 }), { name: "ZodError" });
});

test("video demand leaves omitted inputs empty and keeps paired provenance", async () => {
  const { requestFor, videoDemandFields } = await import("../src/live.ts");
  const video = { id: "analysis-one", demand: { east: 540.21 } };
  const previous = { analysis_job_id: "analysis-one", network_id: "junction-v1", seed: 42,
    duration_s: 120, demand: { north: 90, south: 0, east: 500, west: 20 } };
  assert.deepEqual(videoDemandFields(video), ["", "", "540.21", ""]);
  assert.deepEqual(videoDemandFields(video, previous), ["90", "0", "540.21", "20"]);
  assert.deepEqual(videoDemandFields({ ...video, id: "another" }, previous), ["", "", "540.21", ""]);
  for (const role of ["fixed", "adaptive"]) {
    assert.equal(requestFor(previous, role).analysis_job_id, "analysis-one");
  }
});
