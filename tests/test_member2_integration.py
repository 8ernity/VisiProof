"""Supervisor acceptance: persisted pixels, exports, authorization and replay."""

import hashlib
import io
import json
import zipfile

import cv2
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from packages.benchmark import adapters
from packages.benchmark.defects.annotations import DefectInstance, DefectScene
from packages.benchmark.defects.generation import DefectGenerator
from packages.benchmark.defects.questions import DefectQuestionFactory
from packages.benchmark.defects.validation import IndependentDefectValidator
from packages.benchmark.exporter import DatasetExporter
from packages.benchmark.orchestrator import BenchmarkOrchestrator
from packages.benchmark.schemas import GenerationSpec
from packages.benchmark.storage import BenchmarkStorage
from services.api.config import settings
from services.api.main import app
from services.api.routers import evaluations, runs


def make_storage(tmp_path):
    return BenchmarkStorage(db_path=tmp_path / "benchmark.db", data_dir=tmp_path / "data")


def test_saved_png_pixels_hashes_and_private_scene_roundtrip(tmp_path, monkeypatch):
    storage = make_storage(tmp_path)
    captured = {}
    generate = DefectQuestionFactory.generate_task

    def capture(self, *args, **kwargs):
        task, key, image = generate(self, *args, **kwargs)
        captured[task["task_id"]] = image.copy()
        return task, key, image

    monkeypatch.setattr(DefectQuestionFactory, "generate_task", capture)
    spec = GenerationSpec(count=25, difficulty_levels=[1, 2, 3, 4, 5], seed=42,
                          output_format="parquet", defect_options={"min_instances": 2, "max_instances": 2})
    manifest = BenchmarkOrchestrator(storage).generate_run(spec, "roundtrip")
    assert manifest.total_generated == 25
    assert manifest.total_accepted + manifest.total_rejected == 25
    assert manifest.total_accepted > 0
    assert manifest.images_generated == 5
    assert manifest.generator_sources == {"visiproof_procedural": "v1", "question_factory": "v3", "independent_validator": "v3"}
    run_dir = storage.get_run_dir("roundtrip")
    stored_tasks = storage.get_tasks("roundtrip", limit=100)
    assert len({(task["task_type"], task["difficulty"]) for task in stored_tasks}) == 25
    for task in stored_tasks:
        image_path = run_dir / task["image_path"]
        assert hashlib.sha256(image_path.read_bytes()).hexdigest() == task["image_sha256"]
        with Image.open(image_path) as image:
            assert np.array_equal(np.asarray(image.convert("RGB")), captured[task["task_id"]])
    for annotation_path in (run_dir / "private/annotations").glob("*.json"):
        annotation = json.loads(annotation_path.read_text())
        for path_key, hash_key in (("image_path", "image_sha256"), ("mask_path", "mask_sha256"),
                                   ("instance_mask_path", "instance_mask_sha256"),
                                   ("clean_substrate_path", "clean_substrate_sha256")):
            assert hashlib.sha256((run_dir / annotation[path_key]).read_bytes()).hexdigest() == annotation[hash_key]
        rgb = np.asarray(Image.open(run_dir / annotation["image_path"]).convert("RGB"))
        clean = np.asarray(Image.open(run_dir / annotation["clean_substrate_path"]).convert("RGB"))
        mask = np.asarray(Image.open(run_dir / annotation["mask_path"]))
        labels = np.asarray(Image.open(run_dir / annotation["instance_mask_path"]))
        instances = [DefectInstance(**{**item, "class_name": item["class"]}) for item in annotation["instances"]]
        scene = DefectScene(annotation["image_id"], rgb, clean, mask, labels, instances,
                            annotation["surface"], annotation["seed"], annotation["render_conditions"])
        assert IndependentDefectValidator().validate_scene(scene)[0]
        scene.binary_mask = np.zeros_like(mask)
        assert not IndependentDefectValidator().validate_scene(scene)[0]


def test_manufacturing_does_not_import_optional_legacy_adapters(tmp_path, monkeypatch):
    def unavailable(name):
        raise AssertionError(f"Optional legacy adapter loaded: {name}")
    monkeypatch.setattr(adapters, "__getattr__", unavailable)
    manifest = BenchmarkOrchestrator(make_storage(tmp_path)).generate_run(
        GenerationSpec(task_types=["counting"], difficulty_levels=[1], count=1), "native_only")
    assert manifest.total_accepted == 1


@pytest.mark.parametrize("options", [{"classes": ["none"]}, {"min_instances": 1, "max_instances": 1}])
def test_impossible_comparison_rejected_before_rendering(tmp_path, monkeypatch, options):
    def must_not_run(*args, **kwargs):
        raise AssertionError("Impossible comparison reached the renderer")
    monkeypatch.setattr(DefectGenerator, "generate_scene", must_not_run)
    with pytest.raises(ValueError, match="Comparison requires"):
        BenchmarkOrchestrator(make_storage(tmp_path)).generate_run(
            GenerationSpec(task_types=["comparison"], count=1, defect_options=options))


def test_png_write_corruption_prevents_a_completed_run(tmp_path, monkeypatch):
    write = cv2.imwrite
    def corrupt(path, pixels):
        changed = pixels.copy()
        changed[0, 0] = 255 - changed[0, 0]
        return write(path, changed)
    monkeypatch.setattr(cv2, "imwrite", corrupt)
    storage = make_storage(tmp_path)
    with pytest.raises(OSError, match="PNG pixel verification failed"):
        BenchmarkOrchestrator(storage).generate_run(GenerationSpec(task_types=["counting"], count=1))
    assert storage.list_runs() == []


