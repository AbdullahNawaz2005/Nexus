/** v1 wire contracts. These describe backend data only. */
import { z } from "zod";
const id = z.string().min(1);
const seconds = z.number().nonnegative();
const count = z.number().int().nonnegative();
const direction = z.enum(["north","south","east","west"]);
/** Incoming vehicles/hour. Simulation requests must specify all approaches. */
export const trafficDemand = z.record(direction, seconds);
export type TrafficDemand = z.infer<typeof trafficDemand>;
export const controllerConfig = z.discriminatedUnion("kind", [
  z.object({ kind:z.literal("fixed_time"), plan_id:id }),
  z.object({ kind:z.literal("mamdani"), rule_set_id:id }),
]);
export type ControllerConfig = z.infer<typeof controllerConfig>;
export const simulationRequest = z.object({
  network_id:id, demand:trafficDemand, seed:count, duration_s:seconds.positive(),
  controller:controllerConfig, analysis_job_id:id.nullable(),
});
export type SimulationRequest = z.infer<typeof simulationRequest>;
const error = z.object({code:id,message:id});
function job<T extends z.ZodType>(result:T){
  const base=z.object({id,source:z.literal("backend")});
  return z.discriminatedUnion("status",[
    base.extend({status:z.literal("queued")}),
    base.extend({status:z.literal("running"),progress:z.number().min(0).max(1).nullable()}),
    base.extend({status:z.literal("succeeded"),result}),
    base.extend({status:z.literal("cancelled")}),
    base.extend({status:z.literal("failed"),error}),
  ]);
}
/** Absent approaches mean unobserved. Zero is an observed zero. */
export const videoAnalysisJob=job(z.object({
  duration_s:seconds.positive(),unique_vehicles:count,
  observed_demand:z.partialRecord(direction,seconds),
}));
export type VideoAnalysisJob=z.infer<typeof videoAnalysisJob>;
export const metrics=z.object({mean_stopped_s:seconds.nullable(),mean_queue_vehicles:seconds,exited_vehicles:count});
export type Metrics=z.infer<typeof metrics>;
export const simulationStatus=job(z.object({request:simulationRequest,metrics}));
export type SimulationStatus=z.infer<typeof simulationStatus>;
/** World meters relative to junction center, +x east, +y north. */
export const vehicleTrajectory=z.object({vehicle_id:id,approach:direction,turn:z.enum(["left","straight","right"]),x_m:z.number(),y_m:z.number(),heading_deg:z.number().min(0).lt(360)});
export type VehicleTrajectory=z.infer<typeof vehicleTrajectory>;
export const signalState=z.record(direction,z.enum(["red","amber","green"]));
export type SignalState=z.infer<typeof signalState>;
export const replayPage=z.object({source:z.literal("backend"),run_id:id,next_cursor:id.nullable(),frames:z.array(z.object({time_s:seconds,signals:signalState,vehicles:z.array(vehicleTrajectory)}))});
export const comparisonRequest=z.object({fixed_run_id:id,adaptive_run_id:id}).refine(v=>v.fixed_run_id!==v.adaptive_run_id,"Two different runs are required");
export const comparisonResult=z.object({source:z.literal("backend"),runs:comparisonRequest,network_id:id,demand:trafficDemand,duration_s:seconds.positive(),seed:count,fixed:metrics,adaptive:metrics});
export type ComparisonResult=z.infer<typeof comparisonResult>;
export const apiError=z.object({error});
