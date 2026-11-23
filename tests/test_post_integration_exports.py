"""Real local HTTP and ZIP-content regressions for public/reviewer export policy."""

import asyncio
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from types import SimpleNamespace

import pandas as pd
import pytest

from packages.benchmark.exporter import DatasetExporter
from packages.benchmark.schemas import RunManifest, TaskRecord, ValidationCheck, ValidationReportRecord
from packages.benchmark.storage import BenchmarkStorage


@pytest.fixture(scope="module")
def export_api(tmp_path_factory):
    runtime = tmp_path_factory.mktemp("export-http")
    repository = Path(__file__).resolve().parents[1]
    reviewer_key = f"export-test-{uuid.uuid4().hex}"
    environment = os.environ.copy()
    environment.update({
        "PYTHONPATH": str(repository), "APP_ENV": "test", "REVIEWER_API_KEY": reviewer_key,
        "OPENROUTER_API_KEY": "", "DB_PATH": str(runtime / "configured.db"),
        "DATA_DIR": str(runtime / "artifacts"),
    })
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with (runtime / "server.log").open("w") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "services.api.main:app", "--host", "127.0.0.1", "--port", str(port)],
            cwd=runtime, env=environment, stdout=log, stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        base = f"http://127.0.0.1:{port}"
        try:
            for _ in range(100):
                if process.poll() is not None:
                    pytest.fail("Local export test server exited before startup")
                try:
                    with urllib.request.urlopen(base + "/health", timeout=0.2):
                        break
                except (OSError, urllib.error.URLError):
                    time.sleep(0.1)
            else:
                pytest.fail("Local export test server did not start")
            payload = {
                "family": "manufacturing_defects", "count": 10, "seed": 42,
                "difficulty_levels": [1, 2, 3],
                "defect_options": {"classes": ["stain"], "surface": "ceramic_tile"},
            }
            request = urllib.request.Request(base + "/api/v1/runs", json.dumps(payload).encode(),
                                             {"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=20) as response:
                run = json.load(response)
            run_id = run["run_id"]
            with urllib.request.urlopen(base + f"/api/v1/runs/{run_id}/tasks", timeout=10) as response:
                tasks = json.load(response)
            accepted_ids = {task["task_id"] for task in tasks if task["validation_status"] == "accepted"}
            assert 0 < len(accepted_ids) < len(tasks), "Fixture must exercise accepted and rejected tasks"
            yield {"base": base, "run_id": run_id, "key": reviewer_key,
                   "runtime": runtime,
                   "accepted_ids": accepted_ids, "all_ids": {task["task_id"] for task in tasks}}
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def request_export(api, format, private=False, credential=None):
    header = {"X-Reviewer-Key": credential} if credential else {}
    request = urllib.request.Request(
        api["base"] + f"/api/v1/runs/{api['run_id']}/export?include_answer_key={str(private).lower()}&format={format}",
        headers=header,
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        assert response.status == 200
        return response.read()


def records(archive, filename):
    data = archive.read(filename)
    if filename.endswith(".parquet"):
        return pd.read_parquet(io.BytesIO(data)).to_dict("records")
    return [json.loads(line) for line in data.splitlines() if line.strip()]


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
@pytest.mark.parametrize("credential", ["none", "incorrect", "correct"])
def test_explicit_public_export_is_safe_with_any_reviewer_state(export_api, format, credential):
    key = {"none": None, "incorrect": "incorrect-export-key", "correct": export_api["key"]}[credential]
    with zipfile.ZipFile(io.BytesIO(request_export(export_api, format, credential=key))) as archive:
        names = archive.namelist()
        assert not any(name.startswith(("answer_key", "private/")) for name in names)
        tasks = records(archive, f"tasks.{format}")
        assert {task["task_id"] for task in tasks} == export_api["accepted_ids"]
        assert all(task["validation_status"] == "accepted" for task in tasks)
        assert {name for name in names if name.startswith("images/")} == {task["image_path"] for task in tasks}
        assert all(not {"reference_answer", "oracle_inputs", "instances", "mask_path"} & set(task) for task in tasks)
        assert {item["task_id"] for item in records(archive, f"validation.{format}")} == export_api["accepted_ids"]
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["export_scope"] == "accepted_tasks"
        assert manifest["exported_tasks"] == len(export_api["accepted_ids"])
        assert "defect_options" not in manifest.get("config", {})
        assert "class_distribution" not in manifest
        assert not any(name.startswith(("answer_key", "private")) for name in manifest.get("artifacts", {}).values())
        assert export_api["key"].encode() not in b"".join(archive.read(name) for name in names)


@pytest.mark.parametrize("credential", [None, "incorrect-export-key"])
def test_privileged_export_requires_valid_authorization(export_api, credential):
    with pytest.raises(urllib.error.HTTPError) as error:
        request_export(export_api, "jsonl", private=True, credential=credential)
    assert error.value.code == 403


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
def test_explicit_reviewer_export_retains_privileged_audit_data(export_api, format):
    with zipfile.ZipFile(io.BytesIO(request_export(export_api, format, private=True, credential=export_api["key"]))) as archive:
        names = archive.namelist()
        assert f"answer_key.{format}" in names
        assert any(name.startswith("private/masks/") for name in names)
        assert any(name.startswith("private/annotations/") for name in names)
        assert {task["task_id"] for task in records(archive, f"tasks.{format}")} == export_api["all_ids"]
        assert {key["task_id"] for key in records(archive, f"answer_key.{format}")} == export_api["all_ids"]


VALIDATION_CANARIES = ("private-check-canary", "private-code-canary", "oracle-detail-canary")
MANIFEST_CANARIES = ("manifest-top-canary", "manifest-config-canary", "manifest-artifact-canary")


@pytest.fixture(scope="module")
def legacy_canary_api(export_api):
    """A separate persisted run models old custom validation/private manifest fields."""
    runtime = export_api["runtime"]
    storage = BenchmarkStorage(db_path=runtime / "configured.db", data_dir=runtime / "artifacts")
    source = next(task for task in storage.get_tasks(export_api["run_id"], limit=100)
                  if task["validation_status"] == "accepted")
    run_id = f"legacy_canary_{uuid.uuid4().hex[:8]}"
    task = TaskRecord(**{**source, "run_id": run_id, "task_id": run_id + "_task"})
    answer = storage.get_answer_key_map(export_api["run_id"])[source["task_id"]].model_copy(
        update={"task_id": task.task_id})
    # Custom historical reports may have private text in nominal name/code fields.
    validation = ValidationReportRecord(task_id=task.task_id, accepted=True, validator_version="legacy-fixture",
        checks=[ValidationCheck(name=VALIDATION_CANARIES[0], passed=True, details=VALIDATION_CANARIES[2]),
                ValidationCheck(name="question_visibility", passed=True, details=VALIDATION_CANARIES[2])],
        rejection_codes=[VALIDATION_CANARIES[1]])
    manifest = RunManifest(run_id=run_id, total_generated=1, total_accepted=1,
        config={"family": task.family, "seed": task.seed,
                "private_review_notes": {"note": MANIFEST_CANARIES[1]}},
        artifacts={"reviewer_notes": "private/" + MANIFEST_CANARIES[2]})
    storage.save_run(manifest, [task], [answer], [validation])
    run_dir = storage.get_run_dir(run_id)
    image = run_dir / task.image_path
    image.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(storage.get_run_dir(export_api["run_id"]) / source["image_path"], image)
    DatasetExporter.export_run_artifacts(run_dir, manifest, [task], [answer], [validation])
    # These cached files reproduce the prior sanitizer, including unsafe name/code text.
    legacy_public = validation.model_dump()
    for check in legacy_public["checks"]:
        check["details"] = "Check passed"
    (run_dir / "validation_public.jsonl").write_text(json.dumps(legacy_public) + "\n", encoding="utf-8")
    frame = pd.DataFrame([{**legacy_public, "checks": json.dumps(legacy_public["checks"])}])
    frame.to_parquet(run_dir / "validation_public.parquet", index=False)
    raw_manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    raw_manifest["reviewer_notes"] = {"note": MANIFEST_CANARIES[0]}
    (run_dir / "manifest.json").write_text(json.dumps(raw_manifest), encoding="utf-8")
    return {**export_api, "run_id": run_id, "task_id": task.task_id}


def get_canary_json(api, suffix, private=False):
    request = urllib.request.Request(api["base"] + f"/api/v1/runs/{api['run_id']}" + suffix,
        headers={"X-Reviewer-Key": api["key"]} if private else {})
    with urllib.request.urlopen(request, timeout=15) as response:
        assert response.status == 200
        return json.load(response)


@pytest.mark.parametrize("boundary", ["list", "detail"])
def test_public_http_validation_neutralizes_unknown_names_and_codes(legacy_canary_api, boundary):
    api = legacy_canary_api
    data = get_canary_json(api, "/tasks" if boundary == "list" else f"/tasks/{api['task_id']}/public")
    serialized = json.dumps(data)
    assert all(canary not in serialized for canary in VALIDATION_CANARIES)
    assert "other_validation_failure" in serialized
    if boundary == "detail":
        assert "question_visibility" in serialized
    else:
        assert data[0]["validation_summary"]["checks_passed"] == data[0]["validation_summary"]["checks_total"] == 2


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
def test_public_http_zip_resanitizes_legacy_validation_artifacts(legacy_canary_api, format):
    with zipfile.ZipFile(io.BytesIO(request_export(legacy_canary_api, format))) as archive:
        serialized = json.dumps(records(archive, f"validation.{format}"), default=str)
        assert all(canary not in serialized for canary in VALIDATION_CANARIES)
        assert "other_validation_failure" in serialized
        assert "question_visibility" in serialized
        assert not any(name.startswith(("answer_key", "private/")) for name in archive.namelist())


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
def test_public_http_zip_drops_unknown_private_manifest_metadata(legacy_canary_api, format):
    with zipfile.ZipFile(io.BytesIO(request_export(legacy_canary_api, format))) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        serialized = json.dumps(manifest)
        assert all(canary not in serialized for canary in MANIFEST_CANARIES)
        assert manifest["run_id"] == legacy_canary_api["run_id"]
        assert manifest["config"]["seed"] is not None
        assert manifest["export_scope"] == "accepted_tasks"


def test_authorized_http_detail_preserves_original_validation_diagnostics(legacy_canary_api):
    api = legacy_canary_api
    serialized = json.dumps(get_canary_json(api, f"/tasks/{api['task_id']}", private=True))
    assert all(canary in serialized for canary in VALIDATION_CANARIES)


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
def test_export_response_does_not_iterate_binary_zip_by_newline(tmp_path, monkeypatch, format):
    """Observe real ASGI events; binary line count must not control chunk count."""
    from fastapi import FastAPI
    from services.api.routers import runs

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("newline-rich-image.bin", b"arbitrary\x00image\nbytes\xff\n" * 4096)
    expected = buffer.getvalue()
    assert expected.count(b"\n") >= 8192
    monkeypatch.setattr(runs, "storage", SimpleNamespace(
        get_run=lambda run_id: {"run_id": run_id}, get_run_dir=lambda run_id: tmp_path))
    monkeypatch.setattr(runs.DatasetExporter, "create_export_zip", lambda *args, **kwargs: expected)
    app = FastAPI()
    app.include_router(runs.router)
    events = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        events.append(message)

    asyncio.run(app({"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "method": "GET", "scheme": "http", "http_version": "1.1", "server": ("testserver", 80),
        "client": ("127.0.0.1", 12345), "root_path": "", "headers": [],
        "path": "/api/v1/runs/newline-fixture/export", "raw_path": b"/api/v1/runs/newline-fixture/export",
        "query_string": f"format={format}".encode()}, receive, send))
    start = next(message for message in events if message["type"] == "http.response.start")
    bodies = [message for message in events if message["type"] == "http.response.body"]
    assert start["status"] == 200
    assert b"".join(message.get("body", b"") for message in bodies) == expected
    assert len(bodies) <= 2, "Prebuilt ZIP bytes must not incur a body event/thread hop for each binary newline"
    headers = dict(start["headers"])
    assert headers[b"content-length"] == str(len(expected)).encode()
    assert headers[b"content-type"] == b"application/zip"