@pytest.mark.parametrize("format", ["jsonl", "parquet"])
def test_public_export_excludes_rejected_tasks_and_their_images(tmp_path, format):
    storage = make_storage(tmp_path)
    orchestrator = BenchmarkOrchestrator(storage)
    validate = orchestrator.validator.validate_task_and_answer
    def reject_first(scene, task, key):
        accepted, report = validate(scene, task, key)
        if task["task_id"].endswith("0001"):
            accepted = False
            report["checks"]["review_rejection"] = {"status": "failed", "detail": "Rejected fixture"}
        return accepted, report
    orchestrator.validator.validate_task_and_answer = reject_first
    manifest = orchestrator.generate_run(GenerationSpec(task_types=["counting"], difficulty_levels=[1], count=2), "export_audit")
    assert manifest.total_accepted == manifest.total_rejected == 1
    run_dir = storage.get_run_dir(manifest.run_id)
    with zipfile.ZipFile(io.BytesIO(DatasetExporter.create_export_zip(run_dir, output_format=format))) as bundle:
        if format == "jsonl":
            tasks = [json.loads(line) for line in bundle.read("tasks.jsonl").splitlines()]
        else:
            tasks = pd.read_parquet(io.BytesIO(bundle.read("tasks.parquet"))).to_dict("records")
        assert len(tasks) == 1 and tasks[0]["validation_status"] == "accepted"
        if format == "jsonl":
            validations = [json.loads(line) for line in bundle.read("validation.jsonl").splitlines()]
        else:
            validations = pd.read_parquet(io.BytesIO(bundle.read("validation.parquet"))).to_dict("records")
        assert {record["task_id"] for record in validations} == {tasks[0]["task_id"]}
        manifest_data = json.loads(bundle.read("manifest.json"))
        assert manifest_data["export_scope"] == "accepted_tasks" and manifest_data["exported_tasks"] == 1
        assert manifest_data["total_generated"] == 2 and manifest_data["total_rejected"] == 1
        assert not {"answer_key", "private_dir", "answer_key_parquet"} & set(manifest_data["artifacts"])
        assert "defect_options" not in manifest_data["config"] and "class_distribution" not in manifest_data
        assert {name for name in bundle.namelist() if name.startswith("images/")} == {tasks[0]["image_path"]}
        assert not any(name.startswith("private/") or name.startswith("answer_key") for name in bundle.namelist())
    with zipfile.ZipFile(io.BytesIO(DatasetExporter.create_export_zip(run_dir, include_answer_key=True))) as bundle:
        assert len(bundle.read("tasks.jsonl").splitlines()) == 2
        assert "answer_key.jsonl" in bundle.namelist()
        assert any(name.startswith("private/scenes/") for name in bundle.namelist())


def test_api_generation_reviewer_export_and_mock_evaluation(tmp_path, monkeypatch):
    storage = make_storage(tmp_path)
    monkeypatch.setattr(runs, "storage", storage)
    monkeypatch.setattr(runs, "orchestrator", BenchmarkOrchestrator(storage))
    monkeypatch.setattr(evaluations, "storage", storage)
    client = TestClient(app)
    response = client.post("/api/v1/runs", json={
        "family": "manufacturing_defects", "count": 5, "seed": 42, "difficulty_levels": [1],
        "defect_options": {"classes": ["scratch", "dent"], "min_instances": 2, "max_instances": 2},
    })
    assert response.status_code == 200, response.text
    run_id = response.json()["run_id"]
    assert "defect_options" not in response.json()["manifest"]["config"]
    assert "class_distribution" not in response.json()["manifest"]
    for record in (client.get(f"/api/v1/runs/{run_id}").json(), client.get("/api/v1/runs").json()[0]):
        assert "defect_options" not in record["config"]
        assert not {"answer_key", "private_dir"} & set(record["artifacts"])
    tasks = client.get(f"/api/v1/runs/{run_id}/tasks").json()
    assert len(tasks) == 5 and {t["task_type"] for t in tasks} == {"identification", "counting", "spatial", "comparison", "region"}
    accepted = [task for task in tasks if task["validation_status"] == "accepted"]
    assert accepted
    task_id = accepted[0]["task_id"]
    path = f"/api/v1/runs/{run_id}/tasks/{task_id}"
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-Reviewer-Key": "wrong"}).status_code == 403
    public = client.get(path + "/public").json()
    assert public["reviewer_answer_key"] is None and "scene_annotation" not in public
    headers = {"X-Reviewer-Key": settings.reviewer_api_key}
    review = client.get(path, headers=headers)
    assert review.status_code == 200 and review.json()["reviewer_answer_key"]
    mask_path = f"/api/v1/runs/{run_id}/review/{task_id}/mask"
    assert client.get(mask_path).status_code == 401
    mask_response = client.get(mask_path, headers=headers)
    assert mask_response.status_code == 200
    assert Image.open(io.BytesIO(mask_response.content)).size == (512, 512)
    assert client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=true").status_code == 403
    assert client.get(f"/api/v1/runs/{run_id}/export").status_code == 200
    assert client.post(f"/api/v1/runs/{run_id}/evaluations", json={"provider": "openrouter", "model_id": "unused"}).status_code == 403
    evaluation = client.post(f"/api/v1/runs/{run_id}/evaluations", json={"provider": "mock"})
    assert evaluation.status_code == 200, evaluation.text
    summary = evaluation.json()["summary"]
    assert summary["is_mock"] is True
    assert summary["evaluated_tasks"] == summary["successful_requests"] == len(accepted)
    assert summary["failed_requests"] == 0


@pytest.mark.parametrize("option,value", [("noise", "unknown"), ("blur", "unknown"),
                                         ("lighting", "direct"), ("surface", "unknown")])
def test_api_rejects_unimplemented_render_controls(option, value):
    response = TestClient(app).post("/api/v1/runs", json={"defect_options": {option: value}})
    assert response.status_code == 422
