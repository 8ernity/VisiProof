"""Durable storage gates: no HTTP transport is used by these tests."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import sqlite3
import threading
import time

import pytest

from packages.benchmark.evaluator import MockVisionProvider, MultimodalEvaluator, task_request_provenance
from packages.benchmark.schemas import AnswerKeyRecord, EvaluationCheckpointPlan, EvaluationSummary, ModelPrediction, TaskRecord
from packages.benchmark.schemas import RunManifest
from packages.benchmark.evaluation_runner import CheckpointEvaluationRunner, build_checkpoint_plan, scoring_fingerprint
from packages.benchmark.storage import (BenchmarkStorage, EVALUATION_LEASE_TTL, EvaluationBusy,
    EvaluationConflict, EvaluationLeaseLost)


@pytest.fixture
def checkpoint_store(tmp_path):
    return BenchmarkStorage(db_path=tmp_path / "checkpoints.sqlite", data_dir=tmp_path / "artifacts")


def plan_for(storage, count=3):
    base = storage.ensure_run_dir("run-checkpoints")
    plan = []
    for index in range(count):
        image = base / f"task-{index}.png"
        image.write_bytes(f"offline-image-{index}".encode())
        task = TaskRecord(task_id=f"task-{index}", run_id="run-checkpoints", family="charts", task_type="boolean",
            difficulty=index % 5 + 1, seed=42, image_path=image.name,
            image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(), question="Is the marker visible?", answer_type="boolean")
        plan.append(EvaluationCheckpointPlan(task=task, **task_request_provenance(task, base), scoring_sha256="c" * 64))
    return plan


def summary_for(evaluation_id="eval-checkpoints"):
    return EvaluationSummary(evaluation_id=evaluation_id, run_id="run-checkpoints", model_id="mock_vision_v1",
        provider_id="mock", is_mock=True, provenance={"source": "offline_storage_fixture"})


def create_job(storage, *, evaluation_id="eval-checkpoints", client_id="request-1", count=3):
    plan, summary = plan_for(storage, count), summary_for(evaluation_id)
    storage.create_checkpointed_evaluation(summary, plan, client_id, "f" * 64)
    return plan, summary


def prediction_for(summary, item, correct=True):
    return ModelPrediction(evaluation_id=summary.evaluation_id, task_id=item.task.task_id,
        model_id=summary.model_id, provider_id=summary.provider_id, is_mock=summary.is_mock,
        response_text="yes" if correct is not None else "", parsed_answer="yes" if correct is not None else None,
        status="succeeded" if correct is not None else "failed", correct=correct, latency_ms=7.0,
        error_category="timeout" if correct is None else None,
        error_message="Offline fixture timeout" if correct is None else None,
        provenance={"image_sha256": item.image_sha256, "prompt_sha256": item.prompt_sha256})


def claim_and_complete(storage, lease, summary, item, correct=True, now=None):
    claimed = storage.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"], now=now)
    assert claimed["task_id"] == item.task.task_id
    storage.complete_evaluation_task(summary.evaluation_id, item.task.task_id, prediction_for(summary, item, correct),
                                    lease["lease_token"], lease["lease_epoch"], now=now)


def test_additive_checkpoint_migration_preserves_existing_evaluation_and_prediction_values(tmp_path):
    database = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database) as connection:
        connection.executescript("""CREATE TABLE evaluations (
            evaluation_id TEXT PRIMARY KEY,run_id TEXT NOT NULL,model_id TEXT NOT NULL,status TEXT NOT NULL,
            total_tasks INTEGER,evaluated_tasks INTEGER,successful_requests INTEGER,failed_requests INTEGER,
            correct_count INTEGER,accuracy REAL,difficulty_breakdown_json TEXT NOT NULL,task_type_breakdown_json TEXT NOT NULL,
            created_at TEXT NOT NULL,is_mock INTEGER,provider_id TEXT NOT NULL DEFAULT 'unknown',provenance_json TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE predictions (id INTEGER PRIMARY KEY AUTOINCREMENT,evaluation_id TEXT NOT NULL,task_id TEXT NOT NULL,
            model_id TEXT NOT NULL,response_text TEXT NOT NULL,parsed_answer TEXT,status TEXT NOT NULL,latency_ms REAL NOT NULL,
            tokens INTEGER,scoring_rule_version TEXT NOT NULL,correct INTEGER,error_message TEXT,error_category TEXT,
            is_mock INTEGER,provider_id TEXT NOT NULL DEFAULT 'unknown',provenance_json TEXT NOT NULL DEFAULT '{}');""")
        connection.execute("INSERT INTO evaluations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            "legacy", "legacy-run", "old-model", "partial", 2, 2, 1, 1, 0, 0.0, "{}", "{}", "2026-11-24", None, "unknown", '{"old":true}'))
        connection.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            1, "legacy", "legacy-task", "old-model", "", None, "failed", 9, None, "old-version", None,
            "Old failure", "timeout", None, "unknown", '{"preserve":1}'))
        old_columns = {table: [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]
                       for table in ("evaluations", "predictions")}
        before = {table: connection.execute(f"SELECT * FROM {table}").fetchall() for table in old_columns}
    for _ in range(2):
        storage = BenchmarkStorage(db_path=database, data_dir=tmp_path / "artifacts")
        with sqlite3.connect(database) as connection:
            for table, columns in old_columns.items():
                assert connection.execute(f"SELECT {','.join(columns)} FROM {table}").fetchall() == before[table]
        legacy = storage.get_evaluation("legacy")
        assert legacy["checkpoint_version"] == 0 and legacy["checkpoint_counts"] is None
        assert legacy["resume_available"] is False
        assert legacy["predictions"][0]["correct"] is None
        with pytest.raises(EvaluationConflict):
            storage.acquire_evaluation_lease("legacy")


def test_plan_is_committed_empty_and_frozen_before_any_dispatch(checkpoint_store):
    plan, summary = create_job(checkpoint_store)
    reopened = BenchmarkStorage(db_path=checkpoint_store.db_path, data_dir=checkpoint_store.data_dir)
    result = reopened.get_evaluation(summary.evaluation_id)
    assert result["status"] == "pending" and result["client_request_id"] == "request-1"
    assert result["total_tasks"] == 3 and result["evaluated_tasks"] == 0
    assert result["accuracy"] is None and result["predictions"] == []
    assert result["checkpoint_counts"] == {"pending": 3, "in_flight": 0, "completed": 0, "uncertain": 0}
    assert result["resume_available"] is True
    frozen = reopened.get_evaluation_plan(summary.evaluation_id)
    assert [item["ordinal"] for item in frozen] == [0, 1, 2]
    assert [json.loads(item["public_task_json"])["task_id"] for item in frozen] == [item.task.task_id for item in plan]
    assert all(item["scoring_sha256"] == "c" * 64 for item in frozen)
    assert "scoring_sha256" not in json.dumps(result) and "c" * 64 not in json.dumps(result)
    assert "lease_token" not in json.dumps(result)
    assert reopened.list_evaluations_for_run(summary.run_id)[0]["checkpoint_counts"] == result["checkpoint_counts"]


def test_matching_request_returns_original_without_dispatch_or_plan_replacement(checkpoint_store):
    plan, summary = create_job(checkpoint_store)
    before = checkpoint_store.get_evaluation_plan(summary.evaluation_id)
    result = checkpoint_store.create_checkpointed_evaluation(summary_for("different-id"), [], "request-1", "f" * 64)
    assert result == {"evaluation_id": summary.evaluation_id, "created": False}
    assert checkpoint_store.get_evaluation_plan(summary.evaluation_id) == before
    assert len(checkpoint_store.list_evaluations_for_run(summary.run_id)) == 1
    assert checkpoint_store.get_evaluation_by_client_request_id("request-1")["evaluation_id"] == summary.evaluation_id
    with pytest.raises(EvaluationConflict):
        checkpoint_store.create_checkpointed_evaluation(summary_for("different-id"), plan, "request-1", "a" * 64)
    with pytest.raises(EvaluationConflict):
        checkpoint_store.get_evaluation_by_client_request_id("request-1", "a" * 64)


def test_concurrent_same_request_creates_one_plan_only(checkpoint_store):
    plan = plan_for(checkpoint_store)
    stores = [BenchmarkStorage(db_path=checkpoint_store.db_path, data_dir=checkpoint_store.data_dir) for _ in range(2)]
    barrier = threading.Barrier(2)

    def create(index):
        barrier.wait(timeout=3)
        return stores[index].create_checkpointed_evaluation(summary_for(f"race-{index}"), plan, "same-request", "f" * 64)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, range(2)))
    assert sorted(result["created"] for result in results) == [False, True]
    assert len({result["evaluation_id"] for result in results}) == 1
    assert len(checkpoint_store.list_evaluations_for_run("run-checkpoints")) == 1
    assert len(checkpoint_store.get_evaluation_plan(results[0]["evaluation_id"])) == 3


def test_null_client_ids_remain_backward_compatible(checkpoint_store):
    plan = plan_for(checkpoint_store, 1)
    for evaluation_id in ("first", "second"):
        assert checkpoint_store.create_checkpointed_evaluation(summary_for(evaluation_id), plan, None, "f" * 64)["created"] is True
    assert len(checkpoint_store.list_evaluations_for_run("run-checkpoints")) == 2


def test_lease_claim_excludes_other_workers_and_has_no_open_transaction(checkpoint_store):
    plan, summary = create_job(checkpoint_store)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    assert lease["lease_expires_at"] > time.time() + 120
    with pytest.raises(EvaluationBusy):
        checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    assert result["execution"]["lease_active"] is True and result["resume_available"] is False
    claimed = checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    assert claimed["state"] == "in_flight" and claimed["task_id"] == plan[0].task.task_id
    # An independent writer succeeds while the worker would be waiting for HTTP.
    with sqlite3.connect(checkpoint_store.db_path, timeout=0.2) as connection:
        connection.execute("UPDATE runs SET status=status WHERE run_id='unrelated'")
    with pytest.raises(EvaluationConflict):
        checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    with pytest.raises(EvaluationConflict):
        checkpoint_store.finish_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    with pytest.raises(ValueError):
        checkpoint_store.acquire_evaluation_lease(summary.evaluation_id, ttl=120)


def test_concurrent_lease_acquisition_has_exactly_one_owner(checkpoint_store):
    _, summary = create_job(checkpoint_store, count=1)
    stores = [BenchmarkStorage(db_path=checkpoint_store.db_path, data_dir=checkpoint_store.data_dir) for _ in range(2)]
    barrier = threading.Barrier(2)

    def acquire(index):
        barrier.wait(timeout=3)
        try:
            return stores[index].acquire_evaluation_lease(summary.evaluation_id)
        except EvaluationBusy:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(acquire, range(2)))
    assert sum(result is not None for result in results) == 1
    assert checkpoint_store.get_evaluation(summary.evaluation_id)["execution"]["lease_epoch"] == 1


def test_lock_wait_cannot_validate_lease_using_time_before_transaction(checkpoint_store):
    """An actual SQLite lock wait crosses a shortened test lease's expiration."""
    _, summary = create_job(checkpoint_store, count=1)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    attempting = threading.Event()

    def blocked_claim():
        attempting.set()
        return checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])

    with sqlite3.connect(checkpoint_store.db_path) as connection, ThreadPoolExecutor(max_workers=1) as pool:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("UPDATE evaluations SET lease_expires_at=? WHERE evaluation_id=?", (time.time() + 0.1, summary.evaluation_id))
        result = pool.submit(blocked_claim)
        assert attempting.wait(timeout=2)
        time.sleep(0.25)
        connection.commit()
        with pytest.raises(EvaluationLeaseLost):
            result.result(timeout=3)
    assert checkpoint_store.get_evaluation(summary.evaluation_id)["checkpoint_counts"]["pending"] == 1


