"""
Tests for VisiProof AI Manufacturing Surface Quality Inspection Benchmark.
Tracks Member 2 (Computer Vision) acceptance tests and Member 1 (Core Platform) contracts.
"""

import json
from pathlib import Path
import numpy as np
import pytest
from fastapi.testclient import TestClient

from packages.benchmark.adapters.industrialdefect_adapter import IndustrialDefectAdapter
from packages.benchmark.defects.annotations import DefectInstance, DefectScene
from packages.benchmark.defects.generation import DefectGenerator, DefectType
from packages.benchmark.defects.questions import DefectQuestionFactory, QuestionCategory
from packages.benchmark.defects.surfaces import SurfaceType, generate_surface_texture
from packages.benchmark.defects.validation import IndependentDefectValidator
from packages.benchmark.orchestrator import BenchmarkOrchestrator
from packages.benchmark.schemas import DefectOptions, GenerationSpec
from packages.benchmark.storage import BenchmarkStorage
from services.api.config import settings
from services.api.main import app


@pytest.fixture
def test_client():
    return TestClient(app)


# ==============================================================================
# MEMBER 1 (CORE PLATFORM) INTEGRATION & SECURITY TESTS
# ==============================================================================

def test_manufacturing_defects_orchestrator_reports_pending_cv(tmp_path):
    """Verify that requesting manufacturing_defects explicitly reports pending Member 2 CV implementation."""
    storage = BenchmarkStorage(db_path=tmp_path / "test.db", data_dir=tmp_path)
    orchestrator = BenchmarkOrchestrator(storage=storage)
    spec = GenerationSpec(
        family="manufacturing_defects",
        task_types=["identification"],
        difficulty_levels=[1],
        count=1,
        seed=42,
    )
    with pytest.raises(NotImplementedError) as exc_info:
        orchestrator.generate_run(spec)
    assert "Computer Vision module pending Member 2 implementation" in str(exc_info.value)


def test_manufacturing_defects_api_returns_503_service_unavailable(test_client):
    """Verify API returns HTTP 503 when manufacturing_defects is requested while CV is pending."""
    spec = {
        "family": "manufacturing_defects",
        "task_types": ["identification"],
        "difficulty_levels": [1],
        "count": 1,
        "seed": 42,
    }
    resp = test_client.post("/api/v1/runs", json=spec)
    assert resp.status_code == 503
    assert "Service Unavailable" in resp.json()["detail"]
    assert "Member 2" in resp.json()["detail"]


def test_reviewer_mask_endpoint_security(test_client):
    """Verify /review/{task_id}/mask requires valid reviewer key."""
    # 1. Unauthenticated request -> 401 or 403
    resp = test_client.get("/api/v1/runs/test_run/review/test_task/mask")
    assert resp.status_code in [401, 403]

    # 2. Invalid key -> 403
    resp = test_client.get(
        "/api/v1/runs/test_run/review/test_task/mask",
        headers={"X-Reviewer-Key": "wrong_key_123"}
    )
    assert resp.status_code == 403


# ==============================================================================
# MEMBER 2 (COMPUTER VISION & BENCHMARK) ACCEPTANCE TESTS — PENDING IMPLEMENTATION
# ==============================================================================

