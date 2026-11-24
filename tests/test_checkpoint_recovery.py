"""Independent durable-job crash tests using real local workers and zero model HTTP.

The provider stub fsyncs a side-effect counter before returning. These records
represent synthetic paid effects only; they are never live benchmark evidence.
"""

from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time

import httpx
from PIL import Image
import pytest

from packages.benchmark.schemas import AnswerKeyRecord, RunManifest, TaskRecord
from packages.benchmark.storage import BenchmarkStorage


REPOSITORY = Path(__file__).resolve().parents[1]
RUN_ID = "checkpoint-fixture"
REVIEWER_KEY = "checkpoint-reviewer-fake-secret-7d21"
PROVIDER_KEY = "checkpoint-provider-fake-secret-913a"

WORKER_SOURCE = r'''
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uvicorn

from packages.benchmark import evaluator
from packages.benchmark.storage import BenchmarkStorage

root = Path(os.environ["CHECKPOINT_TEST_RUNTIME"])
control_path = root / (os.environ["CHECKPOINT_TEST_WORKER"] + "-control.json")

def control():
    return json.loads(control_path.read_text(encoding="utf-8"))

def append(filename, record):
    with (root / filename).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({**record, "pid": os.getpid()}) + "\n")
        stream.flush()
        os.fsync(stream.fileno())

async def local_counted_provider(self, image_path, question):
    task_id = image_path.stem
    append("markers.jsonl", {"event": "before_provider", "task_id": task_id})
    while control().get("pause_before_side_effect") == task_id:
        await asyncio.sleep(0.01)
    append("side-effects.jsonl", {"task_id": task_id, "provider_id": self.provider_id})
    if control().get("exit_after_side_effect") == task_id:
        os._exit(71)
    if control().get("cancel_after_side_effect") == task_id:
        raise asyncio.CancelledError()
    while control().get("pause_after_side_effect") == task_id:
        await asyncio.sleep(0.01)
    self.last_request_metadata = {"transport_attempts": 1,
        "image_sha256": hashlib.sha256(image_path.read_bytes()).hexdigest(),
        "prompt_sha256": hashlib.sha256(evaluator.vision_prompt(question).encode()).hexdigest(),
        "returned_model_id": "local-fake-provider"}
    return ("Beta" if task_id == "task_1" else "Alpha"), 1.0, 1, None

evaluator.OpenAIVisionProvider.predict = local_counted_provider
evaluator.OpenRouterVisionProvider.predict = local_counted_provider

original_complete = getattr(BenchmarkStorage, "complete_evaluation_task", None)
if original_complete:
    committed = 0
    def complete(self, *args, **kwargs):
        global committed
        task_id = args[1] if len(args) > 1 else kwargs["task_id"]
        if control().get("exit_before_commit") == task_id:
            append("markers.jsonl", {"event": "before_commit", "task_id": task_id})
            os._exit(72)
        if control().get("fail_commit"):
            raise sqlite3.OperationalError("database or disk is full")
        result = original_complete(self, *args, **kwargs)
        committed += 1
        append("markers.jsonl", {"event": "completion_committed", "task_id": task_id})
        if control().get("exit_after_completed") == committed:
            os._exit(73)
        return result
    BenchmarkStorage.complete_evaluation_task = complete

original_claim = getattr(BenchmarkStorage, "claim_next_evaluation_task", None)
if original_claim:
    def claim(self, *args, **kwargs):
        if control().get("exit_before_claim"):
            append("markers.jsonl", {"event": "before_claim"})
            os._exit(74)
        if control().get("fail_claim"):
            raise sqlite3.OperationalError("database or disk is full")
        return original_claim(self, *args, **kwargs)
    BenchmarkStorage.claim_next_evaluation_task = claim

# No production endpoint or crash hook is added; only this disposable worker is patched.
from services.api.main import app
uvicorn.run(app, host="127.0.0.1", port=int(os.environ["CHECKPOINT_TEST_PORT"]), access_log=False)
'''


