import test from "node:test";
import assert from "node:assert/strict";
import {createTrafficApi,ApiError} from "../src/api/client.ts";
const base="https://example.invalid/api/v1";

test("recorded analysis carries the geometry and export choice while keeping measurement results separate", async () => {
  const calibration = {
    schema_version: 2, coordinate_space: "upright_normalized", camera_id: "fixture",
    reference: { width: 1280, height: 720 },
    regions: [{ id: "n", approach: "North", polygon: [[0,0],[1,0],[1,1]],
      counting_line: [[.3,.1],[.8,.1]], stop_line: [[.4,.3],[.8,.3]] }],
  };
  const calls = [];
  const api = createTrafficApi(base, async (url, init) => {
    calls.push(url.pathname);
    if (init.method === "POST") {
      assert.deepEqual(JSON.parse(init.body.get("calibration")), calibration);
      if (url.pathname.endsWith("/validate")) return Response.json({ valid: true });
      assert.equal(init.body.get("video").name, "fixture.mp4");
      assert.equal(init.body.get("output_height"), "original");
      return Response.json({ status: "queued", id: "run", source: "backend" });
    }
    return Response.json({ status: "succeeded", id: "run", source: "backend", result: {
      duration_s: 1.7, unique_vehicles: 1, observed_demand: {},
      traffic_measurements: { valid_samples: 4, invalid_timestamp_samples: 0,
        approaches: { North: { inbound_count: 1, peak_queued_vehicles: 0, peak_stopped_vehicles: 0,
          waiting_vehicle_seconds: 0 } } },
    } });
  });
  await api.validateCalibration(calibration);
  await api.analyze(new File(["clip"], "fixture.mp4"), undefined, { outputHeight: "original", calibration });
  const result = (await api.analysis("run")).result;
  assert.deepEqual(result.observed_demand, {});
  assert.equal(result.traffic_measurements.approaches.North.inbound_count, 1);
  assert.equal(result.traffic_measurements.approaches.South, undefined);
  assert.deepEqual(calls, ["/api/v1/analysis-jobs/calibration/validate", "/api/v1/analysis-jobs", "/api/v1/analysis-jobs/run"]);
});
test("encodes ids and validates backend provenance", async()=>{
 let path;const api=createTrafficApi(base,async url=>{path=url.pathname;return Response.json({source:"demo",id:"a",status:"queued"})});
 await assert.rejects(api.analysis("a/b"));assert.equal(path,"/api/v1/analysis-jobs/a%2Fb");
});
test("cancellation uses server status and forwards abort signal",async()=>{
 const signal=new AbortController().signal;
 const api=createTrafficApi(base,async(url,init)=>{assert.equal(init.method,"POST");assert.equal(init.signal,signal);assert.equal(url.pathname,"/api/v1/simulations/run/cancel");return Response.json({source:"backend",id:"run",status:"cancelled"})});
 assert.equal((await api.cancelSimulation("run",signal)).status,"cancelled");
});
test("comparison conflicts keep HTTP status and message",async()=>{
 const api=createTrafficApi(base,async()=>Response.json({error:{code:"mismatch",message:"Different arrivals"}},{status:409}));
 await assert.rejects(api.compare({fixed_run_id:"a",adaptive_run_id:"b"}),e=>e instanceof ApiError&&e.status===409&&e.message==="Different arrivals");
});