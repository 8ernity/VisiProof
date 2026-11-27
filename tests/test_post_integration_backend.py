"""Real process storage isolation and persisted evaluation provenance regressions."""

from contextlib import contextmanager
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
import zipfile

import httpx
import pytest

from packages.benchmark.schemas import (EvaluationSummary, ModelPrediction, RunManifest, TaskRecord,
    ValidationCheck, ValidationReportRecord, public_run_metadata, public_task_set_sha256)
from packages.benchmark.storage import BenchmarkStorage
from packages.benchmark.evaluator import (MockVisionProvider, MultimodalEvaluator, OpenRouterVisionProvider, OpenAIVisionProvider,
    task_request_provenance, vision_prompt)
from packages.benchmark.schemas import AnswerKeyRecord


REPO_ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def running_api(workdir, db_path, data_dir):
    """Launch the actual ASGI application with independently supplied environment."""
    workdir.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = os.environ.copy()
    env.update({"PYTHONPATH": str(REPO_ROOT), "DB_PATH": str(db_path),
                "DATA_DIR": str(data_dir), "APP_ENV": "test",
                "REVIEWER_API_KEY": secrets.token_urlsafe(24),
                "OPENROUTER_API_KEY": "", "OPENAI_API_KEY": ""})
    log_path = workdir / f"uvicorn-{port}.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "services.api.main:app", "--host", "127.0.0.1",
             "--port", str(port), "--no-access-log"], cwd=workdir, env=env,
            stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=15) as client:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        pytest.fail(f"API startup exited {process.returncode}; log: {log_path}")
                    try:
                        if client.get("/health").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.1)
                else:
                    pytest.fail(f"API startup timed out; log: {log_path}")
                yield client
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