def read_records(path):
    if not path.exists():
        return []
    # A reader can race the append; only complete, fsynced records count as effects.
    lines = path.read_bytes().splitlines(keepends=True)
    return [json.loads(line) for line in lines if line.endswith(b"\n")]


def wait_until(predicate, description, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(0.025)
    pytest.fail(f"Timed out waiting for {description}")


class RecoveryRuntime:
    def __init__(self, root):
        self.root = root
        self.db = root / "index.sqlite"
        self.artifacts = root / "artifacts"
        self.effects = root / "side-effects.jsonl"
        self.markers = root / "markers.jsonl"
        self.worker_script = root / "worker.py"
        self.worker_script.write_text(WORKER_SOURCE, encoding="utf-8")
        storage = BenchmarkStorage(db_path=self.db, data_dir=self.artifacts)
        run_dir = storage.get_run_dir(RUN_ID)
        tasks, answers = [], []
        for index in range(4):
            task_id = f"task_{index}"
            image = run_dir / f"images/{task_id}.png"
            image.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (16, 12), (index * 20, 70, 120)).save(image)
            tasks.append(TaskRecord(task_id=task_id, run_id=RUN_ID, family="synthetic_charts",
                task_type="label", difficulty=1, seed=42, image_path=f"images/{task_id}.png",
                image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(), question="Which mark is selected?",
                answer_type="label", options=["Alpha", "Beta"], validation_status="accepted"))
            answers.append(AnswerKeyRecord(task_id=task_id, reference_answer="Alpha", answer_type="label",
                oracle_inputs={"private": "checkpoint-oracle-canary"}, reference_method="fixture"))
        storage.save_run(RunManifest(run_id=RUN_ID, total_generated=4, total_accepted=4,
                                    config={"family": "synthetic_charts", "seed": 42}), tasks, answers, [])

    def set_control(self, name, values):
        path = self.root / f"{name}-control.json"
        temporary = self.root / f"{name}-control.tmp"
        temporary.write_text(json.dumps(values), encoding="utf-8")
        temporary.replace(path)

    def records(self):
        return read_records(self.effects)

    def checkpoint_states(self, evaluation_id):
        with sqlite3.connect(self.db) as connection:
            return dict(connection.execute("SELECT task_id, state FROM evaluation_task_checkpoints WHERE evaluation_id = ? ORDER BY ordinal",
                                           (evaluation_id,)).fetchall())

    def evaluation_id(self, client_request_id):
        with sqlite3.connect(self.db) as connection:
            row = connection.execute("SELECT evaluation_id FROM evaluations WHERE client_request_id = ?",
                                     (client_request_id,)).fetchone()
        assert row, "The immutable job must exist before dispatch"
        return row[0]

    def expire_dead_worker_lease(self, evaluation_id):
        # Advance only lease time after a real hard kill; crash effects are not simulated.
        with sqlite3.connect(self.db) as connection:
            connection.execute("UPDATE evaluations SET lease_expires_at = ? WHERE evaluation_id = ?",
                               (time.time() - 1, evaluation_id))

    def assert_no_persisted_credentials(self):
        for path in self.root.glob("index.sqlite*"):
            if path.is_file():
                data = path.read_bytes()
                assert PROVIDER_KEY.encode() not in data
                assert REVIEWER_KEY.encode() not in data

    @contextmanager
    def worker(self, name="worker", control=None):
        self.set_control(name, control or {})
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        environment = {**os.environ, "PYTHONPATH": str(REPOSITORY), "APP_ENV": "test",
            "DB_PATH": str(self.db), "DATA_DIR": str(self.artifacts), "REVIEWER_API_KEY": REVIEWER_KEY,
            "OPENAI_API_KEY": "", "OPENROUTER_API_KEY": "", "CHECKPOINT_TEST_RUNTIME": str(self.root),
            "CHECKPOINT_TEST_WORKER": name, "CHECKPOINT_TEST_PORT": str(port)}
        with (self.root / f"{name}-server.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen([sys.executable, str(self.worker_script)], cwd=self.root, env=environment,
                stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10, trust_env=False,
                              headers={"X-Reviewer-Key": REVIEWER_KEY}) as client:
                try:
                    def healthy():
                        if process.poll() is not None:
                            pytest.fail(f"Local checkpoint worker exited {process.returncode}; inspect {name}-server.log")
                        try:
                            return client.get("/health", timeout=0.2).status_code == 200
                        except httpx.TransportError:
                            return False
                    wait_until(healthy, "checkpoint API startup", timeout=30)
                    yield client, process
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait(timeout=5)