def test_expired_takeover_marks_inflight_uncertain_and_fences_stale_worker(checkpoint_store):
    plan, summary = create_job(checkpoint_store)
    old = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id, now=100)
    claim_and_complete(checkpoint_store, old, summary, plan[0], True, now=101)
    checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, old["lease_token"], old["lease_epoch"], now=102)
    with pytest.raises(EvaluationLeaseLost):
        checkpoint_store.complete_evaluation_task(summary.evaluation_id, plan[1].task.task_id, prediction_for(summary, plan[1]),
                                                  old["lease_token"], old["lease_epoch"], now=253)
    new = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id, now=253)
    assert new["lease_epoch"] == old["lease_epoch"] + 1 and new["lease_token"] != old["lease_token"]
    for action in (
        lambda: checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, old["lease_token"], old["lease_epoch"], now=254),
        lambda: checkpoint_store.interrupt_evaluation(summary.evaluation_id, old["lease_token"], old["lease_epoch"], now=254),
        lambda: checkpoint_store.complete_evaluation_task(summary.evaluation_id, plan[1].task.task_id, prediction_for(summary, plan[1]),
            old["lease_token"], old["lease_epoch"], now=254),
    ):
        with pytest.raises(EvaluationLeaseLost):
            action()
    claim_and_complete(checkpoint_store, new, summary, plan[2], False, now=254)
    checkpoint_store.finish_evaluation(summary.evaluation_id, new["lease_token"], new["lease_epoch"], now=255)
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    assert result["status"] == "interrupted"
    assert result["checkpoint_counts"] == {"pending": 0, "in_flight": 0, "completed": 2, "uncertain": 1}
    assert [prediction["correct"] for prediction in result["predictions"]] == [True, False]
    assert result["accuracy"] == 0.5 and result["retryable_uncertain"] == 1


