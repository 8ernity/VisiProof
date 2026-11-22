"""Independent Gauge Validation Adapter for VisiProof AI.

Provides truly independent validation for gauge tasks:
1. Pixel-level needle inspection (verifying raster needle angle, length, and presence).
2. Pure mathematical recomputation of ground-truth answers (using exact Fraction arithmetic).
"""

from __future__ import annotations

import math
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Tuple
from PIL import Image, ImageChops

from ..schemas import ValidationCheck

CENTER = (300, 326)
NEEDLE_LENGTH = 174
NEEDLE_RGB = (19, 124, 120)
DANGER_RGB = (200, 67, 58)


def _fresh_angle(value: Fraction, minimum: Fraction, maximum: Fraction, start: Fraction, sweep: Fraction) -> Fraction:
    return start + (value - minimum) * sweep / (maximum - minimum)


def _half_up(value: Fraction) -> int:
    if value >= 0:
        return (2 * value.numerator + value.denominator) // (2 * value.denominator)
    return -_half_up(-value)


def _nearest_tick(value: Fraction, minimum: Fraction, interval: Fraction) -> Fraction:
    return minimum + _half_up((value - minimum) / interval) * interval


def _clean(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{float(value):g}"


def _endpoint(angle: Fraction | float, length: float, center: Tuple[int, int] = CENTER) -> Tuple[float, float]:
    radians = math.radians(float(angle))
    return center[0] + length * math.sin(radians), center[1] - length * math.cos(radians)


def _close_color(pixel: Tuple[int, ...], target: Tuple[int, int, int], tolerance: int = 5) -> bool:
    return max(abs(pixel[i] - target[i]) for i in range(3)) <= tolerance


def _color_near(image: Image.Image, target: Tuple[int, int, int], point: Tuple[float, float], radius: int, tolerance: int = 5) -> bool:
    x0, y0 = (int(round(v)) for v in point)
    for y in range(max(0, y0 - radius), min(image.height, y0 + radius + 1)):
        for x in range(max(0, x0 - radius), min(image.width, x0 + radius + 1)):
            if _close_color(image.getpixel((x, y))[:3], target, tolerance):
                return True
    return False


def _color_mask(image: Image.Image, target: Tuple[int, int, int], tolerance: int = 5) -> Image.Image:
    diff = ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, target))
    channels = [c.point(lambda v: 255 if v <= tolerance else 0) for c in diff.split()]
    return ImageChops.multiply(ImageChops.multiply(channels[0], channels[1]), channels[2])


def inspect_needle_pixels(image: Image.Image, scene: Dict[str, Any]) -> List[str]:
    """Inspect rendered gauge PNG needle pixels against declared geometry."""
    issues: List[str] = []
    expected_angle = Fraction(scene["needle_angle_fraction"])

    # 1. Check needle color along trajectory
    for fraction in (0.35, 0.65, 0.92, 0.98):
        pt = _endpoint(expected_angle, NEEDLE_LENGTH * fraction)
        if not _color_near(image, NEEDLE_RGB, pt, radius=7, tolerance=7):
            issues.append(f"PNG needle pixel missing near angle at radius factor {fraction:.2f}")

    # 2. Extract needle mask and verify angle/length
    mask = _color_mask(image, NEEDLE_RGB, tolerance=7)
    bbox = mask.getbbox()
    pixels = []
    if bbox:
        cropped = mask.crop(bbox)
        for offset_y in range(cropped.height):
            for offset_x in range(cropped.width):
                if cropped.getpixel((offset_x, offset_y)):
                    x, y = bbox[0] + offset_x, bbox[1] + offset_y
                    dist = math.hypot(x - CENTER[0], y - CENTER[1])
                    if dist > 25:
                        pixels.append((dist, x, y))

    if not pixels:
        issues.append("PNG contains no detectable needle pixels")
    else:
        max_dist, tip_x, tip_y = max(pixels)
        observed_angle = math.degrees(math.atan2(tip_x - CENTER[0], CENTER[1] - tip_y))
        delta = abs((observed_angle - float(expected_angle) + 180) % 360 - 180)
        if delta > 2.5:
            issues.append(f"PNG needle angle differs by {delta:.2f} degrees from expected {float(expected_angle):.1f}")
        if not (165 <= max_dist <= 185):
            issues.append(f"PNG needle length {max_dist:.2f} outside acceptable tolerance [165, 185]")

    return issues


