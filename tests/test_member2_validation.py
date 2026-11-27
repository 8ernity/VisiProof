"""Scientific checks against hand-built scenes, independent of the renderer."""

import hashlib
import json

import numpy as np
import pytest

from packages.benchmark.defects.annotations import DefectInstance, DefectScene
from packages.benchmark.defects.questions import DefectQuestionFactory, QuestionCategory
from packages.benchmark.defects.validation import IndependentDefectValidator


def fixture_scene(clean=False):
    substrate = np.full((128, 128, 3), 170, dtype=np.uint8)
    rgb = substrate.copy()
    labels = np.zeros((128, 128), dtype=np.uint8)
    instances = []
    if not clean:
        for label, (x, y, w, h, name) in enumerate(
                [(20, 20, 20, 15, "scratch"), (85, 80, 25, 20, "dent")], 1):
            labels[y:y + h, x:x + w] = label
            rgb[y:y + h, x:x + w] = 70
            instances.append(DefectInstance(
                instance_id=f"def_{label}", class_name=name, bbox_xywh=[x, y, w, h],
                centroid_xy=[x + (w - 1) / 2, y + (h - 1) / 2], area_px=w * h,
                mask_value=label, quadrant="top-left" if label == 1 else "bottom-right"))
    return DefectScene("fixture", rgb, substrate, (labels > 0).astype(np.uint8) * 255,
                       labels, instances, "brushed_steel", 42, {"blur": "none"})


EXPECTED = {
    "counting": ["2", "1", "1", "1", "1"],
    "identification": ["scratch", "dent", "scratch", "scratch", "scratch"],
    "spatial": ["top-left", "upper half", "bottom-right", "top-left", "top-left"],
    "comparison": ["Defect B", "Defect A", "Defect A", "no", "Defect A"],
    "region": ["yes", "1", "1", "no", "1"],
}


@pytest.mark.parametrize("category", list(EXPECTED))
@pytest.mark.parametrize("level", range(1, 6))
def test_all_questions_match_hand_calculated_answers(category, level):
    scene = fixture_scene()
    before = scene.rgb_image.copy()
    task, key, challenge = DefectQuestionFactory().generate_task(scene, category, level)
    assert key["reference_answer"] == EXPECTED[category][level - 1]
    accepted, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert accepted, report
    assert report["checks"]["answer_recomputation"]["status"] == "passed"
    assert np.array_equal(before, scene.rgb_image)
    assert challenge.shape == scene.rgb_image.shape
    assert task["image_sha256"] == hashlib.sha256(challenge.tobytes()).hexdigest()
    assert task["evidence_refs"] == []
    assert not {"reference_answer", "oracle_inputs", "instances", "mask_path", "bbox_xywh"} & set(task)
    key["reference_answer"] = "wrong"
    accepted, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert not accepted
    assert report["checks"]["answer_recomputation"]["status"] == "failed"


@pytest.mark.parametrize("category", list(EXPECTED))
def test_difficulty_changes_query_semantics(category):
    specs = [DefectQuestionFactory().generate_task(fixture_scene(), category, level)[1]["oracle_inputs"]
             for level in range(1, 6)]
    assert len({json.dumps(spec, sort_keys=True) for spec in specs}) == 5


@pytest.mark.parametrize("category", list(EXPECTED))
def test_clean_controls(category):
    scene = fixture_scene(clean=True)
    assert IndependentDefectValidator().validate_scene(scene)[0]
    task, key, _ = DefectQuestionFactory().generate_task(scene, category)
    valid, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert valid is (category != "comparison"), report


@pytest.mark.parametrize("corruption", ["binary", "mask_shape", "rgb_dtype", "union", "label",
                                        "blank", "box", "area", "centroid", "quadrant", "class",
                                        "disconnected", "shifted_image", "hidden_change"])