@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Surface texture generation")
def test_surface_texture_generation():
    """Verify procedural surface textures generate valid (H, W, 3) uint8 RGB arrays."""
    for surf in [SurfaceType.BRUSHED_STEEL, SurfaceType.MILLED_ALUMINUM, SurfaceType.CERAMIC_TILE, SurfaceType.GALVANIZED_STEEL]:
        img = generate_surface_texture(surface_type=surf, width=256, height=256, seed=42)
        assert img.shape == (256, 256, 3)
        assert img.dtype == np.uint8
        assert np.mean(img) > 50.0  # Not black
        assert np.mean(img) < 250.0  # Not washed out


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Defect classes generation")
def test_defect_classes_generation():
    """Verify each supported defect class generates valid instance annotations and masks."""
    classes = ["scratch", "crack", "dent", "pitting", "stain", "none"]
    gen = DefectGenerator(width=256, height=256, seed=101)

    for c in classes:
        scene = gen.generate_scene(
            image_id=f"test_{c}",
            defect_classes=[c],
            min_instances=1,
            max_instances=1,
        )
        assert scene.rgb_image.shape == (256, 256, 3)
        assert scene.binary_mask.shape == (256, 256)

        if c == "none":
            assert scene.defect_count == 0
            assert np.sum(scene.binary_mask) == 0
        else:
            assert scene.defect_count >= 1
            inst = scene.instances[0]
            assert inst.class_name == c
            assert inst.area_px > 10
            assert inst.bbox_xywh[2] > 0 and inst.bbox_xywh[3] > 0
            assert inst.quadrant in ["top-left", "top-right", "bottom-left", "bottom-right"]


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: 3D dent physics rendering")
def test_dent_3d_physics_rendering():
    """Verify physical 3D indentation rendering with specular highlights and shadow depression."""
    gen = DefectGenerator(width=256, height=256, seed=77)
    scene = gen.generate_scene(image_id="test_dent", defect_classes=["dent"], min_instances=1, max_instances=1)
    assert scene.defect_count == 1
    inst = scene.instances[0]
    assert inst.class_name == "dent"

    diff = np.abs(scene.rgb_image.astype(np.float32) - scene.clean_substrate.astype(np.float32))
    assert np.max(diff) > 25.0


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: PRNG seed reproducibility")
def test_seed_reproducibility():
    """Ensure identical seed produces 100% bitwise identical image, mask, and annotations."""
    gen1 = DefectGenerator(width=256, height=256, seed=42)
    s1 = gen1.generate_scene(image_id="s1", defect_classes=["scratch", "dent"])

    gen2 = DefectGenerator(width=256, height=256, seed=42)
    s2 = gen2.generate_scene(image_id="s2", defect_classes=["scratch", "dent"])

    assert np.array_equal(s1.rgb_image, s2.rgb_image)
    assert np.array_equal(s1.binary_mask, s2.binary_mask)
    assert s1.image_sha256 == s2.image_sha256
    assert s1.mask_sha256 == s2.mask_sha256
    assert s1.defect_count == s2.defect_count


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Question categories L1-L5")
def test_five_question_categories():
    """Verify all 5 question categories produce valid tasks and oracle answers."""
    gen = DefectGenerator(width=256, height=256, seed=99)
    scene = gen.generate_scene(image_id="q_scene", defect_classes=["scratch", "crack"], min_instances=2, max_instances=2)
    q_factory = DefectQuestionFactory(seed=99)

    for cat in [QuestionCategory.IDENTIFICATION, QuestionCategory.COUNTING, QuestionCategory.SPATIAL, QuestionCategory.COMPARISON, QuestionCategory.REGION]:
        task, key, challenge_img = q_factory.generate_task(scene, category=cat, difficulty=2, task_id=f"t_{cat.value}")
        assert task["task_type"] == cat.value
        assert "question" in task and len(task["question"]) > 5
        assert "reference_answer" in key and len(key["reference_answer"]) > 0
        assert challenge_img.shape == (256, 256, 3)


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Independent validation positive")
def test_independent_validation_positive():
    """Verify valid scene and questions pass independent validator checks."""
    gen = DefectGenerator(width=256, height=256, seed=55)
    scene = gen.generate_scene(image_id="val_scene", defect_classes=["scratch"], min_instances=1, max_instances=1)
    q_factory = DefectQuestionFactory(seed=55)
    validator = IndependentDefectValidator()

    task, key, _ = q_factory.generate_task(scene, category=QuestionCategory.COUNTING, task_id="t_val")
    is_valid, report = validator.validate_task_and_answer(scene, task, key)
    assert is_valid is True
    assert report["status"] == "passed"
    assert report["checks"]["component_count_match"]["status"] == "passed"
    assert report["checks"]["answer_recomputation"]["status"] == "passed"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Independent validation tampered answer check")
def test_independent_validation_negative_tampered_answer():
    """Negative test: Tampered reference answer (count + 1) is rejected by validator."""
    gen = DefectGenerator(width=256, height=256, seed=55)
    scene = gen.generate_scene(image_id="val_scene", defect_classes=["scratch"], min_instances=1, max_instances=1)
    q_factory = DefectQuestionFactory(seed=55)
    validator = IndependentDefectValidator()

    task, key, _ = q_factory.generate_task(scene, category=QuestionCategory.COUNTING, task_id="t_val")
    key["reference_answer"] = "99"

    is_valid, report = validator.validate_task_and_answer(scene, task, key)
    assert is_valid is False
    assert report["status"] == "rejected"
    assert report["checks"]["answer_recomputation"]["status"] == "failed"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Independent validation corrupted mask check")