@pytest.mark.parametrize("target", ["checkpoint", "summary"])
def test_prediction_checkpoint_and_aggregate_rollback_together(checkpoint_store, target):
    plan, summary = create_job(checkpoint_store)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    claim_and_complete(checkpoint_store, lease, summary, plan[0])
    checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    if target == "checkpoint":
        trigger = """CREATE TRIGGER abort_commit BEFORE UPDATE OF state ON evaluation_task_checkpoints
            WHEN NEW.state='completed' AND NEW.task_id='task-1' BEGIN SELECT RAISE(ABORT,'simulated commit failure'); END"""
    else:
        trigger = """CREATE TRIGGER abort_commit BEFORE UPDATE OF evaluated_tasks ON evaluations
            BEGIN SELECT RAISE(ABORT,'simulated aggregate failure'); END"""
    with sqlite3.connect(checkpoint_store.db_path) as connection:
        connection.execute(trigger)
    with pytest.raises(sqlite3.IntegrityError):
        checkpoint_store.complete_evaluation_task(summary.evaluation_id, plan[1].task.task_id, prediction_for(summary, plan[1]),
                                                  lease["lease_token"], lease["lease_epoch"])
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    assert result["evaluated_tasks"] == 1 and len(result["predictions"]) == 1
    assert result["checkpoint_counts"] == {"pending": 1, "in_flight": 1, "completed": 1, "uncertain": 0}
    assert result["accuracy"] == 1.0
    with sqlite3.connect(checkpoint_store.db_path) as connection:
        connection.execute("DROP TRIGGER abort_commit")
    checkpoint_store.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    assert result["checkpoint_counts"] == {"pending": 1, "in_flight": 0, "completed": 1, "uncertain": 1}


