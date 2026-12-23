import type { z } from "zod";
import * as Wire from "./contracts.ts";
type Contracts = typeof Wire;
export class ApiError extends Error {
  constructor(message:string, readonlyStatus:number){super(message);this.status=readonlyStatus}
  readonly status:number;
}
/** Validated transport for the configured Traffic API base URL. */
export function createTrafficApi(baseUrl:string, transport:typeof fetch=fetch){
  const base=new URL(baseUrl); const key=encodeURIComponent;
  async function request<T extends z.ZodType>(
    path:string, schema:(contracts:Contracts)=>T, init:RequestInit|((contracts:Contracts)=>RequestInit),
  ){
    const options = typeof init === "function" ? init(Wire) : init;
    options.signal?.throwIfAborted();
    const response=await transport(new URL(base.pathname.replace(/\/$/,"")+path,base),options);
    const body:unknown=await response.json().catch(()=>null);
    if(!response.ok){const parsed=Wire.apiError.safeParse(body);throw new ApiError(parsed.success?parsed.data.error.message:"Request failed ("+response.status+")",response.status)}
    return schema(Wire).parse(body);
  }
  const json=(body:unknown,signal?:AbortSignal,key?:string):RequestInit=>({
    method:"POST",
    headers:{"Content-Type":"application/json",...(key?{"Idempotency-Key":key}:{})},
    body:JSON.stringify(body),
    signal,
  });
  return {
    analyze(file: File, signal?: AbortSignal, options?: { outputHeight: "720" | "original"; calibration?: Wire.CameraCalibration }) {
      const body = new FormData();
      body.append("video", file);
      if (options) body.append("output_height", options.outputHeight);
      if (options?.calibration) body.append("calibration", JSON.stringify(options.calibration));
      return request("/analysis-jobs", c => c.videoAnalysisJob, { method: "POST", body, signal });
    },
    validateCalibration(calibration: Wire.CameraCalibration) {
      const body = new FormData();
      body.append("calibration", JSON.stringify(calibration));
      return request("/analysis-jobs/calibration/validate", c => c.calibrationValidation, { method: "POST", body });
    },
    analysis(id:string,signal?:AbortSignal){return request("/analysis-jobs/"+key(id),c=>c.videoAnalysisJob,{signal})},
    cancelAnalysis(id:string,signal?:AbortSignal){return request("/analysis-jobs/"+key(id)+"/cancel",c=>c.videoAnalysisJob,{method:"POST",signal})},
    simulate(input:Wire.SimulationRequest,signal?:AbortSignal,key?:string){return request("/simulations",c=>c.simulationStatus,c=>json(c.simulationRequest.parse(input),signal,key))},
    simulation(id:string,signal?:AbortSignal){return request("/simulations/"+key(id),c=>c.simulationStatus,{signal})},
    cancelSimulation(id:string,signal?:AbortSignal){return request("/simulations/"+key(id)+"/cancel",c=>c.simulationStatus,{method:"POST",signal})},
    replay(id:string,cursor?:string,signal?:AbortSignal){return request("/simulations/"+key(id)+"/replay"+(cursor?"?cursor="+key(cursor):""),c=>c.replayPage,{signal})},
    compare(input:z.infer<typeof Wire.comparisonRequest>,signal?:AbortSignal){return request("/comparisons",c=>c.comparisonResult,c=>json(c.comparisonRequest.parse(input),signal))},
  };
}