@pytest.fixture
def recovery_runtime(tmp_path):
    return RecoveryRuntime(tmp_path)


def start_payload(client_request_id, **changes):
    return {"provider": "openai", "model_id": "gpt-6-luna", "sample_size": 4,
            "client_request_id": client_request_id, "api_key": PROVIDER_KEY, **changes}


def create(client, payload):
    return client.post(f"/api/v1/runs/{RUN_ID}/evaluations", json=payload)


def resume(client, evaluation_id):
    return client.post(f"/api/v1/evaluations/{evaluation_id}/resume",
                       json={"confirmed": True, "api_key": PROVIDER_KEY})


def detail(client, request_id):
    response = client.get(f"/api/v1/evaluation-requests/{request_id}")
    assert response.status_code == 200, response.text
    return response.json()


def crash_request(client, process, payload, expected_exit):
    try:
        response = create(client, payload)
        assert response.status_code in (200, 202), response.text
    except httpx.TransportError:
        pass
    assert process.wait(timeout=5) == expected_exit, "The worker must really exit, not merely raise in the request"


def test_hard_exit_before_dispatch_resumes_all_pending_tasks(recovery_runtime):
    runtime, request_id = recovery_runtime, "before-dispatch"
    with runtime.worker(control={"exit_before_claim": True}) as (client, process):
        crash_request(client, process, start_payload(request_id), 74)
    evaluation_id = runtime.evaluation_id(request_id)
    assert runtime.records() == []
    assert set(runtime.checkpoint_states(evaluation_id).values()) == {"pending"}
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        assert detail(client, request_id)["evaluation_id"] == evaluation_id
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        assert response.json()["evaluation_id"] == evaluation_id
    assert len(runtime.records()) == 4
    assert set(runtime.checkpoint_states(evaluation_id).values()) == {"completed"}
    runtime.assert_no_persisted_credentials()


def test_hard_exit_after_commits_never_replays_correct_or_wrong_results(recovery_runtime):
    runtime, request_id = recovery_runtime, "two-durable-results"
    with runtime.worker(control={"exit_after_completed": 2}) as (client, process):
        crash_request(client, process, start_payload(request_id), 73)
    evaluation_id = runtime.evaluation_id(request_id)
    assert runtime.checkpoint_states(evaluation_id) == {
        "task_0": "completed", "task_1": "completed", "task_2": "pending", "task_3": "pending"}
    assert [record["task_id"] for record in runtime.records()] == ["task_0", "task_1"]
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        before = detail(client, request_id)
        assert [prediction["correct"] for prediction in before["predictions"]] == [True, False]
        replay = create(client, start_payload(request_id))
        assert replay.status_code == 200, replay.text
        assert replay.json()["evaluation_id"] == evaluation_id and replay.json()["replayed"] is True
        assert len(runtime.records()) == 2, "Replaying an interrupted request ID is read-only until explicit resume"
        for confirmation in ({}, {"confirmed": False}):
            blocked = client.post(f"/api/v1/evaluations/{evaluation_id}/resume",
                                  json={"api_key": PROVIDER_KEY, **confirmation})
            assert blocked.status_code in (400, 422)
            assert len(runtime.records()) == 2
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        after = detail(client, request_id)
        assert after["evaluation_id"] == evaluation_id
        assert (after["successful_requests"], after["correct_count"], after["incorrect_count"]) == (4, 3, 1)
        assert after["accuracy"] == 0.75
        assert len({prediction["task_id"] for prediction in after["predictions"]}) == 4
    assert [record["task_id"] for record in runtime.records()] == ["task_0", "task_1", "task_2", "task_3"]
    runtime.assert_no_persisted_credentials()