@pytest.mark.parametrize("mutation", ["model", "provider", "mock", "image", "prompt", "success_unscored", "failure_scored"])
def test_commit_rejects_prediction_identity_or_hash_mismatch(checkpoint_store, mutation):
    plan, summary = create_job(checkpoint_store, count=1)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    prediction = prediction_for(summary, plan[0])
    if mutation in {"model", "provider", "mock"}:
        setattr(prediction, {"model": "model_id", "provider": "provider_id", "mock": "is_mock"}[mutation],
                False if mutation == "mock" else "different")
    elif mutation in {"image", "prompt"}:
        prediction.provenance[f"{mutation}_sha256"] = "d" * 64
    elif mutation == "success_unscored":
        prediction.correct = None
    else:
        prediction.status = "failed"
    with pytest.raises(EvaluationConflict):
        checkpoint_store.complete_evaluation_task(summary.evaluation_id, plan[0].task.task_id, prediction,
                                                  lease["lease_token"], lease["lease_epoch"])
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    assert result["predictions"] == [] and result["evaluated_tasks"] == 0
    assert result["checkpoint_counts"]["in_flight"] == 1


def test_duplicate_completion_and_legacy_saver_cannot_overwrite_checkpointed_history(checkpoint_store):
    plan, summary = create_job(checkpoint_store, count=1)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    claim_and_complete(checkpoint_store, lease, summary, plan[0], False)
    before = checkpoint_store.get_evaluation(summary.evaluation_id)
    with pytest.raises(EvaluationConflict):
        checkpoint_store.complete_evaluation_task(summary.evaluation_id, plan[0].task.task_id, prediction_for(summary, plan[0], True),
                                                  lease["lease_token"], lease["lease_epoch"])
    with pytest.raises(EvaluationConflict):
        checkpoint_store.save_evaluation(summary, [])
    assert checkpoint_store.get_evaluation(summary.evaluation_id) == before
    assert len(before["predictions"]) == 1 and before["correct_count"] == 0


@pytest.mark.parametrize("kind", ["failed", "uncertain"])
def test_retry_reservation_is_atomic_and_excludes_competing_child_ids(checkpoint_store, kind):
    plan, summary = create_job(checkpoint_store, count=1)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    if kind == "failed":
        claim_and_complete(checkpoint_store, lease, summary, plan[0], None)
        checkpoint_store.finish_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    else:
        checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
        checkpoint_store.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    original_predictions = checkpoint_store.get_evaluation(summary.evaluation_id)["predictions"]
    stores = [BenchmarkStorage(db_path=checkpoint_store.db_path, data_dir=checkpoint_store.data_dir) for _ in range(2)]
    barrier = threading.Barrier(2)

    def create(index):
        barrier.wait(timeout=3)
        try:
            return stores[index].create_checkpointed_evaluation(summary_for(f"child-{index}"), plan,
                f"child-request-{index}", str(index) * 64, retry_parent_id=summary.evaluation_id, retry_kind=kind)
        except EvaluationConflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, range(2)))
    assert sum(result is not None for result in results) == 1
    child_id = next(result["evaluation_id"] for result in results if result)
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    assert result["retry_children"] == [child_id]
    assert result[f"retryable_{kind}"] == 0
    assert result["predictions"] == original_predictions
    assert len(checkpoint_store.list_evaluations_for_run(summary.run_id)) == 2
    winning_index = int(child_id[-1])
    replay = checkpoint_store.create_checkpointed_evaluation(summary_for("unused-child"), [],
        f"child-request-{winning_index}", str(winning_index) * 64, retry_parent_id=summary.evaluation_id, retry_kind=kind)
    assert replay == {"evaluation_id": child_id, "created": False}


def test_checkpoint_aggregate_matches_existing_mixed_batch_scoring(checkpoint_store):
    plan = plan_for(checkpoint_store)
    tasks = [item.task for item in plan]
    answers = {task.task_id: AnswerKeyRecord(task_id=task.task_id, reference_answer="yes", answer_type="boolean", reference_method="fixture")
               for task in tasks}

    class OfflineProvider(MockVisionProvider):
        def __init__(self):
            super().__init__()
            self.responses = iter([("yes", 2, 1, None), ("no", 2, 1, None), ("", 2, None, "Fixture timeout")])

        async def predict(self, image_path, question):
            return next(self.responses)

    summary, predictions = asyncio.run(MultimodalEvaluator(OfflineProvider()).evaluate_batch(
        "aggregate", "run-checkpoints", tasks, answers, checkpoint_store.get_run_dir("run-checkpoints")))
    checkpoint_store.create_checkpointed_evaluation(summary, plan, "aggregate-request", "f" * 64)
    lease = checkpoint_store.acquire_evaluation_lease(summary.evaluation_id)
    for item, prediction in zip(plan, predictions):
        checkpoint_store.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
        checkpoint_store.complete_evaluation_task(summary.evaluation_id, item.task.task_id, prediction, lease["lease_token"], lease["lease_epoch"])
    checkpoint_store.finish_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    result = checkpoint_store.get_evaluation(summary.evaluation_id)
    for field in ("total_tasks", "evaluated_tasks", "successful_requests", "failed_requests", "correct_count",
                  "incorrect_count", "accuracy", "difficulty_breakdown", "task_type_breakdown"):
        assert result[field] == getattr(summary, field)
    assert result["status"] == "partial" and result["resume_available"] is False
    assert result["checkpoint_counts"] == {"pending": 0, "in_flight": 0, "completed": 3, "uncertain": 0}
    assert result["retryable_failed"] == 1