@pytest.fixture(scope="module")
def live_backend_evidence(tmp_path_factory):
    root = tmp_path_factory.mktemp("post-integration-live")
    cwd = root / "same-working-directory"
    db_a, data_a = root / "environment-a/index.sqlite", root / "environment-a/artifacts"
    db_b, data_b = root / "environment-b/index.sqlite", root / "environment-b/artifacts"
    evidence = {}
    with running_api(cwd, db_a, data_a) as client:
        evidence["initial_runs"] = client.get("/api/v1/runs").json()
        generated = client.post("/api/v1/runs", json={
            "family": "synthetic_charts", "count": 3, "seed": 42,
            "difficulty_levels": [1, 2], "output_format": "jsonl"})
        assert generated.status_code == 200, generated.text
        run_id = generated.json()["run_id"]
        evaluated = client.post(f"/api/v1/runs/{run_id}/evaluations", json={
            "provider": "mock", "model_id": "mock_vision_v1"})
        assert evaluated.status_code == 200, evaluated.text
        evaluation_id = evaluated.json()["evaluation_id"]
        evidence.update({"run_id": run_id, "evaluation_id": evaluation_id,
                         "create": evaluated.json(),
                         "detail": client.get(f"/api/v1/evaluations/{evaluation_id}").json(),
                         "list": client.get(f"/api/v1/runs/{run_id}/evaluations").json(),
                         "configured_db_exists": db_a.exists(),
                         "configured_manifest_exists": (data_a / "runs" / run_id / "manifest.json").exists(),
                         "fallback_db_exists": (cwd / "data/benchmark.db").exists()})
    with running_api(cwd, db_a, data_a) as client:
        evidence["restarted_run"] = client.get(f"/api/v1/runs/{run_id}").json()
        evidence["restarted_detail"] = client.get(f"/api/v1/evaluations/{evaluation_id}").json()
        evidence["restarted_list"] = client.get(f"/api/v1/runs/{run_id}/evaluations").json()
    with running_api(cwd, db_b, data_b) as client:
        evidence["second_environment_runs"] = client.get("/api/v1/runs").json()
        evidence["second_environment_run_status"] = client.get(f"/api/v1/runs/{run_id}").status_code
    (root / "observed-api-responses.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    return evidence


def test_real_api_uses_configured_database_and_artifact_paths(live_backend_evidence):
    data = live_backend_evidence
    assert data["initial_runs"] == []
    assert data["configured_db_exists"], "DB_PATH was ignored by live router storage"
    assert data["configured_manifest_exists"], "DATA_DIR was ignored by live artifact storage"
    assert not data["fallback_db_exists"], "Live API unexpectedly created repository-relative storage"


def test_real_api_restart_preserves_configured_records(live_backend_evidence):
    data = live_backend_evidence
    assert data["restarted_run"]["run_id"] == data["run_id"]
    assert data["restarted_detail"]["evaluation_id"] == data["evaluation_id"]


def test_real_api_separate_environment_cannot_see_other_database(live_backend_evidence):
    data = live_backend_evidence
    assert data["second_environment_runs"] == []
    assert data["second_environment_run_status"] == 404


def test_mock_identity_survives_creation_detail_list_and_restart(live_backend_evidence):
    data = live_backend_evidence
    summaries = [data["create"]["summary"], data["detail"], data["list"][0],
                 data["restarted_detail"], data["restarted_list"][0]]
    for summary in summaries:
        assert summary.get("is_mock") is True
    for summary in summaries:
        assert summary.get("provider_id") == "mock"
        assert summary.get("model_id") == "mock_vision_v1"
        assert summary.get("evaluation_mode") == "simulated"
        assert summary["provenance"]["source"] == "evaluation_engine"
        assert summary["provenance"]["requested_model_id"] == "mock_vision_v1"
    assert all(summary["provenance"] == summaries[0]["provenance"] for summary in summaries)
    for detail in (data["detail"], data["restarted_detail"]):
        for prediction in detail["predictions"]:
            assert prediction["is_mock"] is True
            assert prediction["provider_id"] == "mock"
            provenance = prediction["provenance"]
            assert provenance["source"] == "evaluation_engine"
            assert provenance["requested_model_id"] == "mock_vision_v1"
            assert len(provenance["image_sha256"]) == len(provenance["prompt_sha256"]) == 64
            assert provenance["request_status"] == "succeeded"
            assert provenance["transport_attempts"] == 0


def test_additive_evaluation_migration_preserves_legacy_rows(tmp_path):
    db = tmp_path / "legacy.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("""CREATE TABLE evaluations (
            evaluation_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, model_id TEXT NOT NULL,
            status TEXT NOT NULL, total_tasks INTEGER DEFAULT 0, evaluated_tasks INTEGER DEFAULT 0,
            successful_requests INTEGER DEFAULT 0, failed_requests INTEGER DEFAULT 0,
            correct_count INTEGER DEFAULT 0, accuracy REAL DEFAULT 0.0,
            difficulty_breakdown_json TEXT NOT NULL, task_type_breakdown_json TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        for evaluation_id, model_id in [("legacy_mock", "mock_vision_v1"), ("legacy_unknown", "old-model")]:
            conn.execute("INSERT INTO evaluations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                evaluation_id, "legacy-run", model_id, "completed", 2, 2, 2, 0, 1, 0.5,
                '{"Level 1":{"total":2,"correct":1,"failed":0,"accuracy":0.5}}', "{}", "2026-11-23"))
        conn.execute("""CREATE TABLE predictions (id INTEGER PRIMARY KEY AUTOINCREMENT,
            evaluation_id TEXT NOT NULL, task_id TEXT NOT NULL, model_id TEXT NOT NULL,
            response_text TEXT NOT NULL, parsed_answer TEXT, status TEXT NOT NULL,
            latency_ms REAL NOT NULL, tokens INTEGER, scoring_rule_version TEXT NOT NULL,
            correct INTEGER, error_message TEXT)""")
        for evaluation_id, model_id in [("legacy_mock", "mock_vision_v1"), ("legacy_unknown", "old-model")]:
            conn.execute("""INSERT INTO predictions (evaluation_id,task_id,model_id,response_text,status,
                latency_ms,scoring_rule_version,correct,error_message) VALUES (?,?,?,?,?,?,?,?,?)""",
                (evaluation_id, "legacy-task", model_id, "", "failed", 7, "v2", None, "Legacy failure"))
    for _ in range(2):
        storage = BenchmarkStorage(db_path=db, data_dir=tmp_path / "artifacts")
        old_mock, unknown = storage.get_evaluation("legacy_mock"), storage.get_evaluation("legacy_unknown")
        assert old_mock["correct_count"] == unknown["correct_count"] == 1
        assert old_mock["accuracy"] == unknown["accuracy"] == 0.5
        assert old_mock.get("is_mock") is True
        assert old_mock.get("provider_id") == "mock"
        assert old_mock.get("evaluation_mode") == "simulated"
        assert unknown.get("is_mock") is None
        assert unknown.get("provider_id") == "unknown"
        assert unknown.get("evaluation_mode") == "unverified"
        for summary in (old_mock, unknown):
            prediction = summary["predictions"][0]
            assert prediction["correct"] is None
            assert prediction["error_message"] == "Legacy failure"
            assert prediction["error_category"] is None
            assert prediction["is_mock"] is summary["is_mock"]
            assert prediction["provider_id"] == summary["provider_id"]
        listed = {item["evaluation_id"]: item for item in storage.list_evaluations_for_run("legacy-run")}
        assert listed["legacy_unknown"]["evaluation_mode"] == "unverified"
        assert listed["legacy_mock"]["provenance"] == old_mock["provenance"]


def test_run_difficulty_distribution_counts_persisted_tasks(tmp_path):
    db = tmp_path / "counts.sqlite"
    storage = BenchmarkStorage(db_path=db, data_dir=tmp_path / "artifacts")
    tasks = [TaskRecord(task_id=f"task{i}", run_id="counts", family="charts", task_type="label",
                        difficulty=level, seed=42, image_path=f"images/task{i}.png", image_sha256="0" * 64,
                        question="Which mark?", answer_type="label", validation_status=status)
             for i, (level, status) in enumerate([(1, "accepted"), (3, "accepted"), (3, "rejected")])]
    storage.save_run(RunManifest(run_id="counts", total_generated=3, total_accepted=2,
                                total_rejected=1, config={"family": "charts", "difficulty_levels": [1, 2, 3]}),
                     tasks, [], [])
    expected = {str(level): {"generated": 0, "accepted": 0, "rejected": 0} for level in range(1, 6)}
    expected["1"] = {"generated": 1, "accepted": 1, "rejected": 0}
    expected["3"] = {"generated": 2, "accepted": 1, "rejected": 1}
    restarted = BenchmarkStorage(db_path=db, data_dir=tmp_path / "artifacts")
    for run in [restarted.get_run("counts"), restarted.list_runs()[0]]:
        assert public_run_metadata(run).get("difficulty_distribution") == expected


def save_count_fixture(storage, run_id, records):
    tasks = [TaskRecord(task_id=f"{run_id}-task{i}", run_id=run_id, family="charts", task_type="label",
                        difficulty=level, seed=42, image_path=f"images/task{i}.png", image_sha256="0" * 64,
                        question="Which mark?", answer_type="label", validation_status=status)
             for i, (level, status) in enumerate(records)]
    storage.save_run(RunManifest(run_id=run_id, total_generated=len(records),
                                total_accepted=sum(status == "accepted" for _, status in records),
                                total_rejected=sum(status == "rejected" for _, status in records),
                                config={"family": "charts", "difficulty_levels": [1, 2, 3, 4, 5]}),
                     tasks, [], [])


@pytest.mark.parametrize("records", [
    [], [(1, "accepted")], [(1, "rejected"), (1, "rejected"), (5, "rejected")],
    [(1, "accepted"), (1, "accepted"), (3, "rejected"), (3, "accepted"), (5, "accepted")],
])
def test_difficulty_distribution_empty_sparse_rejected_and_unequal_counts(tmp_path, records):
    storage = BenchmarkStorage(db_path=tmp_path / "counts.sqlite", data_dir=tmp_path / "data")
    save_count_fixture(storage, "distribution", records)
    detail, listed = storage.get_run("distribution"), storage.list_runs()[0]
    assert detail["difficulty_distribution"] == listed["difficulty_distribution"]
    assert set(detail["difficulty_distribution"]) == {str(level) for level in range(1, 6)}
    for level in range(1, 6):
        assert detail["difficulty_distribution"][str(level)] == {
            "generated": sum(actual_level == level for actual_level, _ in records),
            "accepted": sum(actual_level == level and status == "accepted" for actual_level, status in records),
            "rejected": sum(actual_level == level and status == "rejected" for actual_level, status in records),
        }


def test_difficulty_distribution_multiple_runs_one_grouped_query(tmp_path, monkeypatch):
    storage = BenchmarkStorage(db_path=tmp_path / "counts.sqlite", data_dir=tmp_path / "data")
    save_count_fixture(storage, "first", [(1, "accepted"), (3, "rejected")])
    save_count_fixture(storage, "second", [(3, "accepted"), (3, "accepted"), (5, "rejected")])
    save_count_fixture(storage, "empty", [])
    statements = []
    connect = storage._get_connection

    def traced_connection():
        conn = connect()
        conn.set_trace_callback(statements.append)
        return conn

    monkeypatch.setattr(storage, "_get_connection", traced_connection)
    listed = {run["run_id"]: run for run in storage.list_runs()}
    task_queries = [q for q in statements if "from tasks" in q.lower()]
    assert len(task_queries) == 1
    assert "group by run_id, difficulty" in task_queries[0].lower()
    assert listed["first"]["difficulty_distribution"]["3"] == {"generated": 1, "accepted": 0, "rejected": 1}
    assert listed["second"]["difficulty_distribution"]["3"] == {"generated": 2, "accepted": 2, "rejected": 0}
    assert all(counts["generated"] == 0 for counts in listed["empty"]["difficulty_distribution"].values())
    for run_id, run in listed.items():
        assert storage.get_run(run_id)["difficulty_distribution"] == run["difficulty_distribution"]
    assert storage.get_run("missing") is None


def test_difficulty_distribution_reads_current_rows_after_restart(tmp_path):
    db, data_dir = tmp_path / "counts.sqlite", tmp_path / "data"
    storage = BenchmarkStorage(db_path=db, data_dir=data_dir)
    save_count_fixture(storage, "changed", [(2, "accepted"), (2, "accepted")])
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE tasks SET validation_status = 'rejected', difficulty = 4 WHERE task_id = ?",
                     ("changed-task1",))
    restarted = BenchmarkStorage(db_path=db, data_dir=data_dir)
    run = restarted.get_run("changed")
    assert run["difficulty_distribution"]["2"] == {"generated": 1, "accepted": 1, "rejected": 0}
    assert run["difficulty_distribution"]["4"] == {"generated": 1, "accepted": 0, "rejected": 1}
    assert restarted.list_runs()[0]["difficulty_distribution"] == run["difficulty_distribution"]