@pytest.mark.parametrize("crash_control,expected_exit", [("exit_after_side_effect", 71), ("exit_before_commit", 72)])
def test_hard_exit_after_effect_preserves_uncertain_and_requires_explicit_linked_retry(recovery_runtime, crash_control, expected_exit):
    runtime, request_id = recovery_runtime, "charged-before-commit"
    with runtime.worker(control={crash_control: "task_0"}) as (client, process):
        crash_request(client, process, start_payload(request_id), expected_exit)
    evaluation_id = runtime.evaluation_id(request_id)
    assert runtime.checkpoint_states(evaluation_id)["task_0"] == "in_flight"
    assert [record["task_id"] for record in runtime.records()] == ["task_0"]
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        parent = detail(client, request_id)
        assert runtime.checkpoint_states(evaluation_id) == {
            "task_0": "uncertain", "task_1": "completed", "task_2": "completed", "task_3": "completed"}
        assert {prediction["task_id"] for prediction in parent["predictions"]} == {"task_1", "task_2", "task_3"}
        assert len(runtime.records()) == 4
        retry = {"provider": "openai", "model_id": "gpt-6-luna", "api_key": PROVIDER_KEY,
                 "client_request_id": "explicit-uncertain-retry", "retry_uncertain_from": evaluation_id,
                 "confirmed": True, "acknowledge_duplicate_charge": True}
        for confirmation in ({}, {"confirmed": False}):
            unconfirmed = {key: value for key, value in retry.items() if key != "confirmed"}
            blocked = create(client, {**unconfirmed, **confirmation})
            assert blocked.status_code in (400, 422)
            assert len(runtime.records()) == 4
        blocked = create(client, {**retry, "acknowledge_duplicate_charge": False})
        assert blocked.status_code in (400, 409, 422)
        assert len(runtime.records()) == 4
        response = create(client, retry)
        assert response.status_code == 200, response.text
        child_id = response.json()["evaluation_id"]
        assert child_id != evaluation_id
        assert response.json()["summary"]["evaluated_tasks"] == 1
        assert len(runtime.records()) == 5
        assert [record["task_id"] for record in runtime.records()].count("task_0") == 2
        assert detail(client, request_id)["predictions"] == parent["predictions"]
        with sqlite3.connect(runtime.db) as connection:
            assert connection.execute("SELECT retry_evaluation_id FROM evaluation_task_checkpoints WHERE evaluation_id=? AND task_id='task_0'",
                                      (evaluation_id,)).fetchone()[0] == child_id
        duplicate_retry = create(client, {**retry, "client_request_id": "another-uncertain-retry"})
        assert duplicate_retry.status_code == 409
        assert len(runtime.records()) == 5
    runtime.assert_no_persisted_credentials()


def test_duplicate_request_id_is_single_dispatch_and_changed_payload_conflicts(recovery_runtime):
    runtime, request_id = recovery_runtime, "concurrent-initial"
    with runtime.worker(control={"pause_after_side_effect": "task_0"}) as (client, _):
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(create, client, start_payload(request_id))
            try:
                wait_until(lambda: len(runtime.records()) == 1, "first provider side effect")
                evaluation_id = runtime.evaluation_id(request_id)
                replay = create(client, start_payload(request_id))
                assert replay.status_code == 200, replay.text
                assert replay.json()["evaluation_id"] == evaluation_id
                assert replay.json()["replayed"] is True
                conflict = create(client, start_payload(request_id, sample_size=3))
                assert conflict.status_code == 409
                assert len(runtime.records()) == 1
            finally:
                runtime.set_control("worker", {})
            assert first.result(timeout=10).status_code == 200
    assert len(runtime.records()) == 4
    runtime.assert_no_persisted_credentials()


