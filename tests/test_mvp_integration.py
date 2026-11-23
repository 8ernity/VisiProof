"""Independent MVP integration checks; local processes and offline providers only.

Frontend geometry, selected-run state, and mobile navigation are exercised by
the component suite and the supervisor's production-browser gate.
"""

import asyncio
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import zipfile

import pytest

from packages.benchmark.evaluator import MockVisionProvider, MultimodalEvaluator
from packages.benchmark.schemas import AnswerKeyRecord, TaskRecord
from packages.benchmark.storage import BenchmarkStorage
from test_post_integration_backend import running_api
from test_post_integration_exports import records


@pytest.fixture(scope="module")
def persisted_mvp_api(tmp_path_factory):
    root = tmp_path_factory.mktemp("mvp-independent")
    cwd = root / "working-directory"
    db, artifacts = root / "configured/index.sqlite", root / "configured/artifacts"
    with running_api(cwd, db, artifacts) as client:
        created = client.post("/api/v1/runs", json={
            "family": "manufacturing_defects", "count": 10, "seed": 42,
            "difficulty_levels": [1, 3, 5],
            "defect_options": {"classes": ["stain"], "surface": "ceramic_tile"},
        })
        assert created.status_code == 200, created.text
        run_id = created.json()["run_id"]
        evaluated = client.post(f"/api/v1/runs/{run_id}/evaluations", json={
            "provider": "mock", "model_id": "mock_vision_v1", "sample_size": 3,
        })
        assert evaluated.status_code == 200, evaluated.text
        evaluation_id = evaluated.json()["evaluation_id"]
        immediate_summary = evaluated.json()["summary"]

    # Count persisted rows independently of storage's aggregation implementation.
    with sqlite3.connect(db) as connection:
        counts = connection.execute(
            "SELECT difficulty, validation_status, COUNT(*) FROM tasks "
            "WHERE run_id = ? GROUP BY difficulty, validation_status", (run_id,),
        ).fetchall()
        # Simulate old rows whose provenance was never recorded, preserving all scores.
        for eval_id, model in [("legacy-mock", "mock_vision_v1"), ("legacy-unknown", "old-model")]:
            connection.execute("""INSERT INTO evaluations (
                evaluation_id, run_id, model_id, status, total_tasks, evaluated_tasks,
                successful_requests, failed_requests, correct_count, accuracy,
                difficulty_breakdown_json, task_type_breakdown_json, created_at
            ) VALUES (?, ?, ?, 'completed', 2, 2, 2, 0, 1, 0.5, '{}', '{}', '2026-11-23')""",
                               (eval_id, run_id, model))

    with running_api(cwd, db, artifacts) as client:
        yield {"client": client, "cwd": cwd, "db": db, "artifacts": artifacts,
               "root": root, "run_id": run_id, "counts": counts,
               "evaluation_id": evaluation_id, "immediate_summary": immediate_summary}


def test_actual_bootstrap_and_independent_configuration_isolation(persisted_mvp_api):
    data = persisted_mvp_api
    assert data["db"].is_file()
    assert (data["artifacts"] / "runs" / data["run_id"] / "manifest.json").is_file()
    assert not (data["cwd"] / "data/benchmark.db").exists()
    other = data["root"] / "independent-configuration"
    with running_api(data["cwd"], other / "db.sqlite", other / "artifacts") as client:
        assert client.get("/api/v1/runs").json() == []
        assert client.get(f"/api/v1/runs/{data['run_id']}").status_code == 404
    assert data["client"].get(f"/api/v1/runs/{data['run_id']}").status_code == 200


def test_restarted_run_statistics_match_sql_rows_and_public_tasks(persisted_mvp_api):
    data, expected = persisted_mvp_api, {}
    for level in range(1, 6):
        by_status = {status: count for actual, status, count in data["counts"] if actual == level}
        expected[str(level)] = {"generated": sum(by_status.values()),
                                "accepted": by_status.get("accepted", 0),
                                "rejected": by_status.get("rejected", 0)}
    detail = data["client"].get(f"/api/v1/runs/{data['run_id']}").json()
    listed = next(run for run in data["client"].get("/api/v1/runs").json() if run["run_id"] == data["run_id"])
    tasks = data["client"].get(f"/api/v1/runs/{data['run_id']}/tasks?limit=100").json()
    assert len(tasks) == sum(row[2] for row in data["counts"]) == 10
    for run in (detail, listed):
        assert run["difficulty_distribution"] == expected
        assert run["total_generated"] == sum(item["generated"] for item in expected.values())
        assert run["total_accepted"] == sum(item["accepted"] for item in expected.values())
        assert run["total_rejected"] == sum(item["rejected"] for item in expected.values())
    for level in range(1, 6):
        assert expected[str(level)]["generated"] == sum(task["difficulty"] == level for task in tasks)