@pytest.fixture
def durable_api(checkpoint_store, monkeypatch):
    from fastapi.testclient import TestClient
    from services.api.main import app
    from services.api.routers import evaluations

    items = plan_for(checkpoint_store)
    tasks = [item.task for item in items]
    answers = [AnswerKeyRecord(task_id=task.task_id, reference_answer="yes", answer_type="boolean",
        oracle_inputs={"private": "scoring-answer-canary"}, reference_method="offline_fixture") for task in tasks]
    checkpoint_store.save_run(RunManifest(run_id="run-checkpoints", config={"seed": 42, "family": "charts"}), tasks, answers, [])
    calls = []

    class CountedProvider(MockVisionProvider):
        async def predict(self, image_path, question):
            calls.append(image_path.name)
            return "no" if image_path.name == "task-1.png" else "yes", 7, 2, None

    monkeypatch.setattr(evaluations, "storage", checkpoint_store)
    monkeypatch.setattr(evaluations, "MockVisionProvider", CountedProvider)
    with TestClient(app) as client:
        yield client, checkpoint_store, calls, tasks, CountedProvider


def pending_api_job(storage, tasks, evaluation_id="pending-job", client_id="pending-request"):
    answers = storage.get_answer_key_map("run-checkpoints")
    plan = build_checkpoint_plan(tasks, answers, storage.get_run_dir("run-checkpoints"))
    summary = summary_for(evaluation_id)
    storage.create_checkpointed_evaluation(summary, plan, client_id, "f" * 64)
    return plan, summary


def test_initial_dispatch_has_committed_plan_and_claim_before_provider(durable_api, monkeypatch):
    client, storage, calls, tasks, provider_class = durable_api
    original = provider_class.predict

    async def checked(provider, image_path, question):
        jobs = storage.list_evaluations_for_run("run-checkpoints")
        assert len(jobs) == 1 and jobs[0]["checkpoint_version"] == 1
        assert jobs[0]["checkpoint_counts"]["in_flight"] == 1
        assert len(storage.get_evaluation_plan(jobs[0]["evaluation_id"])) == 3
        return await original(provider, image_path, question)

    monkeypatch.setattr(provider_class, "predict", checked)
    response = client.post("/api/v1/runs/run-checkpoints/evaluations", json={"provider": "mock", "client_request_id": "initial"})
    assert response.status_code == 200, response.text
    record = storage.get_evaluation(response.json()["evaluation_id"])
    assert calls == ["task-0.png", "task-1.png", "task-2.png"]
    assert [item["correct"] for item in record["predictions"]] == [True, False, True]
    assert record["accuracy"] == 0.6667 and record["status"] == "completed"
    assert record["client_request_id"] == "initial" and record["execution"]["lease_active"] is False
    assert "scoring_sha256" not in response.text and "scoring-answer-canary" not in response.text
    assert client.get("/api/v1/evaluation-requests/initial").json() == record


def test_idempotent_replay_ignores_changed_source_and_credentials_but_never_dispatches(durable_api):
    client, storage, calls, _, _ = durable_api
    request = {"provider": "mock", "client_request_id": "same-id"}
    initial = client.post("/api/v1/runs/run-checkpoints/evaluations", json=request)
    assert initial.status_code == 200
    evaluation_id = initial.json()["evaluation_id"]
    (storage.get_run_dir("run-checkpoints") / "task-0.png").write_bytes(b"changed-after-completion")
    calls.clear()
    replay = client.post("/api/v1/runs/run-checkpoints/evaluations", json={**request, "api_key": "never-store-this-key"})
    assert replay.status_code == 200 and replay.json()["replayed"] is True
    assert replay.json()["evaluation_id"] == evaluation_id and calls == []
    assert "never-store-this-key" not in replay.text
    assert client.post("/api/v1/runs/run-checkpoints/evaluations", json={**request, "sample_size": 1}).status_code == 409
    assert calls == [] and len(storage.list_evaluations_for_run("run-checkpoints")) == 1


def test_omitted_client_id_gets_returned_server_id_that_can_be_reused(durable_api):
    client, storage, calls, _, _ = durable_api
    first = client.post("/api/v1/runs/run-checkpoints/evaluations", json={"provider": "mock"})
    assert first.status_code == 200, first.text
    request_id = first.json()["summary"]["client_request_id"]
    assert isinstance(request_id, str) and request_id
    calls.clear()
    replay = client.post("/api/v1/runs/run-checkpoints/evaluations", json={"provider": "MOCK", "sample_size": 100,
        "model_id": "mock_vision_v1", "client_request_id": request_id})
    assert replay.status_code == 200 and replay.json()["replayed"] is True
    assert replay.json()["evaluation_id"] == first.json()["evaluation_id"] and calls == []