@pytest.mark.parametrize("is_mock,provider_id,successful,mode", [
    (True, "mock", 1, "simulated"), (False, "openrouter", 1, "live"),
    (False, "openrouter", 0, "unverified"), (False, "unknown", 1, "unverified"),
])
def test_evaluation_identity_and_provenance_round_trip(tmp_path, is_mock, provider_id, successful, mode):
    """Identity-policy fixtures use no model transport and never represent live benchmark evidence."""
    db, data_dir = tmp_path / "evaluation.sqlite", tmp_path / "data"
    storage = BenchmarkStorage(db_path=db, data_dir=data_dir)
    provenance = {"source": "test_fixture", "requested_model_id": "fixture-model", "task_ids": ["task1"]}
    summary = EvaluationSummary(evaluation_id="fixture-eval", run_id="fixture-run", model_id="fixture-model",
                                is_mock=is_mock, provider_id=provider_id, provenance=provenance,
                                total_tasks=1, evaluated_tasks=1, successful_requests=successful,
                                failed_requests=1 - successful, correct_count=successful,
                                accuracy=1.0 if successful else None)
    prediction = ModelPrediction(evaluation_id="fixture-eval", task_id="task1", model_id="fixture-model",
                                 is_mock=is_mock, provider_id=provider_id, provenance=provenance,
                                 status="succeeded" if successful else "failed",
                                 correct=True if successful else None,
                                 error_message=None if successful else "Timed out",
                                 error_category=None if successful else "timeout")
    storage.save_evaluation(summary, [prediction], status="completed" if successful else "failed")
    restarted = BenchmarkStorage(db_path=db, data_dir=data_dir)
    detail = restarted.get_evaluation("fixture-eval")
    for result in (detail, restarted.list_evaluations_for_run("fixture-run")[0]):
        assert result.get("is_mock") is is_mock
        assert result.get("provider_id") == provider_id
        assert result.get("evaluation_mode") == mode
        assert result.get("provenance") == provenance
        assert result["model_id"] == "fixture-model"
        assert result["status"] == ("completed" if successful else "failed")
    assert detail["predictions"][0]["provider_id"] == provider_id
    assert detail["predictions"][0]["is_mock"] is is_mock
    assert detail["predictions"][0]["provenance"] == provenance
    if not successful:
        assert detail["accuracy"] is None
        assert detail["predictions"][0]["correct"] is None
        assert detail["predictions"][0].get("error_category") == "timeout"