def test_scene_tampering_is_rejected(corruption):
    scene = fixture_scene()
    if corruption == "binary":
        scene.binary_mask[20, 20] = 1
    elif corruption == "mask_shape":
        scene.instance_mask = scene.instance_mask[:-1]
    elif corruption == "rgb_dtype":
        scene.rgb_image = scene.rgb_image.astype(np.float32)
    elif corruption == "union":
        scene.binary_mask.fill(0)
    elif corruption == "label":
        scene.instance_mask[20:35, 20:40] = 3
    elif corruption == "blank":
        scene.rgb_image = scene.clean_substrate.copy()
    elif corruption == "box":
        scene.instances[0].bbox_xywh = [0, 0, 10, 10]
    elif corruption == "area":
        scene.instances[0].area_px += 1
    elif corruption == "centroid":
        scene.instances[0].centroid_xy = [float("nan"), 20]
    elif corruption == "quadrant":
        scene.instances[0].quadrant = "bottom-right"
    elif corruption == "class":
        scene.instances[0].class_name = "unknown"
    elif corruption == "disconnected":
        scene.instance_mask[50, 50] = 1
        scene.binary_mask[50, 50] = 255
    elif corruption == "shifted_image":
        scene.rgb_image = np.roll(scene.rgb_image, 15, axis=1)
    else:
        scene.rgb_image[110:115, 20:25] = 0
    valid, checks = IndependentDefectValidator().validate_scene(scene)
    assert not valid, checks


@pytest.mark.parametrize("mutation", ["region", "class", "operation", "question", "answer_type",
                                      "task_id", "options", "leak"])
def test_query_tampering_cannot_change_the_reference(mutation):
    scene = fixture_scene()
    task, key, _ = DefectQuestionFactory().generate_task(scene, "region", 3)
    if mutation == "region":
        key["oracle_inputs"]["region_box_xywh"] = [0, 0, 128, 128]
    elif mutation == "class":
        key["oracle_inputs"]["target_class"] = "dent"
    elif mutation == "operation":
        key["oracle_inputs"]["operation"] = "presence"
    elif mutation == "question":
        task["question"] = "How many defects?"
    elif mutation == "answer_type":
        key["answer_type"] = "label"
    elif mutation == "task_id":
        key["task_id"] = "other"
    elif mutation == "options":
        task["options"] = ["1"]
    else:
        task["reference_answer"] = key["reference_answer"]
    assert not IndependentDefectValidator().validate_task_and_answer(scene, task, key)[0]


def test_ambiguous_extrema_and_single_comparisons_rejected():
    scene = fixture_scene()
    scene.instance_mask[80:100, 85:110] = 0
    scene.instance_mask[80:95, 85:105] = 2
    for category, level in (("comparison", 1), ("identification", 2), ("spatial", 3)):
        task, key, _ = DefectQuestionFactory().generate_task(scene, category, level)
        valid, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
        assert not valid
        name = "ambiguity_tie_check" if category == "comparison" else "unique_extremum"
        assert report["checks"][name]["status"] == "failed"
    scene = fixture_scene()
    scene.instances = scene.instances[:1]
    scene.instance_mask[scene.instance_mask == 2] = 0
    task, key, _ = DefectQuestionFactory().generate_task(scene, "comparison")
    valid, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert not valid
    assert report["checks"]["comparison_precondition"]["status"] == "failed"


@pytest.mark.parametrize("level", [0, 6, True, 1.0, "1"])
def test_factory_rejects_invalid_difficulty(level):
    with pytest.raises(ValueError):
        DefectQuestionFactory().generate_task(fixture_scene(), "counting", level)


def test_malformed_inputs_fail_closed():
    validator = IndependentDefectValidator()
    assert not validator.validate_scene(None)[0]
    for task, key in ((None, None), ({"task_type": "unknown"}, {}), ({}, [])):
        assert not validator.validate_task_and_answer(fixture_scene(), task, key)[0]
    with pytest.raises(ValueError):
        DefectQuestionFactory().generate_task(fixture_scene(), "unknown")


def test_deterministic_markers_and_no_public_instance_counts():
    scene = fixture_scene()
    factory = DefectQuestionFactory(55)
    task1, key1, img1 = factory.generate_task(scene, QuestionCategory.COMPARISON)
    factory.reseed(55)
    task2, key2, img2 = factory.generate_task(scene, QuestionCategory.COMPARISON)
    assert task1 == task2 and key1 == key2 and np.array_equal(img1, img2)
    assert not np.array_equal(scene.rgb_image, img1)
    _, report = IndependentDefectValidator().validate_task_and_answer(scene, task1, key1)
    public = IndependentDefectValidator.to_public_safe(report)
    assert "instances" not in public["checks"]
    assert all(set(check) == {"status"} for check in public["checks"].values())


