"""Adapter unit contracts and approved real-generator integration checks."""

import hashlib
import sys

import numpy as np
import pytest

from packages.benchmark.adapters import autodefect_adapter
from packages.benchmark.adapters.industrialdefect_adapter import IndustrialDefectAdapter
from packages.benchmark.defects.annotations import DefectScene
from packages.benchmark.defects.questions import DefectQuestionFactory
from packages.benchmark.defects.validation import IndependentDefectValidator
from packages.benchmark.schemas import AnswerKeyRecord, DefectOptions, TaskRecord


def test_autodefect_forwards_canonical_options(monkeypatch):
    calls = {}
    rgb = np.zeros((64, 80, 3), dtype=np.uint8)
    mask = np.zeros((64, 80), dtype=np.uint8)
    expected = DefectScene("fixture", rgb, rgb.copy(), mask, mask.copy(), [], "ceramic_tile", 7)

    class Generator:
        def __init__(self, width, height, seed):
            calls["constructor"] = (width, height, seed)

        def generate_scene(self, **kwargs):
            calls["options"] = kwargs
            return expected

    monkeypatch.setattr(autodefect_adapter, "DefectGenerator", Generator)
    result = autodefect_adapter.AutoDefectAdapter(80, 64).generate_scene(
        "fixture", 7, surface="ceramic_tile", classes=["none"],
        min_instances=0, max_instances=0, lighting="dim", noise_level=0,
    )
    assert result is expected
    assert calls == {
        "constructor": (80, 64, 7),
        "options": {
            "image_id": "fixture", "surface_type": "ceramic_tile",
            "defect_classes": ["none"], "min_instances": 0,
            "max_instances": 0, "lighting": "dim", "noise_level": 0,
        },
    }


def test_autodefect_preserves_generation_error(monkeypatch):
    class Generator:
        def __init__(self, *args):
            pass

        def generate_scene(self, **kwargs):
            raise ValueError("Unsupported defect class")

    monkeypatch.setattr(autodefect_adapter, "DefectGenerator", Generator)
    with pytest.raises(ValueError, match="Unsupported defect class"):
        autodefect_adapter.AutoDefectAdapter().generate_scene("bad", 0, classes=["unknown"])


@pytest.mark.parametrize("method", ["cutpaste", "cutpaste_scar", "texture_perturbation"])
@pytest.mark.parametrize("value", [0, 140, 255])
def test_anomaly_mask_is_exact_and_input_is_unchanged(method, value):
    base = np.full((128, 192, 3), value, dtype=np.uint8)
    before = base.copy()
    output, mask, metadata = IndustrialDefectAdapter(192, 128).generate_anomaly_mask(base, method, 42)

    assert np.array_equal(base, before)
    assert output.shape == base.shape and output.dtype == np.uint8
    assert mask.shape == base.shape[:2] and mask.dtype == np.uint8
    assert set(np.unique(mask)) == {0, 255}
    changed = np.any(output != base, axis=2)
    assert np.array_equal(mask > 0, changed)
    assert metadata["area_px"] == int(changed.sum()) > 0
    ys, xs = np.nonzero(changed)
    assert metadata["patch_bbox_xywh"] == [
        int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1),
    ]
    assert metadata["status"] == "synthesized"
    assert metadata["implementation"] == "visiproof_numpy"
    assert not {"class", "class_name", "semantic_class", "defect_class", "instances", "reference_answer"} & set(metadata)