def test_mixed_predictions_keep_failure_provenance_and_success_denominator(tmp_path):
    class OfflineProvider(MockVisionProvider):
        async def predict(self, image_path, question):
            if question == "failure":
                return "", 4.0, None, "Fixture request timed out"
            return question, 3.0, 2, None

    tasks = [TaskRecord(task_id=str(index), run_id="mixed", family="charts", task_type="label",
                        difficulty=1 if index < 2 else 5, seed=1, image_path="images/fixture.png",
                        image_sha256="0" * 64, question=question, answer_type="boolean")
             for index, question in enumerate(("yes", "no", "failure"))]
    answers = {task.task_id: AnswerKeyRecord(task_id=task.task_id, reference_answer="yes",
                answer_type="boolean", reference_method="fixture") for task in tasks}
    summary, predictions = asyncio.run(MultimodalEvaluator(OfflineProvider()).evaluate_batch(
        "mixed-eval", "mixed", tasks, answers, tmp_path))
    storage = BenchmarkStorage(db_path=tmp_path / "mixed.sqlite", data_dir=tmp_path / "data")
    storage.save_evaluation(summary, predictions)
    restarted = BenchmarkStorage(db_path=storage.db_path, data_dir=storage.data_dir)
    result = restarted.get_evaluation("mixed-eval")
    assert result["successful_requests"] == 2
    assert result["failed_requests"] == 1
    assert result["correct_count"] == 1
    assert result["accuracy"] == 0.5
    assert result["difficulty_breakdown"]["Level 5"]["accuracy"] is None
    assert [prediction["correct"] for prediction in result["predictions"]] == [True, False, None]
    assert result["predictions"][-1]["error_category"] == "timeout"
    assert result["predictions"][-1]["provider_id"] == "mock"
    assert result["predictions"][-1]["provenance"]["source"] == "evaluation_engine"
    assert restarted.list_evaluations_for_run("mixed")[0]["provenance"] == result["provenance"]


def test_provider_error_body_cannot_enter_persisted_provenance(tmp_path, monkeypatch):
    """Offline transport returns a malicious credential echo; no network request occurs."""
    credential, private_answer = "fixture-credential-do-not-persist", "private-answer-canary"
    captured = {}

    class OfflineClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, headers, json):
            captured.update({"payload": json, "headers": headers})
            return httpx.Response(401, text=f"Echo: {credential}; {private_answer}")

    monkeypatch.setattr(httpx, "AsyncClient", OfflineClient)
    (tmp_path / "fixture.png").write_bytes(b"offline-image-payload")
    task = TaskRecord(task_id="secret-check", run_id="safe", family="charts", task_type="label",
                      difficulty=1, seed=1, image_path="fixture.png", image_sha256="0" * 64,
                      question="Which mark?", answer_type="label")
    answer = AnswerKeyRecord(task_id=task.task_id, reference_answer=private_answer,
                            answer_type="label", oracle_inputs={"secret": private_answer}, reference_method="fixture")
    provider = OpenRouterVisionProvider("fixture-model", api_key=credential, max_retries=1)
    summary, predictions = asyncio.run(MultimodalEvaluator(provider).evaluate_batch(
        "safe-eval", "safe", [task], {task.task_id: answer}, tmp_path))
    storage = BenchmarkStorage(db_path=tmp_path / "safe.sqlite", data_dir=tmp_path / "data")
    storage.save_evaluation(summary, predictions)
    persisted = storage.get_evaluation("safe-eval")
    assert persisted["evaluation_mode"] == "unverified"
    assert persisted["predictions"][0]["error_message"] == "HTTP 401: OpenRouter request failed."
    assert credential not in json.dumps(persisted)
    assert private_answer not in json.dumps(persisted)
    assert private_answer not in json.dumps(captured["payload"])
    assert credential not in json.dumps(captured["payload"])
    assert captured["headers"]["Authorization"] == f"Bearer {credential}"


def evaluation_tasks(tmp_path, questions=("yes", "yes", "yes")):
    tasks, answers = [], {}
    for index, question in enumerate(questions):
        image = tmp_path / f"image-{index}.png"
        image.write_bytes(f"offline-image-{index}".encode())
        task = TaskRecord(task_id=f"task-{index}", run_id="reliability", family="charts", task_type="label",
            difficulty=1, seed=42, image_path=image.name, image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
            question=question, answer_type="boolean")
        tasks.append(task)
        answers[task.task_id] = AnswerKeyRecord(task_id=task.task_id, reference_answer="yes", answer_type="boolean",
                                              oracle_inputs={"private": "oracle-canary"}, reference_method="fixture")
    return tasks, answers


@pytest.mark.parametrize("bad_result", [None, ("", 1, 1, None), ("  ", 1, 1, None),
    ({"text": "yes"}, 1, 1, None), (["yes"], 1, 1, None), (23, 1, 1, None), ("yes",),
    ("", 1, 1, {"error": "secret-canary"}), RuntimeError("secret-canary")])
