"""Exercise the API lifecycle with an isolated lightweight worker subprocess."""

import io
import json
import subprocess
import sys
import time

from fastapi.testclient import TestClient
from backend.main import create_app
from tests.test_api import assert_frontend_contract


def test_worker_artifacts_and_cancellation(tmp_path, monkeypatch):
    model = tmp_path / "fixture.pt"
    model.touch()
    monkeypatch.setenv("TRAFFIC_MODEL", str(model))
    real_popen = subprocess.Popen
    calibration = {
        "camera_id": "fixture", "schema_version": 2, "coordinate_space": "upright_normalized",
        "reference": {"width": 80, "height": 64}, "regions": [{
            "id": "north", "approach": "North", "polygon": [[0,0], [1,0], [1,1], [0,1]],
            "counting_line": [[.1,.3],[.9,.3]], "stop_line": [[.1,.7],[.9,.7]],
        }],
    }

    def spawn(args, **kwargs):
        if args[1:4] != ["-m", "backend.vision", "analyze"]:
            return real_popen(args, **kwargs)
        task = args[args.index("analyze") + 1 :]
        if "--calibration" in task:
            from pathlib import Path
            assert task[task.index("--output-height") + 1] == "original"
            assert json.loads(Path(task[task.index("--calibration") + 1]).read_text()) == calibration
        code = """
import json,sys,time
from pathlib import Path
data=Path(sys.argv[1]).read_bytes()
print(json.dumps({"progress":0.4}),flush=True)
if data==b"slow": time.sleep(60)
out=Path(sys.argv[2])
out.mkdir()
result = {"video":{"duration_s":2},"unique_observed_tracks":1}
if "--calibration" in sys.argv:
    p = Path(sys.argv[sys.argv.index("--calibration") + 1])
    (out/"calibration.json").write_bytes(p.read_bytes())
    result["traffic_measurements"] = {"valid_samples":2,"invalid_timestamp_samples":0,"approaches":{"North":{
        "inbound_count":1,"peak_queued_vehicles":0,"peak_stopped_vehicles":0,"waiting_vehicle_seconds":0,
    }}}
(out/"analysis.json").write_text(json.dumps(result))
"""
        return real_popen([sys.executable, "-c", code, *task], **kwargs)

    monkeypatch.setattr(subprocess, "Popen", spawn)
    with TestClient(create_app()) as client:
        base = "/api/v1/analysis-jobs"
        assert client.post(base + "/calibration/validate", data={
            "calibration": json.dumps(calibration),
        }).json() == {"valid": True}
        invalid = client.post(base, files={"video": ("clip.mp4", b"fake")}, data={"calibration": "{}"})
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "invalid_calibration"
        assert not client.app.state.analysis_jobs.jobs
        for content in (b"short", b"calibrated", b"slow"):
            created = client.post(
                "/api/v1/analysis-jobs",
                files={"video": ("../source.mp4", io.BytesIO(content), "video/mp4")},
                data={"calibration": json.dumps(calibration), "output_height": "original"}
                if content == b"calibrated" else None,
            )
            assert created.status_code == 202
            key = created.json()["id"]
            url = "/api/v1/analysis-jobs/" + key
            for _ in range(300):
                job = client.get(url).json()
                if (
                    job["status"] == "succeeded"
                    or content == b"slow"
                    and job.get("progress") == 0.4
                ):
                    break
                time.sleep(0.01)
            if content != b"slow":
                if content == b"calibrated":
                    assert client.get(url + "/artifacts/calibration.json").json() == calibration
                    assert job["result"]["traffic_measurements"]["approaches"]["North"]["inbound_count"] == 1
                else:
                    assert client.get(url + "/artifacts/calibration.json").status_code == 404
                assert {key: value for key, value in job["result"].items() if key not in {"traffic_measurements", "demand_exclusions"}} == {
                    "duration_s": 2.0,
                    "unique_vehicles": 1,
                    "observed_demand": {},
                }
                assert (
                    client.get(url + "/artifacts/analysis.json").json()[
                        "unique_observed_tracks"
                    ]
                    == 1
                )
                assert client.get(url + "/artifacts/input.mp4").status_code == 404
                assert_frontend_contract([("videoAnalysisJob", job)])
                response = client.post(
                    "/api/v1/simulations",
                    json=dict(
                        network_id="junction-v1",
                        demand=dict(north=0, south=0, east=0, west=0),
                        seed=1,
                        duration_s=2,
                        analysis_job_id=key,
                        controller={"kind": "fixed_time", "plan_id": "plan-v1"},
                    ),
                )
                assert response.status_code == 409
                assert response.json()["error"]["code"] == (
                    "insufficient_video_demand" if content == b"calibrated" else "uncalibrated_analysis"
                )
            else:
                assert job["progress"] == 0.4
                assert client.post(url + "/cancel").json()["status"] == "cancelled"
                assert client.get(url + "/artifacts/analysis.json").status_code == 404
                directory = client.app.state.analysis_jobs.root / key
                for _ in range(300):
                    if not directory.exists():
                        break
                    time.sleep(0.01)
                assert not directory.exists()