@pytest.mark.parametrize("category,level", [("identification", 1), ("spatial", 1),
                                           ("comparison", 1), ("comparison", 5),
                                           ("counting", 5), ("region", 3)])
def test_captions_connectors_and_region_borders_never_occlude_defects(category, level):
    scene = fixture_scene()
    scene.instance_mask[scene.instance_mask == 1] = 0
    scene.instance_mask[15:75, 15:75] = 1
    scene.rgb_image[:] = scene.clean_substrate
    scene.rgb_image[scene.instance_mask > 0] = 70
    scene.binary_mask = (scene.instance_mask > 0).astype(np.uint8) * 255
    scene.instances[0].bbox_xywh = [15, 15, 60, 60]
    scene.instances[0].area_px = 3600
    scene.instances[0].centroid_xy = [44.5, 44.5]
    assert IndependentDefectValidator().validate_scene(scene)[0]
    task, key, challenge = DefectQuestionFactory().generate_task(scene, category, level)
    assert task["validation_status"] == "accepted"
    assert np.array_equal(challenge[scene.instance_mask > 0], scene.rgb_image[scene.instance_mask > 0])
    assert not np.array_equal(challenge, scene.rgb_image)
    assert IndependentDefectValidator().validate_task_and_answer(scene, task, key)[0]


@pytest.mark.parametrize("category,level,dx,dy,check", [
    ("counting", 2, 0, 37, "half_boundary_margin"),
    ("counting", 3, 35, 0, "quadrant_boundary_margin"),
    ("counting", 5, 35, 0, "region_boundary_margin"),
    ("region", 1, 35, 0, "region_boundary_margin"),
    ("identification", 4, 0, 37, "half_boundary_margin"),
    ("spatial", 1, 35, 0, "spatial_boundary_margin"),
])
def test_center_membership_near_visible_boundaries_is_rejected(category, level, dx, dy, check):
    scene = fixture_scene()
    scene.instance_mask[scene.instance_mask == 1] = 0
    x, y, w, h = 20 + dx, 20 + dy, 20, 15
    scene.instance_mask[y:y + h, x:x + w] = 1
    scene.rgb_image[:] = scene.clean_substrate
    scene.rgb_image[scene.instance_mask > 0] = 70
    scene.binary_mask = (scene.instance_mask > 0).astype(np.uint8) * 255
    inst = scene.instances[0]
    inst.bbox_xywh = [x, y, w, h]
    inst.centroid_xy = [x + 9.5, y + 7]
    inst.quadrant = ("top" if inst.centroid_xy[1] < 64 else "bottom") + "-" + ("left" if inst.centroid_xy[0] < 64 else "right")
    assert IndependentDefectValidator().validate_scene(scene)[0]
    task, key, _ = DefectQuestionFactory().generate_task(scene, category, level)
    valid, report = IndependentDefectValidator().validate_task_and_answer(scene, task, key)
    assert not valid
    assert report["checks"][check]["status"] == "failed"


def test_unrenderable_caption_rejects_task():
    scene = fixture_scene()
    scene.instance_mask.fill(1)
    scene.binary_mask.fill(255)
    scene.instances = scene.instances[:1]
    scene.instances[0].bbox_xywh = [0, 0, 128, 128]
    scene.instances[0].area_px = 128 * 128
    scene.instances[0].centroid_xy = [63.5, 63.5]
    scene.rgb_image.fill(70)
    task, key, challenge = DefectQuestionFactory().generate_task(scene, "identification", 1)
    assert task["validation_status"] == "rejected"
    assert np.array_equal(challenge, scene.rgb_image)
    assert not IndependentDefectValidator().validate_task_and_answer(scene, task, key)[0]


@pytest.mark.parametrize("surface_index,surface", list(enumerate([
    "brushed_steel", "milled_aluminum", "ceramic_tile", "galvanized_steel"])))