def recompute_expected_answer(scene: Dict[str, Any], question: Dict[str, Any]) -> str:
    """Independently recompute expected answer using exact Fraction geometry."""
    qtype = question["question_type"]
    minimum = Fraction(scene["min_value"])
    maximum = Fraction(scene["max_value"])
    interval = Fraction(scene["tick_interval"])
    needle_val = Fraction(scene["needle_value_fraction"])
    full_range = maximum - minimum
    midpoint = (minimum + maximum) / 2

    if qtype == "minimum_scale_value":
        return _clean(minimum)

    if qtype == "lower_or_upper_half":
        return "lower half" if needle_val < midpoint else "upper half"

    if qtype == "needle_value_nearest_tick":
        minor_interval = interval / 2
        nearest = _nearest_tick(needle_val, minimum, minor_interval)
        return _clean(nearest)

    if qtype == "danger_zone_status":
        threshold_str = scene.get("danger_zone_threshold_fraction")
        if threshold_str is None:
            return "no danger zone marked"
        threshold = Fraction(threshold_str)
        if needle_val > threshold:
            return f"yes; exceeds threshold by {_clean(needle_val - threshold)}"
        return "no"

    if qtype == "quarter_range_increase":
        projected = needle_val + full_range / 4
        exceeds = projected > maximum
        return f"{'yes' if exceeds else 'no'}; new value {_clean(projected)}"

    raise ValueError(f"Unknown gauge question type: {qtype}")


class GripValidationAdapter:
    """Validator providing independent verification for gauge tasks."""

    VERSION = "grip_independent_validator_v2"

    @classmethod
    def validate_task(
        cls,
        image_path: Path,
        scene: Dict[str, Any],
        question: Dict[str, Any],
    ) -> Tuple[bool, List[ValidationCheck], List[str]]:
        """Validate rendered gauge image and question-answer correctness."""
        checks: List[ValidationCheck] = []

        # 1. Image presence and pixel geometry
        if not image_path.exists():
            return False, [ValidationCheck(name="image_file_exists", passed=False, details="Missing image file")], ["image_file_missing"]

        with Image.open(image_path) as img:
            needle_issues = inspect_needle_pixels(img, scene)
            pixel_ok = len(needle_issues) == 0
            checks.append(ValidationCheck(
                name="rendered_pixel_needle_geometry",
                passed=pixel_ok,
                details="Needle pixels match geometry" if pixel_ok else f"Issues: {'; '.join(needle_issues)}"
            ))

        # 2. Independent mathematical answer recomputation
        expected_ans = recompute_expected_answer(scene, question)
        declared_gt = str(question["ground_truth"])
        math_ok = (expected_ans == declared_gt)
        checks.append(ValidationCheck(
            name="independent_geometric_answer_recomputation",
            passed=math_ok,
            details="Geometric recomputation matches declared ground truth" if math_ok else "Geometric recomputation mismatch detected",
        ))

        # 3. Non-empty question text
        prompt_ok = len(question.get("question_text", "").strip()) > 5
        checks.append(ValidationCheck(
            name="non_empty_prompt",
            passed=prompt_ok,
            details=f"Prompt length: {len(question.get('question_text', ''))} chars"
        ))

        accepted = all(c.passed for c in checks)
        rejection_codes = [c.name for c in checks if not c.passed]
        return accepted, checks, rejection_codes