def test_concurrent_resumes_cannot_acquire_the_same_job(recovery_runtime):
    runtime, request_id = recovery_runtime, "concurrent-resume"
    with runtime.worker(control={"exit_after_completed": 2}) as (client, process):
        crash_request(client, process, start_payload(request_id), 73)
    evaluation_id = runtime.evaluation_id(request_id)
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted", {"pause_after_side_effect": "task_2"}) as (client, _):
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(resume, client, evaluation_id)
            try:
                wait_until(lambda: len(runtime.records()) == 3, "resumed provider side effect")
                second = resume(client, evaluation_id)
                assert second.status_code == 409
                assert len(runtime.records()) == 3
            finally:
                runtime.set_control("restarted", {})
            assert first.result(timeout=10).status_code == 200
    assert [record["task_id"] for record in runtime.records()] == ["task_0", "task_1", "task_2", "task_3"]


def test_expired_owner_cannot_commit_after_a_new_fenced_worker_takes_over(recovery_runtime):
    runtime, request_id = recovery_runtime, "stale-fenced-owner"
    with runtime.worker("old", {"pause_after_side_effect": "task_0"}) as (old_client, _):
        with ThreadPoolExecutor(max_workers=1) as pool:
            old_request = pool.submit(create, old_client, start_payload(request_id))
            try:
                wait_until(lambda: len(runtime.records()) == 1, "old owner provider side effect")
                evaluation_id = runtime.evaluation_id(request_id)
                with sqlite3.connect(runtime.db) as connection:
                    original_epoch = connection.execute("SELECT lease_epoch FROM evaluations WHERE evaluation_id=?",
                                                        (evaluation_id,)).fetchone()[0]
                    # Simulate elapsed lease time while the old request is still awaiting a response.
                    connection.execute("UPDATE evaluations SET lease_expires_at=? WHERE evaluation_id=?",
                                       (time.time() - 1, evaluation_id))
                with runtime.worker("new") as (new_client, _):
                    takeover = resume(new_client, evaluation_id)
                    assert takeover.status_code == 200, takeover.text
                    runtime.set_control("old", {})
                    stale = old_request.result(timeout=10)
                    assert stale.status_code == 409, stale.text
                    latest = detail(new_client, request_id)
                    assert {prediction["task_id"] for prediction in latest["predictions"]} == {"task_1", "task_2", "task_3"}
                    assert runtime.checkpoint_states(evaluation_id)["task_0"] == "uncertain"
                    with sqlite3.connect(runtime.db) as connection:
                        assert connection.execute("SELECT lease_epoch FROM evaluations WHERE evaluation_id=?",
                                                  (evaluation_id,)).fetchone()[0] > original_epoch
            finally:
                runtime.set_control("old", {})
    assert [record["task_id"] for record in runtime.records()].count("task_0") == 1
    assert len(runtime.records()) == 4


def test_completion_transaction_rolls_back_prediction_checkpoint_and_aggregate_together(recovery_runtime):
    runtime, request_id = recovery_runtime, "atomic-rollback"
    with sqlite3.connect(runtime.db) as connection:
        connection.execute("""CREATE TRIGGER fail_checkpoint_completion BEFORE UPDATE OF state
            ON evaluation_task_checkpoints WHEN NEW.state = 'completed'
            BEGIN SELECT RAISE(ABORT, 'fixture checkpoint write failure'); END""")
    with runtime.worker() as (client, _):
        response = create(client, start_payload(request_id))
        assert response.status_code in (200, 500, 503), response.text
        evaluation_id = runtime.evaluation_id(request_id)
        assert len(runtime.records()) == 1
        with sqlite3.connect(runtime.db) as connection:
            assert connection.execute("SELECT COUNT(*) FROM predictions WHERE evaluation_id=?", (evaluation_id,)).fetchone()[0] == 0
            assert connection.execute("SELECT successful_requests FROM evaluations WHERE evaluation_id=?", (evaluation_id,)).fetchone()[0] == 0
            assert connection.execute("SELECT COUNT(*) FROM evaluation_task_checkpoints WHERE evaluation_id=? AND state='completed'",
                                      (evaluation_id,)).fetchone()[0] == 0
            connection.execute("DROP TRIGGER fail_checkpoint_completion")
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        assert runtime.checkpoint_states(evaluation_id)["task_0"] == "uncertain"
        assert len(detail(client, request_id)["predictions"]) == 3
    assert [record["task_id"] for record in runtime.records()].count("task_0") == 1