def test_independent_validation_negative_corrupted_mask():
    """Negative test: Zeroed-out mask fails component count verification."""
    gen = DefectGenerator(width=256, height=256, seed=55)
    scene = gen.generate_scene(image_id="val_scene", defect_classes=["scratch"], min_instances=1, max_instances=1)
    scene.binary_mask = np.zeros_like(scene.binary_mask)

    validator = IndependentDefectValidator()
    is_valid, checks = validator.validate_scene(scene)
    assert is_valid is False
    assert checks["component_count_match"]["status"] == "failed"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Full manufacturing defects generation run")
def test_orchestrator_manufacturing_defects_run(tmp_path):
    """Test full orchestrator generation run for manufacturing_defects."""
    db_file = tmp_path / "test.db"
    storage = BenchmarkStorage(db_path=db_file, data_dir=tmp_path)
    orchestrator = BenchmarkOrchestrator(storage)

    spec = GenerationSpec(
        family="manufacturing_defects",
        task_types=["identification", "counting", "spatial"],
        difficulty_levels=[1, 2, 3],
        count=6,
        seed=42,
    )

    manifest = orchestrator.generate_run(spec)
    assert manifest.total_generated == 6
    assert manifest.total_accepted >= 1
    assert "manufacturing_defects" in manifest.family_distribution


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Tampered comparison answer check")
def test_independent_validation_negative_tampered_comparison_answer():
    """Negative test: Inverted comparison answer (Defect A vs B) is rejected by validator."""
    gen = DefectGenerator(width=256, height=256, seed=42)
    scene = gen.generate_scene(image_id="comp_scene", defect_classes=["scratch", "dent"], min_instances=2, max_instances=2)
    q_factory = DefectQuestionFactory(seed=42)
    validator = IndependentDefectValidator()

    task, key, _ = q_factory.generate_task(scene, category=QuestionCategory.COMPARISON, task_id="t_comp")
    real_winner = key["reference_answer"]
    key["reference_answer"] = "Defect B" if real_winner == "Defect A" else "Defect A"

    is_valid, report = validator.validate_task_and_answer(scene, task, key)
    assert is_valid is False
    assert report["status"] == "rejected"
    assert report["checks"]["answer_recomputation"]["status"] == "failed"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Tampered bbox check")
def test_independent_validation_negative_tampered_bbox():
    """Negative test: Falsified bounding box annotation fails independent geometry check."""
    gen = DefectGenerator(width=256, height=256, seed=42)
    scene = gen.generate_scene(image_id="bbox_scene", defect_classes=["scratch"], min_instances=1, max_instances=1)
    validator = IndependentDefectValidator()

    scene.instances[0].bbox_xywh = [0, 0, 10, 10]

    is_valid, checks = validator.validate_scene(scene)
    assert is_valid is False
    assert any(inst.get("status") == "failed" and "Bbox" in inst.get("reason", "") for inst in checks["instances"])


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Corrupted area check")
def test_independent_validation_negative_corrupted_area():
    """Negative test: Falsified instance area px fails independent mask count check."""
    gen = DefectGenerator(width=256, height=256, seed=42)
    scene = gen.generate_scene(image_id="area_scene", defect_classes=["scratch"], min_instances=1, max_instances=1)
    validator = IndependentDefectValidator()

    scene.instances[0].area_px = 99999

    is_valid, checks = validator.validate_scene(scene)
    assert is_valid is False
    assert any(inst.get("status") == "failed" and "Area mismatch" in inst.get("reason", "") for inst in checks["instances"])


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Single defect comparison precondition check")
def test_independent_validation_negative_single_defect_comparison():
    """Negative test: Comparison task on a single-defect scene violates precondition and is rejected."""
    gen = DefectGenerator(width=256, height=256, seed=12)
    scene = gen.generate_scene(image_id="single_scene", defect_classes=["scratch"], min_instances=1, max_instances=1)
    q_factory = DefectQuestionFactory(seed=12)
    validator = IndependentDefectValidator()

    task, key, _ = q_factory.generate_task(scene, category=QuestionCategory.COMPARISON, task_id="t_single_comp")
    is_valid, report = validator.validate_task_and_answer(scene, task, key)
    assert is_valid is False
    assert report["status"] == "rejected"
    assert report["checks"]["comparison_precondition"]["status"] == "failed"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Comparison tie margin check")