def test_invalid_or_exceptional_provider_request_preserves_neighbor_results(tmp_path, bad_result):
    class OfflineProvider(MockVisionProvider):
        calls = 0

        async def predict(self, image_path, question):
            self.calls += 1
            if self.calls == 2:
                if isinstance(bad_result, Exception):
                    raise bad_result
                return bad_result
            return "yes", 2.0, 3, None

    tasks, answers = evaluation_tasks(tmp_path)
    provider = OfflineProvider()
    summary, predictions = asyncio.run(MultimodalEvaluator(provider).evaluate_batch(
        "robust", "reliability", tasks, answers, tmp_path))
    assert provider.calls == 3
    assert [prediction.status for prediction in predictions] == ["succeeded", "failed", "succeeded"]
    assert [prediction.correct for prediction in predictions] == [True, None, True]
    assert summary.accuracy == 1.0
    assert summary.successful_requests == 2 and summary.failed_requests == 1
    assert predictions[1].error_category in ("invalid_response", "provider_error")
    assert "secret-canary" not in predictions[1].model_dump_json()
    assert all(prediction.latency_ms >= 0 for prediction in predictions)


def test_hanging_provider_has_bounded_timeout_and_missing_key_is_not_sent(tmp_path):
    class HangingProvider(MockVisionProvider):
        timeout_s = 0.01
        calls = 0

        async def predict(self, image_path, question):
            self.calls += 1
            await asyncio.sleep(5)

    tasks, answers = evaluation_tasks(tmp_path, ("yes", "yes"))
    answers.pop(tasks[1].task_id)
    provider = HangingProvider()
    started = time.monotonic()
    summary, predictions = asyncio.run(MultimodalEvaluator(provider).evaluate_batch(
        "timeout", "reliability", tasks, answers, tmp_path))
    assert time.monotonic() - started < 2
    assert provider.calls == 1
    assert summary.failed_requests == summary.evaluated_tasks == 2
    assert summary.accuracy is None
    assert predictions[0].error_category == "timeout" and predictions[0].latency_ms > 0
    assert predictions[1].error_category == "scoring_unavailable"
    assert predictions[1].provenance["transport_attempts"] == 0


@pytest.mark.parametrize("response,category", [
    (httpx.Response(429, text="secret-canary"), "rate_limit"),
    (httpx.Response(500, text="secret-canary"), "http_error"),
    (httpx.Response(200, json={"choices": []}), "invalid_response"),
    (httpx.Response(200, json={"choices": [{"message": {"content": []}}]}), "invalid_response"),
    (httpx.Response(200, text="not-json"), "invalid_response"),
    (httpx.ReadTimeout("secret-canary"), "timeout"),
])
@pytest.mark.parametrize("provider_class", [OpenRouterVisionProvider, OpenAIVisionProvider])
def test_real_transport_one_attempt_and_failure_classification(tmp_path, monkeypatch, response, category, provider_class):
    calls = []

    class OfflineClient:
        def __init__(self, **kwargs):
            assert kwargs["timeout"] <= 120

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, headers, json):
            calls.append((url, json))
            if isinstance(response, Exception):
                raise response
            return response

    monkeypatch.setattr(httpx, "AsyncClient", OfflineClient)
    tasks, answers = evaluation_tasks(tmp_path, ("yes",))
    tasks[0].options = ["yes", "no"]
    provider = provider_class("offline-transport", api_key="secret-canary", max_retries=99)
    summary, predictions = asyncio.run(MultimodalEvaluator(provider).evaluate_batch(
        "one-attempt", "reliability", tasks, answers, tmp_path))
    assert len(calls) == 1
    assert summary.failed_requests == 1 and summary.accuracy is None
    prediction = predictions[0]
    assert prediction.correct is None and prediction.error_category == category
    assert prediction.provenance["transport_attempts"] == 1
    assert prediction.provenance["request_status"] == "failed"
    prompt = calls[0][1]["messages"][0]["content"][0]["text"]
    assert "Options:\nyes\nno" in prompt
    assert hashlib.sha256(prompt.encode()).hexdigest() == prediction.provenance["prompt_sha256"]
    assert "oracle-canary" not in json.dumps(calls)
    assert "secret-canary" not in prediction.model_dump_json()


@pytest.fixture
def retry_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from services.api.main import app
    from services.api.routers import evaluations

    storage = BenchmarkStorage(db_path=tmp_path / "retry.sqlite", data_dir=tmp_path / "artifacts")
    run_dir = storage.ensure_run_dir("reliability")
    tasks, answers = evaluation_tasks(run_dir, ("yes", "failure", "yes", "rejected"))
    tasks[-1].validation_status = "rejected"
    storage.save_run(RunManifest(run_id="reliability", config={"seed": 42, "family": "charts"}),
                     tasks, list(answers.values()), [])
    state = {"recovered": False, "calls": []}

    class RecoverableOfflineProvider(MockVisionProvider):
        async def predict(self, image_path, question):
            state["calls"].append(image_path.name)
            if question == "failure" and not state["recovered"]:
                raise RuntimeError("secret-canary")
            return "yes", 2, 1, None

    monkeypatch.setattr(evaluations, "storage", storage)
    monkeypatch.setattr(evaluations, "MockVisionProvider", RecoverableOfflineProvider)
    with TestClient(app) as client:
        response = client.post("/api/v1/runs/reliability/evaluations", json={"provider": "mock"})
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "partial"
        parent = storage.get_evaluation(response.json()["evaluation_id"])
        state["calls"].clear()
        yield client, storage, parent, state, run_dir