@pytest.mark.parametrize("fault,expected_effects", [("fail_claim", 0), ("fail_commit", 1)])
def test_simulated_sqlite_disk_failure_stops_dispatch_and_retains_durable_history(recovery_runtime, fault, expected_effects):
    """An injected SQLite error is not a claim that the physical test disk was full."""
    runtime, request_id = recovery_runtime, "sqlite-disk-fault"
    with runtime.worker(control={fault: True}) as (client, _):
        response = create(client, start_payload(request_id))
        assert response.status_code in (200, 500, 503), response.text
        evaluation_id = runtime.evaluation_id(request_id)
        assert len(runtime.records()) == expected_effects
        assert "completed" not in runtime.checkpoint_states(evaluation_id).values()
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        states = runtime.checkpoint_states(evaluation_id)
        assert list(states.values()).count("uncertain") == expected_effects
        assert len(detail(client, request_id)["predictions"]) == 4 - expected_effects
    assert len(runtime.records()) == 4
    runtime.assert_no_persisted_credentials()


def test_cancelled_inflight_request_is_not_automatically_replayed(recovery_runtime):
    runtime, request_id = recovery_runtime, "cancelled-provider-await"
    with runtime.worker(control={"cancel_after_side_effect": "task_0"}) as (client, _):
        try:
            response = create(client, start_payload(request_id))
            assert response.status_code in (200, 500, 503)
        except httpx.TransportError:
            pass
        evaluation_id = runtime.evaluation_id(request_id)
        assert len(runtime.records()) == 1
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        assert runtime.checkpoint_states(evaluation_id)["task_0"] == "uncertain"
        assert len(detail(client, request_id)["predictions"]) == 3
    assert [record["task_id"] for record in runtime.records()].count("task_0") == 1


@pytest.mark.parametrize("pause", ["pause_before_side_effect", "pause_after_side_effect"])
def test_provider_await_does_not_hold_a_sqlite_write_transaction(recovery_runtime, pause):
    runtime, request_id = recovery_runtime, "no-http-write-transaction"
    with runtime.worker(control={pause: "task_0"}) as (client, _):
        with ThreadPoolExecutor(max_workers=1) as pool:
            request = pool.submit(create, client, start_payload(request_id))
            try:
                wait_until(lambda: any(record.get("event") == "before_provider" for record in read_records(runtime.markers)),
                           "provider entry after durable claim")
                if pause == "pause_after_side_effect":
                    wait_until(lambda: len(runtime.records()) == 1, "paused synthetic provider side effect")
                evaluation_id = runtime.evaluation_id(request_id)
                assert runtime.checkpoint_states(evaluation_id)["task_0"] == "in_flight"
                # SQLite's own lock timeout is the assertion; no machine-speed threshold.
                with sqlite3.connect(runtime.db, timeout=0.1, isolation_level=None) as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    connection.execute("ROLLBACK")
                assert len(runtime.records()) == (1 if pause == "pause_after_side_effect" else 0)
            finally:
                runtime.set_control("worker", {})
            assert request.result(timeout=10).status_code == 200