def test_independent_validation_negative_tie_comparison():
    """Negative test: Ambiguous tie (<5% area difference) is rejected by validator."""
    gen = DefectGenerator(width=256, height=256, seed=22)
    scene = gen.generate_scene(image_id="tie_scene", defect_classes=["dent", "dent"], min_instances=2, max_instances=2)
    validator = IndependentDefectValidator()

    inst_a = scene.instances[0]
    inst_b = scene.instances[1]
    scene.instance_mask[scene.instance_mask == inst_a.mask_value] = 0
    scene.instance_mask[scene.instance_mask == inst_b.mask_value] = 0

    scene.instance_mask[20:30, 20:30] = inst_a.mask_value
    inst_a.area_px = 100
    inst_a.bbox_xywh = [20, 20, 10, 10]
    inst_a.centroid_xy = [24.5, 24.5]

    scene.instance_mask[50:60, 50:60] = inst_b.mask_value
    scene.instance_mask[60, 50:52] = inst_b.mask_value
    inst_b.area_px = 102
    inst_b.bbox_xywh = [50, 50, 10, 11]
    inst_b.centroid_xy = [54.6, 54.6]

    task = {
        "task_id": "t_tie",
        "task_type": "comparison",
        "question": "Which marked defect has the larger surface area, Defect A or Defect B?",
    }
    key = {
        "task_id": "t_tie",
        "reference_answer": "Defect B",
        "oracle_inputs": {"area_diff_ratio": 0.019},
    }

    is_valid, report = validator.validate_task_and_answer(scene, task, key)
    assert is_valid is False
    assert report["checks"]["ambiguity_tie_check"]["status"] == "failed"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: L1 to L5 difficulty differentiation")
def test_difficulty_differentiation_l1_to_l5():
    """Verify that L1 to L5 produce distinct questions and cognitive complexity."""
    gen = DefectGenerator(width=256, height=256, seed=33)
    scene = gen.generate_scene(image_id="diff_scene", defect_classes=["scratch", "dent"], min_instances=2, max_instances=2)
    q_factory = DefectQuestionFactory(seed=33)

    questions_by_level = {}
    for level in [1, 2, 3, 4, 5]:
        task, key, _ = q_factory.generate_task(scene, category=QuestionCategory.COUNTING, difficulty=level, task_id=f"t_l{level}")
        questions_by_level[level] = task["question"]

    assert questions_by_level[3] != questions_by_level[1]
    assert questions_by_level[4] != questions_by_level[1]
    assert questions_by_level[5] != questions_by_level[3]


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: Resolution and blur controls")
def test_defect_generator_resolution_and_blur():
    """Verify resolution and blur controls are respected during synthesis."""
    gen = DefectGenerator(width=320, height=240, seed=77)
    scene = gen.generate_scene(image_id="res_blur_test", blur="gaussian", min_instances=1, max_instances=1)

    assert scene.rgb_image.shape == (240, 320, 3)
    assert scene.binary_mask.shape == (240, 320)
    assert scene.render_conditions["blur"] == "gaussian"


@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation: IndustrialDefectAdapter CutPaste synthesis")
def test_industrial_defect_adapter_cutpaste():
    """Verify IndustrialDefectAdapter produces real non-empty synthetic anomalies with CutPaste."""
    adapter = IndustrialDefectAdapter(width=256, height=256)
    base = np.full((256, 256, 3), 140, dtype=np.uint8)

    perturbed, mask, meta = adapter.generate_anomaly_mask(base, method="cutpaste", seed=42)

    assert perturbed.shape == (256, 256, 3)
    assert mask.shape == (256, 256)
    assert np.count_nonzero(mask) > 50
    assert meta["status"] == "synthesized"
    assert not np.array_equal(perturbed, base)
