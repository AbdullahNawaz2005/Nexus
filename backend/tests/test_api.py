import json
from pathlib import Path
import subprocess
from threading import Event
import time

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.core.config import settings
from backend.services import simulation_service
from backend.sumo import runner
from tests.test_sumo import make_request

API = "/api/v1"
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


@pytest.fixture
def client():
    with TestClient(create_app()) as client:
        yield client


def submit(client, body):
    response = client.post(f"{API}/simulations", json=body.model_dump(mode="json"))
    assert response.status_code == 202, response.text
    return response.json()


def wait_for_completion(client, job_id):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        response = client.get(f"{API}/simulations/{job_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] not in {"queued", "running"}:
            return body
        time.sleep(0.02)
    pytest.fail(f"Job {job_id} did not complete")


def assert_frontend_contract(payloads):
    """Validate actual HTTP payloads with the frontend's own Zod wire schemas."""
    script = """
        import * as contracts from './src/api/contracts.ts';
        import { z } from 'zod';
        import { readFileSync } from 'node:fs';
        import assert from 'node:assert/strict';
        const schemas = JSON.parse(readFileSync('docs/api-schemas.json', 'utf8'));
        const payloads = JSON.parse(readFileSync(0, 'utf8'));
        for (const [schema, value] of payloads) {
            assert.deepEqual(contracts[schema].parse(value), value);
            assert.deepEqual(z.fromJSONSchema(schemas[schema]).parse(value), value);
        }
    """
    result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=FRONTEND,
                            input=json.dumps(payloads), text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr


def test_api_real_replay_and_comparisons(client):
    queued = submit(client, make_request(duration=20))
    adaptive = submit(client, make_request(adaptive=True, duration=20))
    fixed_id, adaptive_id = queued["id"], adaptive["id"]
    fixed_result = wait_for_completion(client, fixed_id)
    adaptive_result = wait_for_completion(client, adaptive_id)
    assert fixed_result["status"] == adaptive_result["status"] == "succeeded"
    assert client.post(f"{API}/simulations/{fixed_id}/cancel").json() == fixed_result

    validations = [("simulationStatus", value) for value in (queued, fixed_result, adaptive_result)]
    validations.append(("simulationRequest", fixed_result["result"]["request"]))
    times = []
    trajectories = []
    cursor = None
    while True:
        response = client.get(f"{API}/simulations/{fixed_id}/replay",
                              params={} if cursor is None else {"cursor": cursor})
        assert response.status_code == 200
        page = response.json()
        assert page["run_id"] == fixed_id
        assert len(page["frames"]) <= 100
        validations.append(("replayPage", page))
        times.extend(frame["time_s"] for frame in page["frames"])
        trajectories.extend(car for frame in page["frames"] for car in frame["vehicles"])
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert times == [i / 10 for i in range(201)]
    assert trajectories
    assert all(-100 <= car[axis] <= 100 for car in trajectories for axis in ("x_m", "y_m"))
    bad_cursor = client.get(f"{API}/simulations/{fixed_id}/replay", params={"cursor": "-1"})
    assert bad_cursor.status_code == 422
    validations.append(("apiError", bad_cursor.json()))

    comparison = {"fixed_run_id": fixed_id, "adaptive_run_id": adaptive_id}
    response = client.post(f"{API}/comparisons", json=comparison)
    assert response.status_code == 200, response.text
    assert response.json()["fixed"] == fixed_result["result"]["metrics"]
    assert response.json()["adaptive"] == adaptive_result["result"]["metrics"]
    validations.append(("comparisonResult", response.json()))
    reversed_runs = client.post(f"{API}/comparisons", json={
        "fixed_run_id": adaptive_id, "adaptive_run_id": fixed_id,
    })
    assert reversed_runs.status_code == 409
    assert reversed_runs.json()["error"]["code"] == "run_mismatch"
    wrong_seed = submit(client, make_request(adaptive=True, duration=20, seed=43))["id"]
    assert wait_for_completion(client, wrong_seed)["status"] == "succeeded"
    comparison["adaptive_run_id"] = wrong_seed
    mismatch = client.post(f"{API}/comparisons", json=comparison)
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "run_mismatch"
    validations.extend(("apiError", response.json()) for response in (mismatch, reversed_runs))
    assert_frontend_contract(validations)


def test_envelopes_and_unconfigured_analysis_routes(client, monkeypatch, tmp_path):
    monkeypatch.setenv('TRAFFIC_MODEL', str(tmp_path / 'missing.pt'))
    body = make_request().model_dump(mode="json")
    invalid = client.post(f"{API}/simulations", json={**body, "demand": {"north": -1}})
    missing = client.get(f"{API}/simulations/missing")
    unknown_provenance = client.post(f"{API}/simulations", json={**body, "analysis_job_id": "missing"})
    malformed = client.post(f"{API}/simulations", content="{")
    missing_nullable = client.post(f"{API}/simulations",
                                   json={key: value for key, value in body.items() if key != "analysis_job_id"})
    unsupported = client.post(f"{API}/analysis-jobs", files={"video": ("clip.txt", b"hello")})
    empty = client.post(f"{API}/analysis-jobs", files={"video": ("clip.mp4", b"", "video/mp4")})
    method = client.put(f"{API}/simulations")
    failures = [(invalid, 422, "invalid_demand"), (missing, 404, "not_found"),
                (unknown_provenance, 404, "analysis_job_not_found"), (malformed, 422, "validation_error"),
                (missing_nullable, 422, "validation_error"), (unsupported, 415, "unsupported_media"),
                (empty, 400, "empty_file"), (method, 405, "method_not_allowed")]
    for response, code, name in failures:
        assert response.status_code == code
        assert response.json()["error"]["code"] == name
    assert client.options(f"{API}/simulations", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
    }).headers["access-control-allow-origin"] == "http://localhost:5173"
    created = client.post(f"{API}/analysis-jobs", files={"video": ("clip.mp4", b"video", "video/mp4")})
    assert created.status_code == 202
    url = f"{API}/analysis-jobs/{created.json()['id']}"
    for _ in range(200):
        failed = client.get(url).json()
        if failed["status"] == "failed":
            break
        time.sleep(0.01)
    assert failed["status"] == "failed" and failed["error"]["code"] == "analysis_unavailable"
    assert client.post(url + "/cancel").json() == failed
    assert_frontend_contract(
        [("apiError", response.json()) for response, _, _ in failures]
        + [("videoAnalysisJob", value) for value in (created.json(), failed)]
    )