@pytest.mark.parametrize("mutation", ["image", "question", "options", "acceptance", "scoring"])
def test_resume_revalidates_all_frozen_inputs_before_dispatch(durable_api, mutation):
    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks)
    with storage._get_connection() as connection:
        if mutation == "image":
            (storage.get_run_dir("run-checkpoints") / "task-0.png").write_bytes(b"tampered")
        elif mutation == "scoring":
            connection.execute("UPDATE answer_keys SET reference_answer='no' WHERE task_id='task-0'")
        else:
            field, value = {"question": ("question", "changed"), "options": ("options_json", '["different"]'),
                "acceptance": ("validation_status", "rejected")}[mutation]
            connection.execute(f"UPDATE tasks SET {field}=? WHERE task_id='task-0'", (value,))
    response = client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={"confirmed": True})
    assert response.status_code == 409, response.text
    assert calls == [] and storage.get_evaluation(summary.evaluation_id)["predictions"] == []
    assert storage.get_evaluation(summary.evaluation_id)["checkpoint_counts"]["pending"] == 3


def test_resume_only_sends_pending_and_preserves_success_and_wrong_answers(durable_api):
    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks)
    lease = storage.acquire_evaluation_lease(summary.evaluation_id)
    claim_and_complete(storage, lease, summary, plan[0], True)
    claim_and_complete(storage, lease, summary, plan[1], False)
    storage.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    previous = storage.get_evaluation(summary.evaluation_id)["predictions"]
    assert client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={}).status_code == 400
    assert client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={"confirmed": True, "provider": "openai"}).status_code == 422
    response = client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={"confirmed": True})
    assert response.status_code == 200, response.text
    result = storage.get_evaluation(summary.evaluation_id)
    assert calls == ["task-2.png"] and result["predictions"][:2] == previous
    assert result["status"] == "completed" and result["accuracy"] == 0.6667
    calls.clear()
    assert client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={"confirmed": True}).status_code == 200
    assert calls == []


@pytest.mark.parametrize("committed_last", [False, True])
def test_expired_last_claim_or_last_commit_can_recover_with_zero_dispatch(durable_api, committed_last):
    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks[:1])
    lease = storage.acquire_evaluation_lease(summary.evaluation_id)
    if committed_last:
        claim_and_complete(storage, lease, summary, plan[0], True)
    else:
        storage.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    with storage._get_connection() as connection:
        connection.execute("UPDATE evaluations SET lease_expires_at=? WHERE evaluation_id=?", (time.time() - 1, summary.evaluation_id))
    before = storage.get_evaluation(summary.evaluation_id)
    assert before["resume_available"] is True
    response = client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={"confirmed": True})
    assert response.status_code == 200, response.text
    after = storage.get_evaluation(summary.evaluation_id)
    assert calls == [] and after["checkpoint_counts"]["pending"] == 0
    if committed_last:
        assert after["status"] == "completed" and after["predictions"] == before["predictions"]
    else:
        assert after["status"] == "interrupted" and after["retryable_uncertain"] == 1


def test_uncertain_retry_requires_consent_reserves_parent_and_deduplicates_child(durable_api):
    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks[:2])
    lease = storage.acquire_evaluation_lease(summary.evaluation_id)
    claim_and_complete(storage, lease, summary, plan[0], True)
    storage.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    storage.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    before = storage.get_evaluation(summary.evaluation_id)
    payload = {"provider": "mock", "retry_uncertain_from": summary.evaluation_id, "client_request_id": "uncertain-child"}
    assert client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload).status_code == 400
    assert client.post("/api/v1/runs/run-checkpoints/evaluations", json={**payload, "confirmed": True}).status_code == 400
    assert calls == [] and storage.get_evaluation(summary.evaluation_id)["retryable_uncertain"] == 1
    payload.update(confirmed=True, acknowledge_duplicate_charge=True)
    created = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert created.status_code == 200, created.text
    child_id = created.json()["evaluation_id"]
    assert calls == ["task-1.png"]
    child = storage.get_evaluation(child_id)
    assert child["provenance"]["retry_uncertain_from"] == summary.evaluation_id
    assert child["provenance"]["duplicate_charge_acknowledged"] is True
    assert child["total_tasks"] == 1 and child["predictions"][0]["correct"] is False
    assert storage.get_evaluation(summary.evaluation_id)["predictions"] == before["predictions"]
    calls.clear()
    assert client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload).json()["replayed"] is True
    assert client.post("/api/v1/runs/run-checkpoints/evaluations", json={**payload, "sample_size": 1}).status_code == 409
    assert client.post("/api/v1/runs/run-checkpoints/evaluations", json={**payload, "client_request_id": "different-id"}).status_code == 409
    assert calls == [] and storage.get_evaluation(summary.evaluation_id)["retry_children"] == [child_id]


@pytest.mark.parametrize("kind", ["failed", "uncertain"])
def test_new_retryable_tasks_do_not_replay_or_block_on_earlier_reserved_child(durable_api, kind):
    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks[:2])
    lease = storage.acquire_evaluation_lease(summary.evaluation_id)
    if kind == "failed":
        claim_and_complete(storage, lease, summary, plan[0], None)
    else:
        storage.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    storage.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    payload = {"provider": "mock", f"retry_{kind}_from": summary.evaluation_id,
               "confirmed": True, "acknowledge_duplicate_charge": kind == "uncertain", "client_request_id": "first-child"}
    first = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert first.status_code == 200, first.text
    first_child = storage.get_evaluation(first.json()["evaluation_id"])
    assert calls == ["task-0.png"]
    # Simulate a later resumed request completing as failed, or becoming uncertain.
    lease = storage.acquire_evaluation_lease(summary.evaluation_id)
    if kind == "failed":
        claim_and_complete(storage, lease, summary, plan[1], None)
    else:
        storage.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    storage.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
    original_results = storage.get_evaluation(summary.evaluation_id)["predictions"]
    calls.clear()
    second = client.post("/api/v1/runs/run-checkpoints/evaluations", json={**payload, "client_request_id": "second-child"})
    assert second.status_code == 200, second.text
    assert calls == ["task-1.png"]
    assert storage.get_evaluation(first_child["evaluation_id"]) == first_child
    assert storage.get_evaluation(summary.evaluation_id)["predictions"] == original_results
    assert set(storage.get_evaluation(summary.evaluation_id)["retry_children"]) == {first_child["evaluation_id"], second.json()["evaluation_id"]}