@pytest.mark.parametrize("class_index,kind", list(enumerate([
    "scratch", "crack", "dent", "pitting", "stain"])))
def test_real_generator_question_validator_integration(surface_index, surface, class_index, kind):
    from packages.benchmark.defects.generation import DefectGenerator
    scene = DefectGenerator(256, 256, surface_index * 10 + class_index + 101).generate_scene(
        "integration", surface_type=surface, defect_classes=[kind], min_instances=2, max_instances=2)
    validator, factory = IndependentDefectValidator(), DefectQuestionFactory()
    valid, checks = validator.validate_scene(scene)
    assert valid, checks
    task, key, _ = factory.generate_task(scene, "counting", 1)
    assert key["reference_answer"] == "2"
    accepted = 0
    for category in EXPECTED:
        for level in range(1, 6):
            task, key, image = factory.generate_task(scene, category, level)
            assert np.array_equal(image[scene.instance_mask > 0], scene.rgb_image[scene.instance_mask > 0])
            valid, report = validator.validate_task_and_answer(scene, task, key)
            accepted += valid
            if not valid:
                failing = {name for name, check in report["checks"].items()
                           if isinstance(check, dict) and check["status"] == "failed"}
                assert failing <= {"question_visibility", "unique_extremum", "ambiguity_tie_check",
                                   "region_boundary_margin", "half_boundary_margin",
                                   "quadrant_boundary_margin", "spatial_boundary_margin"}, report
    assert accepted >= 15


@pytest.mark.parametrize("blur", ["none", "gaussian", "medium", "motion"])
def test_real_small_blurred_flaws_are_judged_by_measured_visibility(blur):
    from packages.benchmark.defects.generation import DefectGenerator
    rejected = 0
    for seed in range(10):
        scene = DefectGenerator(64, 64, seed).generate_scene(
            "blur", defect_classes=["scratch"], min_instances=1, max_instances=1, blur=blur)
        diff = np.abs(scene.rgb_image.astype(np.int16) - scene.clean_substrate.astype(np.int16))
        pixels = scene.instance_mask > 0
        measurable = diff.mean(axis=2)[pixels].mean() >= 12 and (diff.max(axis=2)[pixels] > 3).mean() >= 0.60
        valid, checks = IndependentDefectValidator().validate_scene(scene)
        assert valid == bool(measurable), checks
        rejected += not valid
    if blur == "none":
        assert rejected == 0