@pytest.fixture
def sumo_processes(monkeypatch):
    records = []
    popen = subprocess.Popen

    def track(command, *args, **kwargs):
        process = popen(command, *args, **kwargs)
        if Path(command[0]).stem.lower() == "sumo":
            records.append((process, Path(command[command.index("--net-file") + 1]).parent))
        return process

    monkeypatch.setattr(runner.subprocess, "Popen", track)
    return records


def test_cancel_queued_and_running_cleans_real_sumo(client, sumo_processes, monkeypatch):
    stepped = Event()

    def observe(request, schedule, stop, progress):
        def on_progress(value):
            progress(value)
            stepped.set()
            stop.wait(timeout=10)  # Hold a live TraCI instance while driving HTTP cancellation.

        return runner.run_simulation(request, schedule, stop, on_progress)

    monkeypatch.setattr(simulation_service, "run_simulation", observe)
    current = submit(client, make_request(duration=600))["id"]
    assert stepped.wait(timeout=10)
    running = client.get(f"{API}/simulations/{current}").json()
    assert running["status"] == "running" and 0 < running["progress"] < 1
    queued = submit(client, make_request(adaptive=True, duration=600))["id"]
    early = client.get(f"{API}/simulations/{current}/replay")
    assert early.status_code == 409
    for job_id in (queued, current):
        response = client.post(f"{API}/simulations/{job_id}/cancel")
        assert response.status_code == 200
        assert response.json()["status"] == "cancelled"
        assert client.post(f"{API}/simulations/{job_id}/cancel").json() == response.json()
    (process, workdir), = sumo_processes
    assert process.poll() is not None
    assert not workdir.exists()
    assert_frontend_contract([("simulationStatus", running), ("simulationStatus", response.json()),
                             ("apiError", early.json())])