def test_retry_failed_creates_new_immutable_evaluation_only_of_failed_tasks(retry_api):
    client, storage, parent, state, run_dir = retry_api
    state["recovered"] = True
    response = client.post("/api/v1/runs/reliability/evaluations", json={
        "provider": "mock", "model_id": "mock_vision_v1", "retry_failed_from": parent["evaluation_id"]})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"
    child = storage.get_evaluation(response.json()["evaluation_id"])
    assert child["evaluation_id"] != parent["evaluation_id"]
    assert child["total_tasks"] == child["successful_requests"] == 1
    assert child["provenance"]["retry_failed_from"] == parent["evaluation_id"]
    assert child["provenance"]["generation_seed"] == 42
    assert state["calls"] == ["image-1.png"]
    updated_parent = storage.get_evaluation(parent["evaluation_id"])
    bookkeeping = {"retryable_failed", "retry_children"}
    assert {key: value for key, value in updated_parent.items() if key not in bookkeeping} == {
        key: value for key, value in parent.items() if key not in bookkeeping}
    assert updated_parent["retryable_failed"] == 0
    assert updated_parent["retry_children"] == [child["evaluation_id"]]
    assert "secret-canary" not in json.dumps(child)
    assert all(prediction["task_id"] != "task-3" for prediction in child["predictions"])


@pytest.mark.parametrize("mutation,status", [("image", 409), ("question", 409), ("options", 409),
    ("rejected", 409), ("model", 409), ("provider", 409), ("sample", 400), ("missing", 404),
    ("legacy", 409), ("nothing_failed", 400)])
def test_retry_rejects_changed_or_unverifiable_source_before_outbound(retry_api, mutation, status):
    client, storage, parent, state, run_dir = retry_api
    payload = {"provider": "mock", "retry_failed_from": parent["evaluation_id"]}
    if mutation == "image":
        (run_dir / "image-0.png").write_bytes(b"tampered-successful-source-image")
    elif mutation in ("question", "options", "rejected"):
        field, value = {"question": ("question", "changed"), "options": ("options_json", '["changed"]'),
                        "rejected": ("validation_status", "rejected")}[mutation]
        with storage._get_connection() as conn:
            conn.execute(f"UPDATE tasks SET {field} = ? WHERE task_id = 'task-1'", (value,))
    elif mutation in ("model", "provider", "sample", "missing"):
        payload.update({"model": {"model_id": "different"}, "provider": {"provider": "openrouter"},
                        "sample": {"sample_size": 1}, "missing": {"retry_failed_from": "missing"}}[mutation])
    elif mutation == "legacy":
        with storage._get_connection() as conn:
            conn.execute("UPDATE evaluations SET provenance_json = '{}' WHERE evaluation_id = ?", (parent["evaluation_id"],))
    else:
        with storage._get_connection() as conn:
            conn.execute("UPDATE predictions SET status = 'succeeded' WHERE evaluation_id = ?", (parent["evaluation_id"],))
    response = client.post("/api/v1/runs/reliability/evaluations", json=payload)
    assert response.status_code == status, response.text
    assert state["calls"] == []
    assert len(storage.list_evaluations_for_run("reliability")) == 1


def test_retry_still_requires_authorization_for_server_funded_credentials(retry_api, monkeypatch):
    client, storage, parent, state, _ = retry_api
    with storage._get_connection() as conn:
        conn.execute("UPDATE evaluations SET provider_id = 'openrouter', is_mock = 0 WHERE evaluation_id = ?",
                     (parent["evaluation_id"],))
    monkeypatch.setenv("OPENROUTER_API_KEY", "server-secret-canary")
    response = client.post("/api/v1/runs/reliability/evaluations", json={
        "provider": "openrouter", "model_id": parent["model_id"], "retry_failed_from": parent["evaluation_id"]})
    assert response.status_code == 403
    assert state["calls"] == []
    assert "server-secret-canary" not in response.text


def test_public_validation_summary_is_single_query_and_neutral(tmp_path, monkeypatch):
    storage = BenchmarkStorage(db_path=tmp_path / "summary.sqlite", data_dir=tmp_path / "data")
    tasks, answers = evaluation_tasks(tmp_path)
    tasks[1].validation_status = "rejected"
    validations = [ValidationReportRecord(task_id=tasks[1].task_id, accepted=False, validator_version="fixture",
        checks=[ValidationCheck(name="mask_shape_alignment", passed=True, details="oracle-canary"),
                ValidationCheck(name="question_visibility", passed=False, details="private/path/geometry")],
        rejection_codes=["question_visibility", "answer-secret-canary"])]
    storage.save_run(RunManifest(run_id="reliability"), tasks, list(answers.values()), validations)
    queries, connect = [], storage._get_connection

    def traced():
        connection = connect()
        connection.set_trace_callback(queries.append)
        return connection

    monkeypatch.setattr(storage, "_get_connection", traced)
    result = storage.get_tasks("reliability", limit=2)
    assert len([query for query in queries if query.lstrip().lower().startswith("select")]) == 1
    assert result[0]["validation_summary"] is None
    assert result[1]["validation_summary"] == {"accepted": False, "checks_passed": 1, "checks_total": 2,
        "rejection_codes": ["other_validation_failure", "question_visibility"]}
    assert all(canary not in json.dumps(result) for canary in ("oracle-canary", "answer-secret-canary", "private/path/geometry"))
    assert storage.get_tasks("reliability", offset=2)[0]["task_id"] == tasks[2].task_id


