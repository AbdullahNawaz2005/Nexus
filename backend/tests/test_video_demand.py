"""Video demand admission and integration with real paired SUMO runs."""

from copy import deepcopy

import pytest

from backend.schemas.models import TrafficMeasurementResult, VideoAnalysisJobSucceeded, VideoAnalysisResult
from backend.services.video_demand import assess_demand
from tests.test_api import API, assert_frontend_contract, client, wait_for_completion
from tests.test_sumo import make_request


def assessment(**changes):
    report = {
        "valid_samples": 60,
        "invalid_timestamp_samples": 0,
        "observation_s": 12,
        "approaches": {
            "East": {"inbound_count": 3, "observed_tracks": 5,
                     "peak_queued_vehicles": 2, "peak_stopped_vehicles": 2,
                     "waiting_vehicle_seconds": 5},
            "West": {"inbound_count": 1, "observed_tracks": 1,
                     "peak_queued_vehicles": 0, "peak_stopped_vehicles": 0,
                     "waiting_vehicle_seconds": 0},
            "North": {"inbound_count": 0, "observed_tracks": 0,
                      "peak_queued_vehicles": 0, "peak_stopped_vehicles": 0,
                      "waiting_vehicle_seconds": 0},
        },
    }
    return TrafficMeasurementResult.model_validate(report | changes)


def test_adapter_uses_only_evidenced_direction_and_timestamp_denominator():
    rates, exclusions = assess_demand(12.5, assessment(observation_s=11.4))
    assert rates == {"east": 947.37}
    assert "No vehicle tracks" in exclusions["north"]
    assert "No calibrated observation" in exclusions["south"]
    assert "Fewer than two" in exclusions["west"]


@pytest.mark.parametrize("changes, reason", [
    ({"observation_s": None}, "Reanalyze"),
    ({"observation_s": 9.999}, "less than 10"),
    ({"observation_s": 10}, "incomplete"),
    ({"observation_s": 12.6}, "incomplete"),
    ({"invalid_timestamp_samples": 5}, "incomplete"),
    ({"valid_samples": 0}, "incomplete"),
    ({"approaches": {}}, "No calibrated observation"),
])
def test_adapter_rejects_missing_insufficient_or_unreliable_data(changes, reason):
    rates, exclusions = assess_demand(12.5, assessment(**changes))
    assert rates == {}
    assert reason in exclusions["east"]


def test_inconsistent_tracks_cannot_supply_demand():
    report = assessment()
    report.approaches["East"].observed_tracks = 1
    rates, explanations = assess_demand(12.5, report)
    assert rates == {} and "inconsistent" in explanations["east"]


def test_video_scenario_through_real_pair_replay_and_comparison(client):
    measurements = assessment()
    rates, exclusions = assess_demand(12.5, measurements)
    result = VideoAnalysisResult(duration_s=12.5, unique_vehicles=6,
                                 observed_demand=rates, traffic_measurements=measurements,
                                 demand_exclusions=exclusions)
    for job_id in ("camera-job", "other-camera-job"):
        client.app.state.analysis_jobs.jobs[job_id] = VideoAnalysisJobSucceeded(id=job_id, result=result)
    analysis = client.get(f"{API}/analysis-jobs/camera-job").json()
    assert_frontend_contract([("videoAnalysisJob", analysis)])

    body = make_request(duration=30).model_dump(mode="json")
    body["analysis_job_id"] = "camera-job"
    body["demand"] = dict(north=120, south=0, east=900, west=60)
    altered = deepcopy(body)
    altered["demand"]["east"] = 899
    mismatch = client.post(f"{API}/simulations", json=altered)
    assert mismatch.status_code == 422 and mismatch.json()["error"]["code"] == "video_demand_mismatch"
    incomplete = deepcopy(body)
    del incomplete["demand"]["south"]
    assert client.post(f"{API}/simulations", json=incomplete).status_code == 422

    fixed = client.post(f"{API}/simulations", json=body)
    assert fixed.status_code == 202, fixed.text
    request = make_request(adaptive=True, duration=30).model_dump(mode="json")
    body["controller"] = request["controller"]
    adaptive = client.post(f"{API}/simulations", json=body)
    assert adaptive.status_code == 202, adaptive.text
    fixed_id, adaptive_id = fixed.json()["id"], adaptive.json()["id"]
    for job_id in (fixed_id, adaptive_id):
        run = wait_for_completion(client, job_id)
        assert run["status"] == "succeeded", run
        assert run["result"]["request"]["analysis_job_id"] == "camera-job"
        assert run["result"]["request"]["demand"] == body["demand"]
        cursor = None
        frames = []
        while True:
            page = client.get(f"{API}/simulations/{job_id}/replay",
                              params={"cursor": cursor} if cursor else {})
            frames.extend(page.json()["frames"])
            cursor = page.json()["next_cursor"]
            if cursor is None:
                break
        assert frames[-1]["time_s"] == 30
        assert all(sum(color != "red" for color in f["signals"].values()) <= 1 for f in frames)

    pair = dict(fixed_run_id=fixed_id, adaptive_run_id=adaptive_id)
    assert client.post(f"{API}/comparisons", json=pair).status_code == 200
    body["analysis_job_id"] = "other-camera-job"
    other = client.post(f"{API}/simulations", json=body).json()["id"]
    assert wait_for_completion(client, other)["status"] == "succeeded"
    pair["adaptive_run_id"] = other
    assert client.post(f"{API}/comparisons", json=pair).status_code == 409