def test_rendered_challenge_verification_rejects_tampering(tmp_path):
    """Phase 3 negative tests: final rendered PNG must be verified independently for overlays and integrity."""
    import cv2

    scene = fixture_scene()
    validator, factory = IndependentDefectValidator(), DefectQuestionFactory()

    # 1. Remove Target A marker by passing unannotated scene RGB as the rendered challenge image
    task, key, challenge = factory.generate_task(scene, "identification", 1, task_id="t_target")
    ok, rep = validator.verify_rendered_challenge(scene, task, rendered_image=challenge)
    assert ok, rep
    bad_no_marker = scene.rgb_image.copy()
    ok, rep = validator.verify_rendered_challenge(scene, task, rendered_image=bad_no_marker)
    assert not ok
    assert rep["marker_annotations_visible"]["status"] == "failed"

    # 2. Remove Defect B's caption box in comparison task
    task_cmp, key_cmp, ch_cmp = factory.generate_task(scene, "comparison", 1, task_id="t_cmp")
    ok, rep = validator.verify_rendered_challenge(scene, task_cmp, rendered_image=ch_cmp)
    assert ok, rep
    # Erase the second white box (closest to defect B centroid (97, 89))
    diff = np.any(ch_cmp != scene.rgb_image, axis=2)
    white_diff = (np.all(ch_cmp >= 245, axis=2) & diff).astype(np.uint8)
    num_l, comp_labels, stats, _ = cv2.connectedComponentsWithStats(white_diff, connectivity=8)
    assert num_l >= 3
    box_list = [(i, stats[i][0], stats[i][1], stats[i][2], stats[i][3]) for i in range(1, num_l) if stats[i][2] >= 20]
    box_b = max(box_list, key=lambda b: b[1] + b[2])
    ch_missing_b = ch_cmp.copy()
    bx, by, bw, bh = box_b[1:]
    ch_missing_b[max(0, by - 40):by + bh + 40, max(0, bx - 40):bx + bw + 40] = scene.rgb_image[
        max(0, by - 40):by + bh + 40, max(0, bx - 40):bx + bw + 40
    ]
    ok, rep = validator.verify_rendered_challenge(scene, task_cmp, rendered_image=ch_missing_b)
    assert not ok
    assert rep["marker_annotations_visible"]["status"] == "failed"

    # 3. Shift Zone 1 region outline away from expected region_box_xywh
    task_reg, key_reg, ch_reg = factory.generate_task(scene, "region", 1, task_id="t_reg")
    rx, ry, rw, rh = key_reg["oracle_inputs"]["region_box_xywh"]
    ch_shifted = ch_reg.copy()
    # Restore top & bottom border lines of Zone 1 back to scene pixels so perimeter check fails
    ch_shifted[ry, rx:rx + rw + 1] = scene.rgb_image[ry, rx:rx + rw + 1]
    ch_shifted[ry + rh, rx:rx + rw + 1] = scene.rgb_image[ry + rh, rx:rx + rw + 1]
    ch_shifted[ry:ry + rh + 1, rx] = scene.rgb_image[ry:ry + rh + 1, rx]
    ch_shifted[ry:ry + rh + 1, rx + rw] = scene.rgb_image[ry:ry + rh + 1, rx + rw]
    ok, rep = validator.verify_rendered_challenge(scene, task_reg, rendered_image=ch_shifted)
    assert not ok
    assert rep["region_overlay_geometry"]["status"] == "failed"

    # 4. Obscure a defect in rendered image
    ch_obscured = ch_cmp.copy()
    ch_obscured[22:28, 22:28] = (255, 255, 255)
    ok, rep = validator.verify_rendered_challenge(scene, task_cmp, rendered_image=ch_obscured)
    assert not ok
    assert rep["defect_evidence_unobscured"]["status"] == "failed"

    # 5. Saved PNG corruption and post-validation byte tampering
    png_path = tmp_path / "challenge.png"
    cv2.imwrite(str(png_path), cv2.cvtColor(challenge, cv2.COLOR_RGB2BGR))
    expected_sha = hashlib.sha256(png_path.read_bytes()).hexdigest()
    ok, rep = validator.verify_rendered_challenge(
        scene, task, rendered_image_path=png_path, expected_file_sha256=expected_sha
    )
    assert ok, rep

    # Modify saved PNG bytes after recording SHA
    png_path.write_bytes(png_path.read_bytes() + b"\x00extra")
    ok, rep = validator.verify_rendered_challenge(
        scene, task, rendered_image_path=png_path, expected_file_sha256=expected_sha
    )
    assert not ok
    assert rep["rendered_image_hash_match"]["status"] == "failed"

    # Corrupt PNG completely
    png_path.write_bytes(b"not-a-valid-png")
    ok, rep = validator.verify_rendered_challenge(
        scene, task, rendered_image_path=png_path, expected_file_sha256=expected_sha
    )
    assert not ok
    assert rep["rendered_image_valid"]["status"] == "failed"

    # 6. Alter annotation coordinates (paint ungrounded box far from Target A with no connector)
    ch_ungrounded = scene.rgb_image.copy()
    cv2.rectangle(ch_ungrounded, (70, 5), (120, 22), (255, 255, 255), -1)
    cv2.putText(ch_ungrounded, "Target A", (73, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.25, (100, 25, 0), 1, cv2.LINE_AA)
    ok, rep = validator.verify_rendered_challenge(scene, task, rendered_image=ch_ungrounded)
    assert not ok
    assert rep["marker_coordinate_grounding"]["status"] == "failed"


def test_validator_has_no_runtime_dependency_on_questions_module():
    """Phase 4: validation.py must verify contracts independently without importing .questions."""
    import ast
    import inspect
    import packages.benchmark.defects.validation as validation_mod

    source = inspect.getsource(validation_mod)
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "questions", "validation.py must not import from .questions"
        elif isinstance(node, ast.Import):
            assert not any("questions" in alias.name for alias in node.names)