def test_dataset_hash_is_public_deterministic_and_persisted_in_manifest(tmp_path):
    from packages.benchmark.orchestrator import BenchmarkOrchestrator
    from packages.benchmark.schemas import GenerationSpec

    tasks, _ = evaluation_tasks(tmp_path)
    before = public_task_set_sha256(tasks)
    assert public_task_set_sha256(list(reversed(tasks))) == before
    tasks[0].image_path = "a/different/absolute/location.png"
    assert public_task_set_sha256(tasks) == before
    tasks[0].options = ["changed"]
    assert public_task_set_sha256(tasks) != before
    storage = BenchmarkStorage(db_path=tmp_path / "dataset.sqlite", data_dir=tmp_path / "artifacts")
    manifest = BenchmarkOrchestrator(storage).generate_run(GenerationSpec(family="synthetic_charts", count=2, seed=17))
    saved = json.loads((storage.get_run_dir(manifest.run_id) / "manifest.json").read_text())
    public_tasks = [TaskRecord(**task) for task in storage.get_tasks(manifest.run_id)]
    expected = public_task_set_sha256(public_tasks)
    assert manifest.dataset_sha256 == saved["dataset_sha256"] == expected
    for run in (storage.get_run(manifest.run_id), storage.list_runs()[0]):
        assert run["dataset_sha256"] == expected and run["dataset_version"] == "2.0"
        assert run["config"]["seed"] == 17
        assert run["pipeline_version"] == manifest.pipeline_version
        assert run["generator_sources"] == manifest.generator_sources


@pytest.mark.parametrize("output_format", ["jsonl", "parquet"])
def test_public_export_hash_matches_actual_accepted_tasks_and_keeps_scope(tmp_path, output_format):
    import pandas as pd
    from packages.benchmark.exporter import DatasetExporter

    tasks, answers = evaluation_tasks(tmp_path)
    tasks[-1].validation_status = "rejected"
    manifest = RunManifest(run_id="reliability", dataset_sha256=public_task_set_sha256(tasks))
    validations = [ValidationReportRecord(task_id=task.task_id, accepted=task.validation_status == "accepted",
        checks=[ValidationCheck(name="question_visibility", passed=True, details="oracle-canary")],
        validator_version="fixture") for task in tasks]
    DatasetExporter.export_run_artifacts(tmp_path, manifest, tasks, list(answers.values()), validations)
    with zipfile.ZipFile(io.BytesIO(DatasetExporter.create_export_zip(tmp_path, output_format=output_format))) as archive:
        exported_manifest = json.loads(archive.read("manifest.json"))
        if output_format == "jsonl":
            records = [json.loads(line) for line in archive.read("tasks.jsonl").splitlines()]
        else:
            records = pd.read_parquet(io.BytesIO(archive.read("tasks.parquet"))).to_dict("records")
        assert len(records) == 2
        assert exported_manifest["dataset_sha256"] == manifest.dataset_sha256
        assert exported_manifest["dataset_hash_scope"] == "all_generated_tasks"
        assert exported_manifest["exported_task_hash_scope"] == "accepted_tasks"
        assert exported_manifest["exported_task_set_sha256"] == public_task_set_sha256([TaskRecord(**record) for record in records])
        assert exported_manifest["exported_task_set_sha256"] != manifest.dataset_sha256
        assert b"oracle-canary" not in archive.read("manifest.json")
        assert all("answer_key" not in name for name in archive.namelist())


def test_combined_family_metadata_advertises_real_orchestrator_task_types(tmp_path):
    from packages.benchmark.orchestrator import BenchmarkOrchestrator, FAMILY_TASK_TYPES
    from packages.benchmark.schemas import GenerationSpec
    from services.api.routers.families import list_families

    combined = next(family for family in asyncio.run(list_families()) if family.id == "combined")
    expected = sorted({task_type for family in ("charts", "gauges", "synthetic_charts") for task_type in FAMILY_TASK_TYPES[family]})
    assert combined.supported_task_types == expected
    assert "mixed_domains" not in expected
    storage = BenchmarkStorage(db_path=tmp_path / "families.sqlite", data_dir=tmp_path / "artifacts")
    manifest = BenchmarkOrchestrator(storage).generate_run(GenerationSpec(family="combined", task_types=expected, count=3, seed=42))
    assert manifest.total_generated == 3
    assert all(task["task_type"] in expected for task in storage.get_tasks(manifest.run_id))