@pytest.mark.parametrize("method", ["cutpaste", "cutpaste_scar", "texture_perturbation"])
def test_anomaly_reproducibility_and_optional_dependencies(monkeypatch, method):
    monkeypatch.setitem(sys.modules, "torch", None)
    monkeypatch.setitem(sys.modules, "IndustrialDefectLib", None)
    adapter = IndustrialDefectAdapter(64, 64)
    base = np.arange(64 * 64 * 3, dtype=np.uint8).reshape(64, 64, 3)
    state_before = np.random.get_state()
    first = adapter.generate_anomaly_mask(base, method, 7)
    second = adapter.generate_anomaly_mask(base, method, 7)
    other = adapter.generate_anomaly_mask(base, method, 8)
    state_after = np.random.get_state()
    assert adapter.is_available
    assert np.array_equal(first[0], second[0])
    assert np.array_equal(first[1], second[1])
    assert first[2] == second[2]
    assert not np.array_equal(first[0], other[0])
    assert state_before[0] == state_after[0]
    assert np.array_equal(state_before[1], state_after[1])
    assert state_before[2:] == state_after[2:]


@pytest.mark.parametrize("width,height", [(0, 64), (64, 2049), (63, 64), (64.0, 64), (True, 64)])
def test_anomaly_adapter_rejects_invalid_dimensions(width, height):
    with pytest.raises(ValueError, match="integer between"):
        IndustrialDefectAdapter(width, height)


@pytest.mark.parametrize("base", [
    None,
    np.zeros((64, 64, 3), dtype=np.float32),
    np.zeros((64, 64), dtype=np.uint8),
    np.zeros((64, 64, 4), dtype=np.uint8),
    np.zeros((65, 64, 3), dtype=np.uint8),
])
def test_anomaly_adapter_rejects_invalid_images(base):
    with pytest.raises(ValueError, match="base_image"):
        IndustrialDefectAdapter(64, 64).generate_anomaly_mask(base)


@pytest.mark.parametrize("method", ["unknown", "scratch", "dent", None, []])
def test_anomaly_adapter_rejects_unknown_or_semantic_methods(method):
    with pytest.raises(ValueError, match="Unsupported anomaly method"):
        IndustrialDefectAdapter(64, 64).generate_anomaly_mask(np.zeros((64, 64, 3), dtype=np.uint8), method)


@pytest.mark.parametrize("seed", [-1, 1.5, True, None])
def test_anomaly_adapter_rejects_invalid_seeds(seed):
    with pytest.raises(ValueError, match="seed"):
        IndustrialDefectAdapter(64, 64).generate_anomaly_mask(np.zeros((64, 64, 3), dtype=np.uint8), seed=seed)


@pytest.mark.parametrize("surface", ["brushed_steel", "milled_aluminum", "ceramic_tile", "galvanized_steel"])
@pytest.mark.parametrize("kind", ["scratch", "crack", "dent", "pitting", "stain", "none"])
def test_real_autodefect_scene_contract_and_replay(monkeypatch, surface, kind):
    monkeypatch.setitem(sys.modules, "torch", None)
    monkeypatch.setitem(sys.modules, "autodefect", None)
    options = DefectOptions(surface=surface, classes=[kind], resolution=[128, 96], min_instances=1, max_instances=1)
    adapter = autodefect_adapter.AutoDefectAdapter(*options.resolution)
    args = dict(image_id="real_adapter", seed=11, surface=options.surface,
                classes=options.classes, min_instances=options.min_instances,
                max_instances=options.max_instances)
    scene = adapter.generate_scene(**args)
    replay = adapter.generate_scene(**args)

    assert isinstance(scene, DefectScene)
    assert scene.rgb_image.shape == scene.clean_substrate.shape == (96, 128, 3)
    assert scene.rgb_image.dtype == scene.clean_substrate.dtype == np.uint8
    assert scene.binary_mask.shape == scene.instance_mask.shape == (96, 128)
    assert scene.binary_mask.dtype == scene.instance_mask.dtype == np.uint8
    assert np.array_equal(scene.binary_mask > 0, scene.instance_mask > 0)
    assert np.array_equal(scene.rgb_image, replay.rgb_image)
    assert np.array_equal(scene.instance_mask, replay.instance_mask)
    assert scene.to_restricted_record() == replay.to_restricted_record()
    assert scene.image_sha256 == hashlib.sha256(scene.rgb_image.tobytes()).hexdigest()
    assert scene.mask_sha256 == hashlib.sha256(scene.binary_mask.tobytes()).hexdigest()
    assert scene.surface_type == surface and scene.seed == 11

    if kind == "none":
        assert scene.instances == [] and not scene.binary_mask.any()
        assert np.array_equal(scene.rgb_image, scene.clean_substrate)
    else:
        assert scene.defect_count == 1
        instance = scene.instances[0]
        assert type(instance).model_validate(instance.model_dump()) == instance
        assert instance.class_name == kind
        ys, xs = np.where(scene.instance_mask == instance.mask_value)
        assert instance.area_px == len(xs) > 15
        assert instance.bbox_xywh == [int(xs.min()), int(ys.min()), int(np.ptp(xs) + 1), int(np.ptp(ys) + 1)]
        assert np.allclose(instance.centroid_xy, [xs.mean(), ys.mean()])
        assert set(np.unique(scene.binary_mask)) == {0, 255}
    accepted, checks = IndependentDefectValidator().validate_scene(scene)
    assert accepted, checks


