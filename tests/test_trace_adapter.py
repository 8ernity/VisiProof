"""Tests for TraceTaskAdapter."""

import shutil
from pathlib import Path
from PIL import Image
import pytest
from packages.benchmark.adapters.trace_adapter import TraceTaskAdapter


def test_trace_generation_and_reproducibility(tmp_path):
    adapter = TraceTaskAdapter(task_type="order_statistic_label")
    images_dir_1 = tmp_path / "run_1" / "images"
    images_dir_2 = tmp_path / "run_2" / "images"

    # Run 1 with seed 42
    t1, a1, v1 = adapter.generate("run_1", seed=42, output_images_dir=images_dir_1)
    assert v1.accepted is True
    assert t1.validation_status == "accepted"
    assert len(a1.reference_answer) > 0
    assert len(t1.image_sha256) == 64

    # Run 2 with same seed 42
    t2, a2, v2 = adapter.generate("run_2", seed=42, output_images_dir=images_dir_2)
    assert v2.accepted is True
    assert a2.reference_answer == a1.reference_answer

    # Compare metadata and image hash
    assert t1.image_sha256 == t2.image_sha256, "Same-seed generation must produce bitwise identical image!"


def test_trace_task_types_and_difficulties(tmp_path):
    """Test generating different task types and difficulty levels in bar charts."""
    images_dir = tmp_path / "diff_images"
    adapter = TraceTaskAdapter()

    # 1. Generate maximum label
    t_max, a_max, v_max = adapter.generate("run_diff", seed=10, output_images_dir=images_dir, difficulty=1, task_type="maximum_label")
    assert t_max.task_type == "maximum_label"
    assert t_max.difficulty == 1
    assert t_max.answer_type == "label"
    assert "1st-highest" in t_max.question, "Maximum label prompt must specify 1st-highest extremum!"
    assert v_max.accepted is True

    # 2. Generate minimum label
    t_min, a_min, v_min = adapter.generate("run_diff", seed=10, output_images_dir=images_dir, difficulty=3, task_type="minimum_label")
    assert t_min.task_type == "minimum_label"
    assert t_min.difficulty == 3
    assert "1st-lowest" in t_min.question, "Minimum label prompt must specify 1st-lowest extremum!"
    assert v_min.accepted is True

    # 3. Generate order statistic value (typed numeric)
    t_val, a_val, v_val = adapter.generate("run_diff", seed=10, output_images_dir=images_dir, difficulty=2, task_type="order_statistic_value")
    assert t_val.task_type == "order_statistic_value"
    assert t_val.answer_type == "number"
    assert v_val.accepted is True


def test_trace_difficulty_level_5_constraints(tmp_path):
    """Test generating chart task at difficulty level 5 with dense mark counts (18-22 bars)."""
    images_dir = tmp_path / "l5_images"
    adapter = TraceTaskAdapter(task_type="maximum_label")
    t5, a5, v5 = adapter.generate("run_l5", seed=77, output_images_dir=images_dir, difficulty=5, task_type="maximum_label")
    assert t5.difficulty == 5
    assert v5.accepted is True
    assert "1st-highest" in t5.question
    assert len(a5.reference_answer) > 0


def test_trace_validation_checks(tmp_path):
    adapter = TraceTaskAdapter()
    images_dir = tmp_path / "images"
    task, ans, val = adapter.generate("run_val", seed=10, output_images_dir=images_dir)

    # Verify individual validation checks
    check_names = [c.name for c in val.checks]
    assert "rendered_image_valid" in check_names
    assert "annotation_coordinate_in_bounds" in check_names
    assert "evidence_mark_pixel_grounded" in check_names
    assert "answer_ground_truth_present" in check_names
    assert "prompt_text_valid" in check_names
    assert val.accepted is True


@pytest.mark.parametrize("task_type", ["maximum_label", "minimum_label"])
@pytest.mark.parametrize("difficulty", range(1, 6))
def test_extremum_answers_and_annotations_match_rendered_scene(tmp_path, task_type, difficulty):
    adapter = TraceTaskAdapter(task_type)
    task, answer, validation = adapter.generate("truth", 42, tmp_path, difficulty)
    replay, replay_answer, replay_validation = adapter.generate("replay", 42, tmp_path, difficulty)
    values = answer.oracle_inputs["values_by_label"]
    extremum = (max if task_type == "maximum_label" else min)(values.values())
    labels = [label for label, value in values.items() if value == extremum]
    assert labels == [answer.reference_answer]
    assert answer.reference_method == "trace_scene_extremum_v3"
    assert answer.oracle_inputs["source_query_id"] == "median_order_statistic_label"
    assert "median" not in task.question
    assert task.answer_type == answer.answer_type == "label"
    assert validation.accepted and replay_validation.accepted
    assert replay.image_sha256 == task.image_sha256
    assert replay_answer.reference_answer == answer.reference_answer
    assert replay_answer.oracle_inputs == answer.oracle_inputs
    bounds = [(5, 6), (7, 9), (10, 13), (14, 17), (18, 22)][difficulty - 1]
    assert bounds[0] <= len(values) <= bounds[1]
    x, y = answer.oracle_inputs["annotation_point"]
    with Image.open(tmp_path / Path(task.image_path).name) as image:
        assert 0 <= x < image.width and 0 <= y < image.height
        assert any(channel < 240 for channel in image.convert("RGB").getpixel((round(x), round(y))))
    assert "values_by_label" not in task.model_dump()