def test_two_provider_transports_share_public_inputs_and_persist_returned_models(tmp_path, monkeypatch):
    """Both responses are offline fixtures, never evidence of a real provider score."""
    monkeypatch.setenv("OPENAI_API_KEY", "openai-secret-canary")
    monkeypatch.setenv("OPENROUTER_API_KEY", "router-secret-canary")
    calls = []

    class OfflineClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, headers, json):
            calls.append({"url": url, "headers": headers, "payload": json})
            return httpx.Response(200, json={"model": json["model"] + "-snapshot", "choices": [
                {"message": {"content": "yes"}}], "usage": {"total_tokens": 17}})

    monkeypatch.setattr(httpx, "AsyncClient", OfflineClient)
    tasks, answers = evaluation_tasks(tmp_path, ("Visible marker?",))
    tasks[0].options = ["yes", "no"]
    storage = BenchmarkStorage(db_path=tmp_path / "providers.sqlite", data_dir=tmp_path / "data")
    for provider_class, model_id in ((OpenAIVisionProvider, "gpt-6-luna"),
                                    (OpenRouterVisionProvider, "google/gemini-2.5-flash")):
        provider = provider_class(model_id)
        summary, predictions = asyncio.run(MultimodalEvaluator(provider).evaluate_batch(
            provider.provider_id, "reliability", tasks, answers, tmp_path))
        storage.save_evaluation(summary, predictions)
        restarted = BenchmarkStorage(db_path=storage.db_path, data_dir=storage.data_dir)
        result = restarted.get_evaluation(provider.provider_id)
        assert result["model_id"] == model_id
        assert result["provider_id"] == provider.provider_id
        assert result["is_mock"] is False
        assert result["evaluation_mode"] == "live"  # Identity-policy fixture, no inference occurred.
        assert result["provenance"]["returned_model_ids"] == [model_id + "-snapshot"]
        assert result["predictions"][0]["provenance"]["returned_model_id"] == model_id + "-snapshot"
        assert result["predictions"][0]["provenance"]["request_status"] == "succeeded"
        assert result["predictions"][0]["tokens"] == 17
        assert result["incorrect_count"] == 0
        assert all(secret not in json.dumps(result) for secret in ("openai-secret-canary", "router-secret-canary", "oracle-canary"))
    assert len(calls) == 2
    direct, router = calls
    assert direct["url"] == "https://api.openai.com/v1/chat/completions"
    assert router["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert direct["headers"]["Authorization"] == "Bearer openai-secret-canary"
    assert router["headers"]["Authorization"] == "Bearer router-secret-canary"
    assert direct["payload"]["messages"] == router["payload"]["messages"]
    assert direct["payload"]["max_completion_tokens"] == router["payload"]["max_tokens"] == 300
    assert direct["payload"]["reasoning_effort"] == "none"
    assert router["payload"]["provider"] == {"allow_fallbacks": False}
    assert "provider" not in direct["payload"]
    assert "temperature" not in direct["payload"] and "max_tokens" not in direct["payload"]
    assert router["headers"]["HTTP-Referer"] == "https://github.com/8ernity/VisiProof"
    assert router["headers"]["X-Title"] == "VisiProof AI"
    assert "oracle-canary" not in json.dumps(calls)
    direct_prediction = storage.get_evaluation("openai")["predictions"][0]["provenance"]
    router_prediction = storage.get_evaluation("openrouter")["predictions"][0]["provenance"]
    assert direct_prediction["image_sha256"] == router_prediction["image_sha256"]
    assert direct_prediction["prompt_sha256"] == router_prediction["prompt_sha256"]


@pytest.mark.parametrize("provider_class,own_key,other_key", [
    (OpenAIVisionProvider, "OPENAI_API_KEY", "OPENROUTER_API_KEY"),
    (OpenRouterVisionProvider, "OPENROUTER_API_KEY", "OPENAI_API_KEY")])
def test_missing_provider_credential_cannot_fall_back_to_other_provider(tmp_path, monkeypatch, provider_class, own_key, other_key):
    monkeypatch.setenv(own_key, "")
    monkeypatch.setenv(other_key, "other-provider-secret")
    tasks, answers = evaluation_tasks(tmp_path, ("yes",))

    def forbidden_client(*args, **kwargs):
        pytest.fail("A missing own credential must never start a transport")

    monkeypatch.setattr(httpx, "AsyncClient", forbidden_client)
    provider = provider_class("offline-identity")
    summary, predictions = asyncio.run(MultimodalEvaluator(provider).evaluate_batch(
        "missing-key", "reliability", tasks, answers, tmp_path))
    assert summary.accuracy is None and summary.evaluation_mode == "unverified"
    assert predictions[0].correct is None and predictions[0].error_category == "authentication"
    assert predictions[0].provenance["transport_attempts"] == 0
    assert "other-provider-secret" not in predictions[0].model_dump_json()


@pytest.mark.parametrize("provider_id,default_model_id", [("openai", "gpt-6-luna"),
                                                        ("openrouter", "google/gemini-2.5-flash")])
def test_live_api_auth_and_provider_defaults_are_explicit(retry_api, monkeypatch, provider_id, default_model_id):
    from services.api.routers import evaluations
    from services.api.config import settings

    client, storage, _, _, _ = retry_api
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    payload = {"provider": provider_id}
    before = len(storage.list_evaluations_for_run("reliability"))
    assert client.post("/api/v1/runs/reliability/evaluations", json=payload).status_code == 403
    authorized = {"X-Reviewer-Key": settings.reviewer_api_key}
    assert client.post("/api/v1/runs/reliability/evaluations", json=payload, headers=authorized).status_code == 400
    assert len(storage.list_evaluations_for_run("reliability")) == before
    captured = {}
    provider_class = OpenAIVisionProvider if provider_id == "openai" else OpenRouterVisionProvider

    class OfflineProvider(provider_class):
        def __init__(self, model_id, api_key):
            captured.update(model_id=model_id, api_key=api_key)
            super().__init__(model_id, api_key=api_key)

        async def predict(self, image_path, question):
            return "yes", 1.0, 1, None

    monkeypatch.setattr(evaluations, "OpenAIVisionProvider" if provider_id == "openai" else "OpenRouterVisionProvider", OfflineProvider)
    monkeypatch.setenv(f"{provider_id.upper()}_API_KEY", "server-key-fixture")
    response = client.post("/api/v1/runs/reliability/evaluations", json=payload, headers=authorized)
    assert response.status_code == 200, response.text
    assert captured == {"model_id": default_model_id, "api_key": "server-key-fixture"}
    assert response.json()["summary"]["model_id"] == default_model_id
    assert "server-key-fixture" not in response.text


def test_health_reports_actual_environment_and_configuration_without_online_claims(monkeypatch):
    from services.api.routers.health import get_health
    from services.api.config import settings

    monkeypatch.setattr(settings, "app_env", "test-isolated")
    monkeypatch.setenv("OPENAI_API_KEY", "configured-secret")
    monkeypatch.setenv("OPENROUTER_API_KEY", "   ")
    health = asyncio.run(get_health()).model_dump()
    assert health["app_env"] == "test-isolated"
    providers = {provider["provider_id"]: provider for provider in health["providers"]}
    assert providers["mock"]["configured"] is True
    assert providers["openai"] == {"provider_id": "openai", "configured": True,
        "configuration_source": "environment", "default_model_id": "gpt-6-luna"}
    assert providers["openrouter"]["configured"] is False
    assert providers["openrouter"]["configuration_source"] == "not_configured"
    assert "configured-secret" not in json.dumps(health)
    assert all("online" not in provider and "available" not in provider for provider in providers.values())
