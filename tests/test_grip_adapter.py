"""Tests for GripTaskAdapter and 5-level difficulty progression."""

from pathlib import Path
from packages.benchmark.adapters.grip_adapter import GripTaskAdapter


def test_grip_five_level_generation(tmp_path):
    adapter = GripTaskAdapter()
    images_dir = tmp_path / "images"

    results = adapter.generate(
        run_id="run_grip",
        seed=1,
        output_images_dir=images_dir,
        difficulty_levels=[1, 2, 3, 4, 5],
    )

    assert len(results) == 5, "Must generate exactly 5 tasks for levels 1-5"

    levels = [t.difficulty for t, _, _ in results]
    assert levels == [1, 2, 3, 4, 5], "Must cover all 5 difficulty levels"

    # Verify answers for seed 1 match verified values
    ans_map = {t.difficulty: a.reference_answer for t, a, _ in results}
    assert ans_map[1] == "0"
    assert ans_map[2] == "upper half"
    assert ans_map[3] == "130"
    assert ans_map[4] == "no"
    assert ans_map[5] == "no; new value 180"

    # Check validation status
    for t, a, v in results:
        assert v.accepted is True
        assert t.validation_status == "accepted"


def test_grip_seed_reproducibility(tmp_path):
    adapter = GripTaskAdapter()
    dir1 = tmp_path / "run_1" / "images"
    dir2 = tmp_path / "run_2" / "images"

    res1 = adapter.generate("run_1", seed=7, output_images_dir=dir1)
    res2 = adapter.generate("run_2", seed=7, output_images_dir=dir2)

    assert len(res1) == len(res2)
    # Check that image SHA-256 matches
    assert res1[0][0].image_sha256 == res2[0][0].image_sha256