def test_restarted_mock_and_unknown_provenance_stays_explicit(persisted_mvp_api):
    data = persisted_mvp_api
    listing = data["client"].get(f"/api/v1/runs/{data['run_id']}/evaluations").json()
    for evaluation_id, expected in [
        (data["evaluation_id"], (True, "mock", "simulated")),
        ("legacy-mock", (True, "mock", "simulated")),
        ("legacy-unknown", (None, "unknown", "unverified")),
    ]:
        detail = data["client"].get(f"/api/v1/evaluations/{evaluation_id}").json()
        listed = next(item for item in listing if item["evaluation_id"] == evaluation_id)
        for item in (detail, listed):
            assert (item.get("is_mock"), item.get("provider_id"), item.get("evaluation_mode")) == expected
            assert item["evaluation_mode"] != "live"
        if evaluation_id == data["evaluation_id"]:
            for field in ("accuracy", "correct_count", "successful_requests", "failed_requests", "difficulty_breakdown"):
                assert detail[field] == data["immediate_summary"][field]
        else:
            assert detail["accuracy"] == 0.5 and detail["correct_count"] == 1


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
def test_restarted_http_public_download_is_self_contained_and_private_free(persisted_mvp_api, format):
    data = persisted_mvp_api
    tasks = data["client"].get(f"/api/v1/runs/{data['run_id']}/tasks?accepted_only=true&limit=100").json()
    response = data["client"].get(f"/api/v1/runs/{data['run_id']}/export", params={
        "include_answer_key": "false", "format": format,
    })
    assert response.status_code == 200
    expected_ids = {task["task_id"] for task in tasks}
    assert expected_ids, "Export fixture must include accepted tasks"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert not any(name.startswith(("answer_key", "private/")) for name in names)
        assert {task["task_id"] for task in records(archive, f"tasks.{format}")} == expected_ids
        assert {item["task_id"] for item in records(archive, f"validation.{format}")} == expected_ids
        assert {name for name in names if name.startswith("images/")} == {task["image_path"] for task in tasks}
        for task in tasks:
            assert hashlib.sha256(archive.read(task["image_path"])).hexdigest() == task["image_sha256"]
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["export_scope"] == "accepted_tasks"
        assert manifest["exported_tasks"] == len(expected_ids)


@pytest.mark.parametrize("credential,status", [(None, 401), ("invalid-reviewer-key", 403)])
@pytest.mark.parametrize("route", ["tasks/{task_id}", "review/{task_id}/mask"])
def test_restarted_private_inspection_stays_authorized(persisted_mvp_api, credential, status, route):
    data = persisted_mvp_api
    task = data["client"].get(f"/api/v1/runs/{data['run_id']}/tasks?limit=1").json()[0]
    path = route.format(task_id=task["task_id"])
    headers = {"X-Reviewer-Key": credential} if credential else {}
    response = data["client"].get(f"/api/v1/runs/{data['run_id']}/{path}", headers=headers)
    assert response.status_code == status
    assert "reference_answer" not in response.text


@pytest.mark.parametrize("invalid", [{"count": 101}, {"defect_options": {"resolution": [512]}}])
def test_invalid_generation_does_not_create_run(persisted_mvp_api, invalid):
    client = persisted_mvp_api["client"]
    before = {run["run_id"] for run in client.get("/api/v1/runs").json()}
    response = client.post("/api/v1/runs", json={"family": "manufacturing_defects", **invalid})
    assert response.status_code in (400, 422)
    assert {run["run_id"] for run in client.get("/api/v1/runs").json()} == before


class ScriptedMockProvider(MockVisionProvider):
    """Offline boundary fixture returns correct, incorrect, or transport failure."""

    def __init__(self, responses):
        super().__init__()
        self.responses = iter(responses)

    async def predict(self, image_path: Path, question: str):
        response = next(self.responses)
        return ("", 1.0, None, "Offline fixture transport failure") if response is None else (response, 1.0, 1, None)


@pytest.mark.parametrize("responses,accuracy,incorrect", [(["yes", "no", None], 0.5, 1), ([None, None, None], None, 0)])
def test_persisted_failed_requests_are_not_wrong_answers(tmp_path, responses, accuracy, incorrect):
    tasks = [TaskRecord(task_id=f"task-{index}", run_id="offline", family="charts", task_type="label",
                        difficulty=1 if index < 2 else 5, seed=1, image_path=f"images/{index}.png",
                        image_sha256="0" * 64, question="Is the selected mark present?", answer_type="boolean",
                        validation_status="accepted") for index in range(3)]
    answers = {task.task_id: AnswerKeyRecord(task_id=task.task_id, reference_answer="yes",
                                            answer_type="boolean", scoring_rule={}, oracle_inputs={},
                                            reference_method="fixture") for task in tasks}
    summary, predictions = asyncio.run(MultimodalEvaluator(ScriptedMockProvider(responses)).evaluate_batch(
        "offline-evaluation", "offline", tasks, answers, tmp_path))
    assert summary.accuracy == accuracy
    assert summary.incorrect_count == incorrect
    assert summary.failed_requests == responses.count(None)
    storage = BenchmarkStorage(db_path=tmp_path / "evaluation.sqlite", data_dir=tmp_path / "artifacts")
    storage.save_evaluation(summary, predictions)
    persisted = BenchmarkStorage(db_path=storage.db_path, data_dir=storage.data_dir).get_evaluation(summary.evaluation_id)
    assert persisted["accuracy"] == accuracy
    assert persisted["failed_requests"] == responses.count(None)
    assert sum(item["correct"] is False for item in persisted["predictions"]) == incorrect
    assert all(item["correct"] is None for item in persisted["predictions"] if item["status"] == "failed")
    assert persisted["difficulty_breakdown"]["Level 5"]["accuracy"] is None
    assert persisted["is_mock"] is True
    assert persisted["evaluation_mode"] == "simulated"