def test_runner_cancellation_preserves_prefix_and_marks_only_current_request_uncertain(durable_api):
    _, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks)

    class CancelledProvider(MockVisionProvider):
        async def predict(self, image_path, question):
            calls.append(image_path.name)
            if image_path.name == "task-1.png":
                raise asyncio.CancelledError()
            return "yes", 1, 1, None

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(CheckpointEvaluationRunner(storage, MultimodalEvaluator(CancelledProvider())).run(summary.evaluation_id))
    result = storage.get_evaluation(summary.evaluation_id)
    assert calls == ["task-0.png", "task-1.png"]
    assert result["checkpoint_counts"] == {"pending": 1, "in_flight": 0, "completed": 1, "uncertain": 1}
    assert result["predictions"][0]["correct"] is True and result["successful_requests"] == 1
    assert result["status"] == "interrupted" and result["execution"]["lease_active"] is False


def test_checkpoint_write_failure_preserves_prefix_replay_and_pending_only_resume(durable_api, monkeypatch):
    client, storage, calls, _, _ = durable_api
    complete = storage.complete_evaluation_task
    fail_once = [True]

    def simulated_storage_failure(evaluation_id, task_id, prediction, token, epoch, **kwargs):
        if task_id == "task-1" and fail_once[0]:
            fail_once[0] = False
            raise sqlite3.OperationalError("Simulated storage failure secret-canary")
        return complete(evaluation_id, task_id, prediction, token, epoch, **kwargs)

    monkeypatch.setattr(storage, "complete_evaluation_task", simulated_storage_failure)
    payload = {"provider": "mock", "client_request_id": "interrupted-request"}
    interrupted = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert interrupted.status_code == 500 and "secret-canary" not in interrupted.text
    saved = client.get("/api/v1/evaluation-requests/interrupted-request").json()
    assert calls == ["task-0.png", "task-1.png"]
    assert saved["checkpoint_counts"] == {"pending": 1, "in_flight": 0, "completed": 1, "uncertain": 1}
    assert saved["predictions"][0]["correct"] is True and saved["accuracy"] == 1.0
    calls.clear()
    replay = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert replay.status_code == 200 and replay.json()["replayed"] is True and calls == []
    resumed = client.post(f"/api/v1/evaluations/{saved['evaluation_id']}/resume", json={"confirmed": True})
    assert resumed.status_code == 200 and calls == ["task-2.png"]
    after = storage.get_evaluation(saved["evaluation_id"])
    assert after["checkpoint_counts"] == {"pending": 0, "in_flight": 0, "completed": 2, "uncertain": 1}
    assert after["predictions"][0] == saved["predictions"][0]


def test_busy_resume_and_tampered_initial_image_never_dispatch(durable_api):
    client, storage, calls, tasks, _ = durable_api
    _, summary = pending_api_job(storage, tasks)
    storage.acquire_evaluation_lease(summary.evaluation_id)
    assert client.post(f"/api/v1/evaluations/{summary.evaluation_id}/resume", json={"confirmed": True}).status_code == 409
    assert calls == []
    (storage.get_run_dir("run-checkpoints") / "task-0.png").write_bytes(b"changed-before-initial-submission")
    response = client.post("/api/v1/runs/run-checkpoints/evaluations", json={"provider": "mock", "client_request_id": "tampered"})
    assert response.status_code == 409 and calls == []
    assert storage.get_evaluation_by_client_request_id("tampered") is None