@pytest.mark.parametrize("options", [
    {"classes": ["unknown"]}, {"classes": ["none", "scratch"]},
    {"surface": "unknown"}, {"min_instances": 3, "max_instances": 2},
    {"lighting": "unknown"}, {"noise_level": float("nan")},
    {"seed": -1}, {"image_id": "../escape"},
])
def test_real_autodefect_rejects_invalid_requests(options):
    request = {"image_id": "bad_adapter", "seed": 7}
    request.update(options)
    with pytest.raises(ValueError):
        autodefect_adapter.AutoDefectAdapter(128, 96).generate_scene(**request)


def test_real_autodefect_propagates_dimension_error():
    with pytest.raises(ValueError, match="dimensions"):
        autodefect_adapter.AutoDefectAdapter(4096, 96).generate_scene("oversized", 7)


@pytest.mark.parametrize("category,answers", [
    ("counting", ["2", "1", "1", "1", "0"]),
    ("identification", ["dent", "dent", "scratch", "scratch", "scratch"]),
    ("spatial", ["bottom-right", "lower half", "bottom-right", "bottom-right", "top-left"]),
    ("comparison", ["Defect A", "Defect B", "Defect B", "no", "Defect B"]),
    ("region", ["yes", "1", "0", "no", "0"]),
])
@pytest.mark.parametrize("level", range(1, 6))
def test_real_adapter_questions_and_independent_validation(category, answers, level):
    # Seed 0: dent A (901 px, center 154,130), scratch B (237 px, 47,36).
    # Zone 1 is [16,16,112,224], so only B is inside and in the upper half.
    scene = autodefect_adapter.AutoDefectAdapter(256, 256).generate_scene(
        "adapter_joint", 0, classes=["scratch", "dent"], min_instances=2, max_instances=2,
    )
    assert [(i.class_name, i.area_px, i.centroid_xy) for i in scene.instances] == [
        ("dent", 901, [154.0, 130.0]), ("scratch", 237, [47.0, 36.0]),
    ]
    before = scene.rgb_image.copy()
    task, key, challenge = DefectQuestionFactory(0).generate_task(
        scene, category, level, task_id=f"joint_{category}_{level}", run_id="adapter_run",
    )
    TaskRecord.model_validate(task)
    AnswerKeyRecord.model_validate(key)
    assert key["reference_answer"] == answers[level - 1]
    assert task["evidence_refs"] == []
    assert not {"reference_answer", "oracle_inputs", "instances", "mask_path"} & set(task)
    assert challenge.shape == scene.rgb_image.shape
    assert np.array_equal(before, scene.rgb_image)
    accepted, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert accepted, report
    assert report["checks"]["answer_recomputation"]["status"] == "passed"
    key["reference_answer"] = "tampered"
    accepted, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert not accepted
    assert report["checks"]["answer_recomputation"]["status"] == "failed"
