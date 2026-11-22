import test from "node:test";
import assert from "node:assert/strict";
import {createTrafficApi,ApiError} from "../src/api/client.ts";
const base="https://example.invalid/api/v1";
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