"""Tests for GripValidationAdapter including comprehensive negative validation cases."""

from fractions import Fraction
from pathlib import Path
from PIL import Image
from packages.benchmark.adapters.grip_validator import GripValidationAdapter
from research.grip.Dataset.gauge_reading_dataset_3000.generate_gauge_reading_dataset import make_scene, render as render_gauge


def test_validator_accepts_valid_scene(tmp_path):
    scene = make_scene(1)
    img_path = tmp_path / "valid_gauge.png"
    render_gauge(scene, img_path)

    for q in scene["questions"]:
        accepted, checks, rejections = GripValidationAdapter.validate_task(img_path, scene, q)
        assert accepted is True, f"Valid task {q['question_type']} was rejected: {rejections}"
        assert len(rejections) == 0


def test_validator_rejects_incorrect_ground_truth(tmp_path):
    """Negative Test: Deliberately corrupted ground truth must be rejected."""
    scene = make_scene(1)
    img_path = tmp_path / "gauge.png"
    render_gauge(scene, img_path)

    # Corrupt ground truth for L1
    corrupted_q = dict(scene["questions"][0])
    corrupted_q["ground_truth"] = "99999"  # Deliberately wrong

    accepted, checks, rejections = GripValidationAdapter.validate_task(img_path, scene, corrupted_q)
    assert accepted is False, "Independent validator MUST reject corrupted ground truth!"
    assert "independent_geometric_answer_recomputation" in rejections


def test_validator_rejects_wrong_needle_position(tmp_path):
    """Negative Test: Render needle at angle A, but scene says angle B -> pixel inspection must fail."""
    scene_actual = make_scene(1)
    img_path = tmp_path / "gauge_actual.png"
    render_gauge(scene_actual, img_path)

    # Fake scene claiming needle is 180 degrees away
    scene_wrong = dict(scene_actual)
    scene_wrong["needle_angle_fraction"] = str((Fraction(scene_actual["needle_angle_fraction"]) + 180) % 360)

    accepted, checks, rejections = GripValidationAdapter.validate_task(img_path, scene_wrong, scene_wrong["questions"][0])
    assert accepted is False, "Pixel needle inspector MUST reject wrong needle orientation!"
    assert "rendered_pixel_needle_geometry" in rejections


def test_validator_rejects_blank_or_missing_needle_render(tmp_path):
    """Negative Test: A blank white canvas with no needle drawn must be rejected."""
    scene = make_scene(1)
    blank_img_path = tmp_path / "blank_gauge.png"
    blank_img = Image.new("RGB", (600, 600), (255, 255, 255))
    blank_img.save(blank_img_path)

    accepted, checks, rejections = GripValidationAdapter.validate_task(blank_img_path, scene, scene["questions"][0])
    assert accepted is False, "Validator MUST reject image without needle pixels!"
    assert "rendered_pixel_needle_geometry" in rejections


def test_validator_rejects_corrupted_scale_values(tmp_path):
    """Negative Test: Corrupted minimum/maximum scale values must fail recomputation."""
    scene = make_scene(1)
    img_path = tmp_path / "gauge_scale.png"
    render_gauge(scene, img_path)

    corrupted_scene = dict(scene)
    corrupted_scene["min_value"] = "500"  # Impossible minimum exceeding needle value

    accepted, checks, rejections = GripValidationAdapter.validate_task(img_path, corrupted_scene, scene["questions"][0])
    assert accepted is False, "Validator MUST reject corrupted scale limits!"
    assert "independent_geometric_answer_recomputation" in rejections


def test_validator_rejects_missing_image(tmp_path):
    """Negative Test: Non-existent image file must be rejected."""
    scene = make_scene(1)
    missing_path = tmp_path / "non_existent.png"

    accepted, checks, rejections = GripValidationAdapter.validate_task(missing_path, scene, scene["questions"][0])
    assert accepted is False
    assert "image_file_missing" in rejections
