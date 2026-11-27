"""Phase 7 & Phase 10 verification: reproducible stratified sampling and database scale/pagination."""

from __future__ import annotations

import hashlib
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from packages.benchmark.evaluator import select_evaluation_tasks
from packages.benchmark.schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    ModelPrediction,
    RunManifest,
    TaskRecord,
    ValidationReportRecord,
)
from packages.benchmark.storage import BenchmarkStorage
from services.api.main import app
from services.api.routers import evaluations as eval_router
from services.api.routers import runs as runs_router


def _make_sample_pool() -> list[TaskRecord]:
    categories = ["identification", "counting", "spatial", "comparison", "region"]
    tasks: list[TaskRecord] = []
    idx = 1
    for img_num in range(1, 6):
        img_id = f"img_{img_num:05d}"
        for cat in categories:
            diff = ((img_num + categories.index(cat)) % 5) + 1
            tasks.append(
                TaskRecord(
                    schema_version="2.0",
                    task_id=f"run_sample_t{idx:04d}",
                    run_id="run_sample",
                    image_id=img_id,
                    family="manufacturing_defects",
                    task_type=cat,
                    difficulty=diff,
                    seed=42 + img_num,
                    image_path=f"images/run_sample_t{idx:04d}.png",
                    image_sha256=hashlib.sha256(f"{img_id}_{cat}".encode()).hexdigest(),
                    question=f"Sample question {idx}?",
                    answer_type="string",
                    validation_status="accepted",
                )
            )
            idx += 1
    return tasks


def test_stratified_sampling_prioritizes_distinct_images_and_is_reproducible():
    pool = _make_sample_pool()
    first, meta1 = select_evaluation_tasks(pool, 5)
    second, meta2 = select_evaluation_tasks(list(reversed(pool)), 5)

    assert [t.task_id for t in first] == [t.task_id for t in second]
    assert meta1 == meta2
    assert meta1["sampling_method"] == "stratified_image_balanced_v1"
    assert meta1["selected_count"] == 5
    assert meta1["distinct_images_selected"] == 5
    assert len({t.task_type for t in first}) == 5
    assert len({t.difficulty for t in first}) >= 4

    # Small pool limitation reporting when sample_size exceeds distinct images
    large_subset, meta_large = select_evaluation_tasks(pool, 10)
    assert len(large_subset) == 10
    assert meta_large["distinct_images_selected"] == 5
    assert meta_large["fully_balanced"] is False
    assert "Shared source images reused" in meta_large["balance_note"]


def test_api_evaluation_records_stratified_sampling_and_frozen_task_set(tmp_path, monkeypatch):
    store = BenchmarkStorage(db_path=tmp_path / "sample.db", data_dir=tmp_path / "data")
    from packages.benchmark.orchestrator import BenchmarkOrchestrator
    from packages.benchmark.schemas import GenerationSpec

    monkeypatch.setattr(runs_router, "storage", store)
    monkeypatch.setattr(runs_router, "orchestrator", BenchmarkOrchestrator(store))
    monkeypatch.setattr(eval_router, "storage", store)

    client = TestClient(app)
    create_resp = client.post(
        "/api/v1/runs",
        json={
            "family": "manufacturing_defects",
            "count": 15,
            "seed": 42,
            "difficulty_levels": [1, 2, 3, 4, 5],
            "defect_options": {"min_instances": 2, "max_instances": 2},
        },
    )
    assert create_resp.status_code == 200
    run_id = create_resp.json()["run_id"]

    eval_resp = client.post(
        f"/api/v1/runs/{run_id}/evaluations",
        json={"provider": "mock", "sample_size": 3},
    )
    assert eval_resp.status_code == 200
    summary = eval_resp.json()["summary"]
    sampling = summary["provenance"]["sampling"]
    assert sampling["selected_count"] <= 3
    assert sampling["distinct_images_selected"] == min(sampling["selected_count"], sampling["distinct_images_available"])
    assert sampling["distinct_images_selected"] >= 2
    assert len(summary["provenance"]["task_ids"]) == summary["total_tasks"]
    assert len(summary["provenance"]["task_set_sha256"]) == 64