def test_failed_step_also_cleans_real_sumo(client, sumo_processes, monkeypatch):
    def fail(_junction):
        raise RuntimeError("Test-injected error after SUMO startup")

    monkeypatch.setattr(runner.Junction, "vehicles", fail)
    job = submit(client, make_request(duration=2))
    status = wait_for_completion(client, job["id"])
    assert status["status"] == "failed"
    assert status["error"]["code"] == "simulation_failed"
    (process, workdir), = sumo_processes
    assert process.poll() is not None
    assert not workdir.exists()
    assert_frontend_contract([("simulationStatus", status)])


def test_shutdown_cancels_active_sumo(sumo_processes, monkeypatch):
    stepped = Event()

    def observe(request, schedule, stop, progress):
        def on_progress(value):
            progress(value)
            stepped.set()
            stop.wait(timeout=10)

        return runner.run_simulation(request, schedule, stop, on_progress)

    monkeypatch.setattr(simulation_service, "run_simulation", observe)
    app = create_app()
    with TestClient(app) as client:
        job = submit(client, make_request(duration=600))
        assert stepped.wait(timeout=10)
    assert app.state.simulations.status(job["id"]).status == "cancelled"
    (process, workdir), = sumo_processes
    assert process.poll() is not None
    assert not workdir.exists()


def test_missing_sumo_returns_actionable_envelope(client, monkeypatch):
    monkeypatch.setattr(settings, "SUMO_BINARY", "traffic-ai-missing-sumo.exe")
    response = client.post(f"{API}/simulations", json=make_request().model_dump(mode="json"))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "sumo_unavailable"
    assert "SUMO_HOME" in response.json()["error"]["message"]
    assert_frontend_contract([("apiError", response.json())])


def test_failed_sumo_startup_reports_failure(client, monkeypatch):
    # Real netconvert exits when passed the SUMO server options.
    monkeypatch.setattr(settings, "SUMO_BINARY", settings.find_sumo_tool("netconvert"))
    job = submit(client, make_request(duration=2))
    failed = wait_for_completion(client, job["id"])
    assert failed["status"] == "failed"
    assert failed["error"]["code"] == "sumo_startup_failed"
    assert "SUMO_HOME" in failed["error"]["message"]
    assert_frontend_contract([("simulationStatus", failed)])


def test_submission_retry_reuses_real_job_and_rejects_changed_inputs(client, sumo_processes):
    headers = {"Idempotency-Key": "retry-after-lost-response"}
    body = make_request(duration=2).model_dump(mode="json")
    preflight = client.options(f"{API}/simulations", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,idempotency-key",
    })
    assert preflight.status_code == 200
    first = client.post(f"{API}/simulations", json=body, headers=headers)
    retry = client.post(f"{API}/simulations", json=body, headers=headers)
    assert first.status_code == retry.status_code == 202
    assert first.json() == retry.json()
    conflict = client.post(f"{API}/simulations", json={**body, "seed": 43}, headers=headers)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "submission_conflict"
    assert wait_for_completion(client, first.json()["id"])["status"] == "succeeded"
    (process, workdir), = sumo_processes
    assert process.poll() is not None
    assert not workdir.exists()



def test_hosted_mode_serves_frontend_and_declines_video(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>Nexus</title>")
    monkeypatch.setenv("TRAFFIC_STATIC_DIR", str(tmp_path))
    monkeypatch.setenv("TRAFFIC_VISION_ENABLED", "0")
    with TestClient(create_app()) as client:
        assert "Nexus" in client.get("/").text
        assert client.get("/openapi.json").json()["info"]["title"]
        assert client.get("/api/v1/simulations/missing").json()["error"]["code"] == "not_found"
        response = client.post("/api/v1/analysis-jobs", files={"video": ("a.mp4", b"x", "video/mp4")})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "analysis_unavailable"