@pytest.mark.parametrize("crash_control,expected_exit,expected_effects", [
    ({"exit_before_claim": True}, 74, 0), ({"exit_after_side_effect": "task_0"}, 71, 1),
])
def test_restart_and_public_reads_never_dispatch_or_reclassify_work(recovery_runtime, crash_control, expected_exit, expected_effects):
    runtime, request_id = recovery_runtime, "read-only-recovery"
    with runtime.worker(control=crash_control) as (client, process):
        crash_request(client, process, start_payload(request_id), expected_exit)
    evaluation_id = runtime.evaluation_id(request_id)
    runtime.expire_dead_worker_lease(evaluation_id)
    states_before = runtime.checkpoint_states(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        assert len(runtime.records()) == expected_effects
        for endpoint in ("/health", f"/api/v1/evaluation-requests/{request_id}",
                         f"/api/v1/evaluations/{evaluation_id}", f"/api/v1/runs/{RUN_ID}/evaluations"):
            response = client.get(endpoint)
            assert response.status_code == 200, response.text
            assert len(runtime.records()) == expected_effects
            assert runtime.checkpoint_states(evaluation_id) == states_before
        replay = create(client, start_payload(request_id))
        assert replay.status_code == 200, replay.text
        assert replay.json()["replayed"] is True
        assert len(runtime.records()) == expected_effects
        assert runtime.checkpoint_states(evaluation_id) == states_before


def test_completed_request_replay_after_restart_never_calls_provider_again(recovery_runtime):
    runtime, request_id = recovery_runtime, "completed-request-replay"
    with runtime.worker() as (client, _):
        response = create(client, start_payload(request_id))
        assert response.status_code == 200, response.text
        evaluation_id = response.json()["evaluation_id"]
        assert len(runtime.records()) == 4
        replay = create(client, start_payload(request_id))
        assert replay.status_code == 200 and replay.json()["evaluation_id"] == evaluation_id
        assert replay.json()["replayed"] is True
        assert len(runtime.records()) == 4
    with runtime.worker("restarted") as (client, _):
        replay = create(client, start_payload(request_id))
        assert replay.status_code == 200, replay.text
        assert replay.json()["evaluation_id"] == evaluation_id and replay.json()["replayed"] is True
        assert len(runtime.records()) == 4
        assert set(runtime.checkpoint_states(evaluation_id).values()) == {"completed"}
    runtime.assert_no_persisted_credentials()


def test_hard_exit_after_last_checkpoint_reconciles_without_any_new_request(recovery_runtime):
    runtime, request_id = recovery_runtime, "last-result-before-finalization"
    with runtime.worker(control={"exit_after_completed": 4}) as (client, process):
        crash_request(client, process, start_payload(request_id), 73)
    evaluation_id = runtime.evaluation_id(request_id)
    assert len(runtime.records()) == 4
    assert set(runtime.checkpoint_states(evaluation_id).values()) == {"completed"}
    runtime.expire_dead_worker_lease(evaluation_id)
    with runtime.worker("restarted") as (client, _):
        before = detail(client, request_id)
        assert before["status"] == "running"
        assert before["resume_available"] is True
        assert len(before["predictions"]) == 4
        response = resume(client, evaluation_id)
        assert response.status_code == 200, response.text
        after = detail(client, request_id)
        assert after["status"] == "completed"
        assert after["resume_available"] is False
        assert after["predictions"] == before["predictions"]
        assert len(runtime.records()) == 4


def test_fresh_uncertain_task_can_retry_when_an_older_uncertain_task_is_reserved(recovery_runtime):
    runtime, request_id = recovery_runtime, "separate-uncertain-waves"
    with runtime.worker(control={"cancel_after_side_effect": "task_0"}) as (client, _):
        response = create(client, start_payload(request_id))
        assert response.status_code == 500
        evaluation_id = runtime.evaluation_id(request_id)
        assert runtime.checkpoint_states(evaluation_id)["task_0"] == "uncertain"
        runtime.set_control("worker", {})
        retry = {"provider": "openai", "model_id": "gpt-6-luna", "api_key": PROVIDER_KEY,
                 "retry_uncertain_from": evaluation_id, "confirmed": True, "acknowledge_duplicate_charge": True}
        first = create(client, {**retry, "client_request_id": "uncertain-wave-one"})
        assert first.status_code == 200, first.text
        first_child = first.json()["evaluation_id"]
        assert first.json()["summary"]["evaluated_tasks"] == 1
        runtime.set_control("worker", {"cancel_after_side_effect": "task_1"})
        assert resume(client, evaluation_id).status_code == 500
        runtime.set_control("worker", {})
        assert resume(client, evaluation_id).status_code == 200
        assert runtime.checkpoint_states(evaluation_id) == {
            "task_0": "uncertain", "task_1": "uncertain", "task_2": "completed", "task_3": "completed"}
        second = create(client, {**retry, "client_request_id": "uncertain-wave-two"})
        assert second.status_code == 200, second.text
        second_child = second.json()["evaluation_id"]
        assert second_child != first_child
        assert second.json()["summary"]["evaluated_tasks"] == 1
        with sqlite3.connect(runtime.db) as connection:
            links = dict(connection.execute("SELECT task_id,retry_evaluation_id FROM evaluation_task_checkpoints WHERE evaluation_id=?",
                                            (evaluation_id,)).fetchall())
        assert links["task_0"] == first_child and links["task_1"] == second_child
    assert [record["task_id"] for record in runtime.records()].count("task_0") == 2
    assert [record["task_id"] for record in runtime.records()].count("task_1") == 2
    assert len(runtime.records()) == 6


def test_two_real_processes_serialize_legacy_schema_startup(tmp_path):
    database = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("""CREATE TABLE evaluations(evaluation_id TEXT PRIMARY KEY,run_id TEXT NOT NULL,
            model_id TEXT NOT NULL,status TEXT NOT NULL,total_tasks INTEGER,evaluated_tasks INTEGER,
            successful_requests INTEGER,failed_requests INTEGER,correct_count INTEGER,accuracy REAL,
            difficulty_breakdown_json TEXT NOT NULL,task_type_breakdown_json TEXT NOT NULL,created_at TEXT NOT NULL)""")
        connection.execute("INSERT INTO evaluations VALUES ('legacy','legacy-run','old-model','completed',1,1,1,0,1,1.0,'{}','{}','old-date')")
        before = connection.execute("SELECT * FROM evaluations").fetchall()
        columns = [row[1] for row in connection.execute("PRAGMA table_info(evaluations)")]
    script = tmp_path / "initialize.py"
    script.write_text('''import json,sys,time
from pathlib import Path
from packages.benchmark.storage import BenchmarkStorage
root,name=Path(sys.argv[1]),sys.argv[2]
(root/(name+"-ready")).touch()
deadline=time.monotonic()+15
while not (root/"go").exists():
    if time.monotonic()>deadline: raise RuntimeError("startup barrier timeout")
    time.sleep(0.01)
storage=BenchmarkStorage(db_path=root/"legacy.sqlite",data_dir=root/"artifacts")
(root/(name+"-result.json")).write_text(json.dumps(storage.get_evaluation("legacy")))
''', encoding="utf-8")
    processes = []
    try:
        for name in ("first", "second"):
            processes.append(subprocess.Popen([sys.executable, str(script), str(tmp_path), name], cwd=tmp_path,
                env={**os.environ, "PYTHONPATH": str(REPOSITORY)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
        wait_until(lambda: all((tmp_path / f"{name}-ready").exists() for name in ("first", "second")), "both legacy constructors")
        (tmp_path / "go").touch()
        assert [process.wait(timeout=15) for process in processes] == [0, 0]
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
    with sqlite3.connect(database) as connection:
        assert connection.execute(f"SELECT {','.join(columns)} FROM evaluations").fetchall() == before
    for name in ("first", "second"):
        record = json.loads((tmp_path / f"{name}-result.json").read_text())
        assert record["checkpoint_version"] == 0 and record["resume_available"] is False
        assert record["accuracy"] == 1.0 and record["correct_count"] == 1