def test_database_indexes_pagination_and_concurrent_read_performance(tmp_path):
    store = BenchmarkStorage(db_path=tmp_path / "scale.db", data_dir=tmp_path / "data")

    # Verify indexes exist
    with store._get_connection() as conn:
        indexes = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
        }
    assert {
        "idx_runs_created",
        "idx_tasks_run_status_id",
        "idx_validations_run_id",
        "idx_evaluations_run_created",
        "idx_predictions_eval_id",
    } <= indexes

    # Seed 1,200 tasks across 3 runs + 30 evaluations
    for r_idx in range(3):
        run_id = f"run_scale_{r_idx}"
        tasks, answers, vals = [], [], []
        for t_idx in range(400):
            tid = f"{run_id}_t{t_idx:04d}"
            tasks.append(
                TaskRecord(
                    schema_version="2.0",
                    task_id=tid,
                    run_id=run_id,
                    image_id=f"img_{t_idx:05d}",
                    family="charts",
                    task_type="order_statistic_label",
                    difficulty=(t_idx % 5) + 1,
                    seed=100 + t_idx,
                    image_path=f"images/{tid}.png",
                    image_sha256="a" * 64,
                    question="Question?",
                    answer_type="label",
                    validation_status="accepted" if t_idx % 10 != 0 else "rejected",
                )
            )
            answers.append(
                AnswerKeyRecord(
                    task_id=tid,
                    reference_answer="Alpha",
                    answer_type="label",
                    reference_method="fixture",
                )
            )
            vals.append(
                ValidationReportRecord(
                    task_id=tid,
                    accepted=(t_idx % 10 != 0),
                    checks=[],
                    rejection_codes=[],
                    validator_version="3.0.0",
                )
            )
        manifest = RunManifest(
            run_id=run_id,
            total_generated=400,
            total_accepted=360,
            total_rejected=40,
            config={"family": "charts", "seed": 100 + r_idx},
        )
        store.save_run(manifest, tasks, answers, vals)

        for e_idx in range(10):
            eval_id = f"eval_{r_idx}_{e_idx:02d}"
            preds = [
                ModelPrediction(
                    evaluation_id=eval_id,
                    task_id=tasks[p_i].task_id,
                    model_id="mock_vision_v1",
                    is_mock=True,
                    provider_id="mock",
                    status="succeeded",
                    latency_ms=10.0,
                    correct=True,
                )
                for p_i in range(5)
            ]
            store.save_evaluation(
                EvaluationSummary(
                    evaluation_id=eval_id,
                    run_id=run_id,
                    model_id="mock_vision_v1",
                    is_mock=True,
                    provider_id="mock",
                    total_tasks=5,
                    evaluated_tasks=5,
                    successful_requests=5,
                    correct_count=5,
                    accuracy=1.0,
                ),
                preds,
            )

    tracemalloc.start()
    t0 = time.perf_counter()

    page1 = store.list_runs(limit=2, offset=0)
    page2 = store.list_runs(limit=2, offset=2)
    assert len(page1) == 2 and len(page2) == 1
    assert {r["run_id"] for r in page1 + page2} == {"run_scale_0", "run_scale_1", "run_scale_2"}

    task_page = store.get_tasks("run_scale_0", limit=50, offset=50, accepted_only=True)
    assert len(task_page) == 50
    assert all(t["validation_status"] == "accepted" for t in task_page)

    eval_page = store.list_evaluations_for_run("run_scale_0", limit=4, offset=2)
    assert len(eval_page) == 4
    assert all("predictions" not in e for e in eval_page)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(store.get_tasks, "run_scale_1", 25, i * 25, True)
            for i in range(8)
        ]
        results = [f.result(timeout=5) for f in futures]
    assert all(len(r) == 25 for r in results)

    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert elapsed < 5.0
    assert peak < 50 * 1024 * 1024
