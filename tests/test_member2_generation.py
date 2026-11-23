"""Independent generation checks: pixels, geometry, controls and deterministic replay."""

import cv2
import numpy as np
import pytest

from packages.benchmark.defects.generation import DefectGenerator
from packages.benchmark.defects.surfaces import SurfaceType, generate_surface_texture


@pytest.mark.parametrize("material", list(SurfaceType))
@pytest.mark.parametrize("lighting", ["normal", "dim", "harsh", "specular"])
def test_surfaces_are_seeded_rgb(material, lighting):
    image = generate_surface_texture(material, 128, 96, 12, lighting)
    assert image.shape == (96, 128, 3) and image.dtype == np.uint8
    assert 50 < image.mean() < 250
    assert image.std() > 1
    assert np.array_equal(image, generate_surface_texture(material, 128, 96, 12, lighting))
    assert not np.array_equal(image, generate_surface_texture(material, 128, 96, 13, lighting))


@pytest.mark.parametrize("kind", ["scratch", "crack", "dent", "pitting", "stain"])
@pytest.mark.parametrize("shape", [(64, 64), (256, 256), (320, 192)])
def test_instance_pixels_geometry_and_replay(kind, shape):
    generator = DefectGenerator(*shape, seed=42)
    scene = generator.generate_scene("one", defect_classes=[kind], min_instances=1, max_instances=1)
    replay = generator.generate_scene("two", defect_classes=[kind], min_instances=1, max_instances=1)
    assert np.array_equal(scene.rgb_image, replay.rgb_image)
    assert np.array_equal(scene.instance_mask, replay.instance_mask)
    assert scene.instances == replay.instances
    assert scene.defect_count == 1 and scene.instances[0].class_name == kind
    assert set(np.unique(scene.binary_mask)) == {0, 255}
    assert scene.binary_mask.dtype == scene.instance_mask.dtype == np.uint8
    assert np.array_equal(scene.binary_mask > 0, scene.instance_mask > 0)
    assert cv2.connectedComponents(scene.binary_mask, connectivity=8)[0] == 2
    rows, cols = np.where(scene.instance_mask == 1)
    instance = scene.instances[0]
    assert instance.area_px == rows.size > 15
    assert instance.bbox_xywh == [int(cols.min()), int(rows.min()), int(np.ptp(cols) + 1), int(np.ptp(rows) + 1)]
    assert np.allclose(instance.centroid_xy, [cols.mean(), rows.mean()])
    difference = np.abs(scene.rgb_image.astype(float) - scene.clean_substrate.astype(float))
    assert difference[rows, cols].mean() > 12
    assert not difference[scene.binary_mask == 0].any()
    if kind == "dent":
        signed = scene.rgb_image.astype(float) - scene.clean_substrate.astype(float)
        assert signed.max() > 25 and signed.min() < -25


@pytest.mark.parametrize("kind", ["scratch", "crack", "dent", "pitting", "stain"])
def test_multi_instance_separation(kind):
    for seed in range(10):
        scene = DefectGenerator(256, 256, seed).generate_scene(
            "separation", defect_classes=[kind], min_instances=2, max_instances=2,
        )
        assert scene.defect_count == 2
        assert cv2.connectedComponents(scene.binary_mask, connectivity=8)[0] == 3
        first = (scene.instance_mask == 1).astype(np.uint8)
        second = scene.instance_mask == 2
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45))
        assert not np.any(cv2.dilate(first, kernel)[second])


def test_clean_control_and_noise_lighting_controls():
    gen = DefectGenerator(128, 128, 9)
    clean = gen.generate_scene("clean", defect_classes=["none"])
    assert clean.instances == []
    assert not clean.binary_mask.any() and not clean.instance_mask.any()
    assert np.array_equal(clean.rgb_image, clean.clean_substrate)
    normal = generate_surface_texture(width=128, height=128, seed=9, noise_level=0)
    dim = generate_surface_texture(width=128, height=128, seed=9, noise_level=0, lighting="dim")
    noisy = generate_surface_texture(width=128, height=128, seed=9, noise_level=0.1)
    assert dim.mean() < normal.mean() * 0.8
    assert noisy.std() > normal.std()


@pytest.mark.parametrize("blur", ["gaussian", "slight", "medium", "heavy", "motion"])
def test_blur_changes_rgb_but_preserves_mask_geometry(blur):
    gen = DefectGenerator(256, 192, 4)
    plain = gen.generate_scene("plain", defect_classes=["dent"], min_instances=1, max_instances=1)
    blurred = gen.generate_scene("blurred", defect_classes=["dent"], min_instances=1, max_instances=1, blur=blur)
    assert np.array_equal(plain.instance_mask, blurred.instance_mask)
    assert plain.instances == blurred.instances
    assert not np.array_equal(plain.rgb_image, blurred.rgb_image)
    assert blurred.render_conditions["blur"] == blur


@pytest.mark.parametrize("kwargs", [
    {"defect_classes": []}, {"defect_classes": ["unknown"]},
    {"defect_classes": ["none", "scratch"]}, {"surface_type": "unknown"},
    {"lighting": "unknown"}, {"noise_level": float("nan")},
    {"noise_level": -1}, {"blur": "unknown"},
    {"min_instances": 3, "max_instances": 2}, {"max_instances": 11},
])
def test_invalid_requests_fail_explicitly(kwargs):
    with pytest.raises(ValueError):
        DefectGenerator(128, 128).generate_scene("invalid", **kwargs)


def test_impossible_placement_is_bounded_and_explicit():
    with pytest.raises(ValueError, match="Cannot place"):
        DefectGenerator(64, 64, 1).generate_scene("crowded", defect_classes=["dent"], min_instances=10, max_instances=10)


@pytest.mark.parametrize("image_id", ["", "../escape", "sub/image", "\\escape", "x" * 129, "résumé"])
def test_image_identifiers_cannot_escape_artifact_paths(image_id):
    with pytest.raises(ValueError, match="image_id"):
        DefectGenerator(64, 64).generate_scene(image_id)


def test_direct_injection_rejects_boolean_label_and_noninteger_center():
    generator = DefectGenerator(64, 64)
    image = np.full((64, 64, 3), 160, np.uint8)
    mask = np.zeros((64, 64), np.uint8)
    with pytest.raises(ValueError, match="inst_id"):
        generator.inject_scratch(image, mask, True, 32, 32)
    with pytest.raises(ValueError, match="coordinates"):
        generator.inject_scratch(image, mask, 1, 32.5, 32)


@pytest.mark.parametrize("width,height", [(0, 64), (63, 64), (64, 2049), (64.5, 64), (True, 64)])
def test_dimensions_are_bounded(width, height):
    with pytest.raises(ValueError):
        DefectGenerator(width, height)
    with pytest.raises(ValueError):
        generate_surface_texture(width=width, height=height)
