"""Reproduce the CPU benchmark, persisted demo, secure exports and mock evaluation."""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
import time
import tracemalloc

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.benchmark.defects.generation import DefectGenerator
from packages.benchmark.defects.questions import DefectQuestionFactory
from packages.benchmark.defects.surfaces import SurfaceType
from packages.benchmark.defects.validation import IndependentDefectValidator
from packages.benchmark.evaluator import MockVisionProvider, MultimodalEvaluator
from packages.benchmark.exporter import DatasetExporter
from packages.benchmark.orchestrator import BenchmarkOrchestrator
from packages.benchmark.schemas import GenerationSpec, TaskRecord
from packages.benchmark.storage import BenchmarkStorage


def verify(output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    samples = output_dir / "class_samples"
    samples.mkdir(exist_ok=True)
    validator = IndependentDefectValidator()
    timings = []
    tracemalloc.start()
    for material in SurfaceType:
        for kind in ("scratch", "crack", "dent", "pitting", "stain"):
            for seed in range(5):
                start = time.perf_counter()
                scene = DefectGenerator(256, 256, seed).generate_scene("benchmark", material, [kind], 2, 2)
                accepted, checks = validator.validate_scene(scene)
                assert accepted, checks
                assert scene.defect_count == 2
                timings.append((time.perf_counter() - start) * 1000)
                if material == SurfaceType.BRUSHED_STEEL and seed == 0:
                    Image.fromarray(scene.rgb_image).save(samples / f"{kind}.png")
                    Image.fromarray(scene.binary_mask).save(samples / f"{kind}_mask.png")
                    Image.fromarray(scene.instance_mask).save(samples / f"{kind}_instances.png")
                    Image.fromarray(scene.clean_substrate).save(samples / f"{kind}_substrate.png")
                    annotation = scene.to_restricted_record()
                    annotation.update({"image_path": f"{kind}.png", "mask_path": f"{kind}_mask.png",
                                       "instance_mask_path": f"{kind}_instances.png",
                                       "clean_substrate_path": f"{kind}_substrate.png",
                                       "hash_encoding": "raw_uint8_pixels"})
                    (samples / f"{kind}_annotation.json").write_text(
                        json.dumps(annotation, indent=2), encoding="utf-8")
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    categories = ("identification", "counting", "spatial", "comparison", "region")
    question_rejections = Counter()
    question_accepted = 0
    question_start = time.perf_counter()
    for seed in range(4):
        scene = DefectGenerator(512, 512, seed).generate_scene("question_benchmark", min_instances=3, max_instances=3)
        for category in categories:
            for level in range(1, 6):
                task, key, image = DefectQuestionFactory().generate_task(scene, category, level)
                assert np.array_equal(image[scene.binary_mask > 0], scene.rgb_image[scene.binary_mask > 0])
                accepted, report = validator.validate_task_and_answer(scene, task, key)
                question_accepted += accepted
                if not accepted:
                    question_rejections.update(name for name, check in report["checks"].items()
                                               if isinstance(check, dict) and check["status"] == "failed")
    question_seconds = time.perf_counter() - question_start

    storage = BenchmarkStorage(db_path=output_dir / "benchmark.db", data_dir=output_dir)
    spec = GenerationSpec(count=25, task_types=list(categories), difficulty_levels=[1, 2, 3, 4, 5],
                          seed=42, output_format="parquet", defect_options={"min_instances": 2, "max_instances": 2})
    start = time.perf_counter()
    manifest = BenchmarkOrchestrator(storage).generate_run(spec, "member2_demo")
    run_dir = storage.get_run_dir(manifest.run_id)
    tasks = storage.get_tasks(manifest.run_id, limit=100)
    assert manifest.total_generated == 25 and manifest.images_generated == 5
    assert len({(t["task_type"], t["difficulty"]) for t in tasks}) == 25
    for format in ("jsonl", "parquet"):
        public = DatasetExporter.create_export_zip(run_dir, output_format=format)
        assert not DatasetExporter.verify_export_bundle(public)["has_answer_key"]
        (output_dir / f"public_dataset_{format}.zip").write_bytes(public)
    (output_dir / "reviewer_dataset.zip").write_bytes(DatasetExporter.create_export_zip(run_dir, include_answer_key=True))
    accepted_tasks = [TaskRecord(**task) for task in tasks if task["validation_status"] == "accepted"]
    assert accepted_tasks
    evaluation, predictions = asyncio.run(MultimodalEvaluator(MockVisionProvider()).evaluate_batch(
        "member2_mock", manifest.run_id, accepted_tasks, storage.get_answer_key_map(manifest.run_id), run_dir))
    assert evaluation.is_mock and evaluation.failed_requests == 0
    storage.save_evaluation(evaluation, predictions)
    (output_dir / "mock_evaluation.json").write_text(json.dumps({
        "mode": "SIMULATED", "summary": evaluation.model_dump(),
        "predictions": [prediction.model_dump() for prediction in predictions],
    }, indent=2), encoding="utf-8")
    summary = {
        "generation_validation": {"scenes": len(timings), "mean_ms": round(float(np.mean(timings)), 2),
                                  "p95_ms": round(float(np.percentile(timings, 95)), 2),
                                  "python_traced_peak_mib": round(peak / 1024 ** 2, 2)},
        "question_validation": {"tasks": 100, "accepted": question_accepted,
                                "rejected": 100 - question_accepted,
                                "rejection_checks": dict(question_rejections),
                                "seconds": round(question_seconds, 4)},
        "demo": {"run_id": manifest.run_id, "images": manifest.images_generated,
                 "tasks": manifest.total_generated, "accepted": manifest.total_accepted,
                 "rejected": manifest.total_rejected, "seconds": round(time.perf_counter() - start, 4)},
        "evaluation": {"mode": "SIMULATED", "successful_requests": evaluation.successful_requests,
                       "live_models": "NOT RUN - no paid API calls authorized"},
    }
    (output_dir / "benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/runs/member2_verification"))
    print(json.dumps(verify(parser.parse_args().output_dir.resolve()), indent=2))
