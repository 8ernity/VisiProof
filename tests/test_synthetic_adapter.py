"""Tests for SyntheticGroundedAdapter."""

from pathlib import Path
from packages.benchmark.adapters.synthetic_adapter import SyntheticGroundedAdapter


def test_synthetic_chart_generation(tmp_path):
    adapter = SyntheticGroundedAdapter()
    images_dir = tmp_path / "images"

    results = adapter.generate("run_synth", seed=42, output_images_dir=images_dir, difficulty=2)
    assert len(results) >= 1
    task, ans, val = results[0]

    assert val.accepted is True
    assert task.validation_status == "accepted"
    assert task.family == "synthetic_charts"
    assert len(task.image_sha256) == 64
    assert Path(tmp_path / "images" / f"{task.task_id.rsplit('_L', 1)[0]}.png").exists()


def test_synthetic_chart_task_types(tmp_path):
    """Test generating specific task types in Synthetic adapter."""
    adapter = SyntheticGroundedAdapter()
    images_dir = tmp_path / "type_images"

    # Generate compare task
    res_cmp = adapter.generate("run_cmp", seed=50, output_images_dir=images_dir, difficulty=3, task_types=["compare"])
    task_cmp, ans_cmp, val_cmp = res_cmp[0]
    assert task_cmp.task_type == "compare"
    assert task_cmp.answer_type == "boolean"
    assert ans_cmp.reference_answer in ("Yes", "No")

    # Generate count_rows task
    res_cnt = adapter.generate("run_cnt", seed=50, output_images_dir=images_dir, difficulty=1, task_types=["count_rows"])
    task_cnt, ans_cnt, val_cnt = res_cnt[0]
    assert task_cnt.task_type == "count_rows"
    assert task_cnt.answer_type == "number"


def test_synthetic_chart_reproducibility(tmp_path):
    adapter = SyntheticGroundedAdapter()
    dir1 = tmp_path / "run_1" / "images"
    dir2 = tmp_path / "run_2" / "images"

    res1 = adapter.generate("run_1", seed=100, output_images_dir=dir1, difficulty=3)
    res2 = adapter.generate("run_2", seed=100, output_images_dir=dir2, difficulty=3)

    assert res1[0][0].image_sha256 == res2[0][0].image_sha256
    assert res1[0][1].reference_answer == res2[0][1].reference_answer


def test_synthetic_chart_incompatible_difficulty_rejected(tmp_path):
    """Negative test: Incompatible task type and difficulty must raise ValueError, not silently substitute."""
    import pytest
    adapter = SyntheticGroundedAdapter()
    images_dir = tmp_path / "incompat_images"
    # 'range' is level 4, incompatible with level 1
    with pytest.raises(ValueError, match="incompatible with difficulty level 1"):
        adapter.generate("run_bad", seed=50, output_images_dir=images_dir, difficulty=1, task_types=["range"])