def test_simultaneous_legacy_startup_serializes_additive_schema_migration(tmp_path):
    database = tmp_path / "concurrent-legacy.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("""CREATE TABLE evaluations(evaluation_id TEXT PRIMARY KEY,run_id TEXT NOT NULL,
            model_id TEXT NOT NULL,status TEXT NOT NULL,total_tasks INTEGER DEFAULT 0,evaluated_tasks INTEGER DEFAULT 0,
            successful_requests INTEGER DEFAULT 0,failed_requests INTEGER DEFAULT 0,correct_count INTEGER DEFAULT 0,
            accuracy REAL,difficulty_breakdown_json TEXT NOT NULL,task_type_breakdown_json TEXT NOT NULL,created_at TEXT NOT NULL)""")
        connection.execute("INSERT INTO evaluations VALUES ('legacy','run','old-model','completed',1,1,1,0,1,1.0,'{}','{}','old-date')")
    barrier = threading.Barrier(2)

    def initialize(index):
        barrier.wait(timeout=3)
        storage = BenchmarkStorage(db_path=database, data_dir=tmp_path / "artifacts")
        return storage.get_evaluation("legacy")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(initialize, range(2)))
    assert all(result["correct_count"] == 1 and result["accuracy"] == 1.0 and result["checkpoint_version"] == 0 for result in results)


def make_retryable_prefix(storage, plan, summary, kind, index):
    lease = storage.acquire_evaluation_lease(summary.evaluation_id)
    if kind == "failed":
        claim_and_complete(storage, lease, summary, plan[index], None)
    else:
        claimed = storage.claim_next_evaluation_task(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])
        assert claimed["task_id"] == plan[index].task.task_id
    storage.interrupt_evaluation(summary.evaluation_id, lease["lease_token"], lease["lease_epoch"])


@pytest.mark.parametrize("kind", ["failed", "uncertain"])
def test_retry_count_growth_requires_new_confirmation_before_provider_initialization(durable_api, monkeypatch, kind):
    from services.api.routers import evaluations

    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks[:2])
    make_retryable_prefix(storage, plan, summary, kind, 0)
    acknowledged_count = storage.get_evaluation(summary.evaluation_id)[f"retryable_{kind}"]
    assert acknowledged_count == 1
    # Another explicit recovery produces an additional failure after the dialog snapshot.
    make_retryable_prefix(storage, plan, summary, kind, 1)
    before = storage.get_evaluation(summary.evaluation_id)
    assert before[f"retryable_{kind}"] == 2
    payload = {"provider": "mock", f"retry_{kind}_from": summary.evaluation_id,
        "client_request_id": "count-bound-retry", "expected_retry_count": acknowledged_count,
        "confirmed": True, "acknowledge_duplicate_charge": kind == "uncertain"}
    initialize = evaluations.initialized_provider

    def forbidden_initialization(*args, **kwargs):
        pytest.fail("Count mismatch must be rejected before provider initialization")

    monkeypatch.setattr(evaluations, "initialized_provider", forbidden_initialization)
    rejected = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert rejected.status_code == 409, rejected.text
    assert calls == [] and storage.get_evaluation(summary.evaluation_id) == before
    assert len(storage.list_evaluations_for_run("run-checkpoints")) == 1
    assert all(item["retry_evaluation_id"] is None for item in storage.get_evaluation_plan(summary.evaluation_id))
    monkeypatch.setattr(evaluations, "initialized_provider", initialize)
    payload["expected_retry_count"] = 2
    accepted = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert accepted.status_code == 200, accepted.text
    assert calls == ["task-0.png", "task-1.png"]
    assert accepted.json()["summary"]["total_tasks"] == 2
    calls.clear()
    monkeypatch.setattr(evaluations, "initialized_provider", forbidden_initialization)
    replay = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert replay.status_code == 200 and replay.json()["replayed"] is True and calls == []
    mismatch = client.post("/api/v1/runs/run-checkpoints/evaluations", json={**payload, "expected_retry_count": 1})
    assert mismatch.status_code == 409 and calls == []


@pytest.mark.parametrize("kind", ["failed", "uncertain"])
def test_retry_count_is_rechecked_atomically_if_parent_grows_after_api_precheck(durable_api, monkeypatch, kind):
    client, storage, calls, tasks, _ = durable_api
    plan, summary = pending_api_job(storage, tasks[:2])
    make_retryable_prefix(storage, plan, summary, kind, 0)
    create = storage.create_checkpointed_evaluation
    raced = [False]

    def grow_before_reservation(*args, **kwargs):
        if not raced[0]:
            raced[0] = True
            make_retryable_prefix(storage, plan, summary, kind, 1)
        return create(*args, **kwargs)

    monkeypatch.setattr(storage, "create_checkpointed_evaluation", grow_before_reservation)
    payload = {"provider": "mock", f"retry_{kind}_from": summary.evaluation_id, "client_request_id": "raced-count",
        "expected_retry_count": 1, "confirmed": True, "acknowledge_duplicate_charge": kind == "uncertain"}
    rejected = client.post("/api/v1/runs/run-checkpoints/evaluations", json=payload)
    assert raced[0] and rejected.status_code == 409, rejected.text
    assert calls == [] and len(storage.list_evaluations_for_run("run-checkpoints")) == 1
    assert storage.get_evaluation_by_client_request_id("raced-count") is None
    assert all(item["retry_evaluation_id"] is None for item in storage.get_evaluation_plan(summary.evaluation_id))
    accepted = client.post("/api/v1/runs/run-checkpoints/evaluations", json={**payload, "expected_retry_count": 2})
    assert accepted.status_code == 200, accepted.text
    assert calls == ["task-0.png", "task-1.png"]


@pytest.mark.parametrize("invalid", [0, 101, True, "1", 1.5])
def test_expected_retry_count_requires_a_bounded_integer_before_any_effect(durable_api, invalid):
    client, storage, calls, _, _ = durable_api
    response = client.post("/api/v1/runs/run-checkpoints/evaluations", json={"provider": "mock",
        "retry_failed_from": "source", "client_request_id": "invalid-count", "expected_retry_count": invalid})
    assert response.status_code == 422
    assert calls == [] and storage.list_evaluations_for_run("run-checkpoints") == []
