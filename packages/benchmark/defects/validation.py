"""Independent raster, annotation and deterministic answer verification."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import cv2
import numpy as np

from .annotations import DefectScene
from .questions import CLASSES, question_contract


class IndependentDefectValidator:
    def __init__(self, min_contrast_delta: float = 12.0, min_area_px: int = 15):
        if not np.isfinite(min_contrast_delta) or min_contrast_delta <= 0 or not isinstance(min_area_px, int) or min_area_px < 1:
            raise ValueError("Validation thresholds must be positive")
        self.min_contrast_delta = min_contrast_delta
        self.min_area_px = min_area_px

    def validate_scene(self, scene: DefectScene) -> Tuple[bool, Dict[str, Any]]:
        checks: Dict[str, Any] = {}
        try:
            rgb, clean = scene.rgb_image, scene.clean_substrate
            mask, labels = scene.binary_mask, scene.instance_mask
            shape = (scene.height, scene.width)
            aligned = (all(isinstance(a, np.ndarray) for a in (rgb, clean, mask, labels))
                       and rgb.shape == clean.shape == (*shape, 3)
                       and mask.shape == labels.shape == shape
                       and rgb.dtype == clean.dtype == mask.dtype == labels.dtype == np.uint8)
            checks["mask_shape_alignment"] = self._check(aligned, "Aligned uint8 RGB images and masks required")
            if not aligned:
                return False, checks
            binary = bool(np.isin(mask, [0, 255]).all())
            checks["mask_values_binary"] = self._check(binary, "Mask pixels must be 0 or 255")
            union = np.array_equal(mask > 0, labels > 0)
            checks["mask_instance_alignment"] = self._check(union, "Binary and instance mask supports must agree")
            values = [inst.mask_value for inst in scene.instances]
            ids = [inst.instance_id for inst in scene.instances]
            actual_values = set(np.unique(labels).tolist()) - {0}
            labels_ok = (len(set(values)) == len(values) and len(set(ids)) == len(ids)
                         and all(isinstance(v, int) and 1 <= v <= 255 for v in values)
                         and set(values) == actual_values == set(range(1, len(values) + 1)))
            checks["instance_labels_match"] = self._check(labels_ok, "One unique nonzero mask label and ID per instance required")
            components = cv2.connectedComponents((mask > 0).astype(np.uint8), connectivity=8)[0] - 1
            checks["component_count_match"] = self._check(components == len(scene.instances),
                                                          f"Mask components {components}; annotations {len(scene.instances)}")
            difference = np.abs(rgb.astype(np.int16) - clean.astype(np.int16))
            delta, mean_delta = difference.max(axis=2), difference.mean(axis=2)
            blur = scene.render_conditions.get("blur", "none")
            radius = 4 if blur in ("medium", "heavy") else 3 if blur == "motion" else 2 if blur in ("gaussian", "slight") else 0
            halo = cv2.dilate((mask > 0).astype(np.uint8), np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)) > 0
            outside_ok = not bool(np.any((delta > 12) & ~halo))
            checks["render_mask_alignment"] = self._check(outside_ok, "Significant image changes must lie on defects or their declared blur halos")
            per_instance = []
            for inst in scene.instances:
                reasons = []
                ys, xs = np.nonzero(labels == inst.mask_value)
                if not len(xs):
                    reasons.append("Instance mask contains no pixels")
                else:
                    area = len(xs)
                    bbox = [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]
                    cx, cy = float(xs.mean()), float(ys.mean())
                    quadrant = ("top" if cy < shape[0] / 2 else "bottom") + "-" + ("left" if cx < shape[1] / 2 else "right")
                    if area < self.min_area_px:
                        reasons.append("Area below visible minimum")
                    if inst.area_px != area:
                        reasons.append("Area mismatch against mask pixel count")
                    if len(inst.bbox_xywh) != 4 or inst.bbox_xywh != bbox:
                        reasons.append("Bbox mismatch against exact mask extent")
                    if len(inst.centroid_xy) != 2 or not np.allclose(inst.centroid_xy, [cx, cy], atol=0.11, rtol=0):
                        reasons.append("Centroid mismatch against mask geometry")
                    if inst.quadrant != quadrant:
                        reasons.append("Quadrant mismatch against mask geometry")
                    if inst.class_name not in CLASSES[:-1] or not inst.visible:
                        reasons.append("Unsupported class or invisible instance")
                    support = (labels == inst.mask_value).astype(np.uint8)
                    count = cv2.connectedComponents(support, connectivity=8)[0] - 1
                    if count != 1:
                        reasons.append("Instance is not one connected defect")
                    if inst.class_name == "pitting":
                        size = min(65, max(3, (min(shape) // 8) | 1))
                        closed = cv2.morphologyEx(support, cv2.MORPH_CLOSE,
                                                 cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
                        if cv2.connectedComponents(closed, connectivity=8)[0] != 2:
                            reasons.append("Pitting cluster fails independent morphological connectivity check")
                    if float(mean_delta[ys, xs].mean()) < self.min_contrast_delta:
                        reasons.append("Insufficient visual contrast against clean substrate")
                    if float(np.mean(delta[ys, xs] > 3)) < 0.60:
                        reasons.append("Mask is not supported by visible changed pixels")
                per_instance.append({"instance_id": inst.instance_id,
                                     "status": "failed" if reasons else "passed",
                                     "reason": "; ".join(reasons)})
            checks["instances"] = per_instance
            passed = all(c["status"] == "passed" for c in checks.values() if isinstance(c, dict))
            passed &= all(c["status"] == "passed" for c in per_instance)
            return bool(passed), checks
        except (AttributeError, TypeError, ValueError, cv2.error, IndexError):
            checks["scene_integrity"] = self._check(False, "Malformed scene")
            return False, checks

    def validate_task_and_answer(self, scene: DefectScene, task: Dict[str, Any],
                                 key: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        scene_valid, checks = self.validate_scene(scene)
        accepted = scene_valid
        try:
            category, level = task.get("task_type"), task.get("difficulty", 1)
            if (category not in ("identification", "counting", "spatial", "comparison", "region")
                    or isinstance(level, bool) or not isinstance(level, int) or level not in range(1, 6)):
                raise ValueError("Unsupported category or difficulty")
            items = []
            for inst in scene.instances:
                rows, cols = np.where(scene.instance_mask == inst.mask_value)
                if len(cols):
                    items.append({"class": inst.class_name, "label": inst.mask_value,
                                  "area": int(len(cols)), "x": float(cols.mean()), "y": float(rows.mean())})
            target_class = items[0]["class"] if items else "scratch"
            question, expected_query, answer_type, options = question_contract(
                category, level, scene.width, scene.height, target_class)
            raw_query = key.get("oracle_inputs", {})
            # Orchestration appends private audit records; they cannot alter query semantics.
            query = {k: v for k, v in raw_query.items() if k not in ("instances", "instance_count", "evidence_refs")}
            contract_ok = (task.get("question") == question and query == expected_query
                           and task.get("answer_type") == key.get("answer_type") == answer_type
                           and task.get("options") == options
                           and task.get("task_id") == key.get("task_id")
                           and task.get("evidence_refs", []) == []
                           and not any(k in task for k in ("reference_answer", "oracle_inputs", "instances", "mask_path")))
            checks["question_contract"] = self._check(contract_ok, "Wording, query, answer type and visible options must match")
            accepted &= contract_ok
            visible = task.get("validation_status") != "rejected"
            checks["question_visibility"] = self._check(visible, "Factory must have room for readable annotations and unambiguous operands")
            accepted &= visible
            operation = expected_query["operation"]
            filtered = list(items)
            if "target_class" in expected_query:
                filtered = [i for i in filtered if i["class"] == expected_query["target_class"]]
            if "region_box_xywh" in expected_query:
                left, top, width, height = expected_query["region_box_xywh"]
                clear = all(not (
                    (top - 1 <= i["y"] <= top + height + 1 and min(abs(i["x"] - left), abs(i["x"] - left - width)) <= 1)
                    or (left - 1 <= i["x"] <= left + width + 1 and min(abs(i["y"] - top), abs(i["y"] - top - height)) <= 1))
                    for i in filtered)
                checks["region_boundary_margin"] = self._check(clear, "Centers must be more than one pixel from zone boundaries")
                accepted &= clear
                filtered = [i for i in filtered if left <= i["x"] < left + width and top <= i["y"] < top + height]
            if operation in ("upper", "largest_upper", "class_upper_count"):
                clear = all(abs(i["y"] - scene.height / 2) > 1 for i in filtered)
                checks["half_boundary_margin"] = self._check(clear, "Centers must be more than one pixel from the half divider")
                accepted &= clear
                filtered = [i for i in filtered if i["y"] < scene.height / 2]
            if operation == "top-left":
                clear = all(abs(i["y"] - scene.height / 2) > 1 and abs(i["x"] - scene.width / 2) > 1 for i in filtered)
                checks["quadrant_boundary_margin"] = self._check(clear, "Centers must be more than one pixel from quadrant dividers")
                accepted &= clear
                filtered = [i for i in filtered if i["x"] < scene.width / 2 and i["y"] < scene.height / 2]

            if category == "counting":
                expected = str(len(filtered))
            elif category in ("identification", "spatial"):
                if operation.startswith("target"):
                    target = items[0] if items else None
                else:
                    ordered = sorted(filtered, key=lambda i: i["area"], reverse=operation != "smallest")
                    target = ordered[0] if ordered else None
                    separated = len(ordered) < 2 or abs(ordered[0]["area"] - ordered[1]["area"]) / max(ordered[0]["area"], ordered[1]["area"]) >= 0.05
                    checks["unique_extremum"] = self._check(separated, "Extremum must have at least 5% area separation")
                    accepted &= separated
                if target is None:
                    expected = "none"
                elif category == "identification":
                    expected = target["class"]
                elif operation == "target_half":
                    expected = "upper half" if target["y"] < scene.height / 2 else "lower half"
                else:
                    expected = ("top" if target["y"] < scene.height / 2 else "bottom") + "-" + ("left" if target["x"] < scene.width / 2 else "right")
                if target is not None and category == "spatial":
                    clear = abs(target["y"] - scene.height / 2) > 1
                    if operation != "target_half":
                        clear &= abs(target["x"] - scene.width / 2) > 1
                    checks["spatial_boundary_margin"] = self._check(clear, "Center must be more than one pixel from dividing lines")
                    accepted &= clear
            elif category == "comparison":
                enough = len(items) >= 2
                checks["comparison_precondition"] = self._check(enough, "Pairwise comparison requires two distinct defects")
                accepted &= enough
                expected = "unanswerable"
                if enough:
                    first, second = items[:2]
                    first_value, second_value = first["area"], second["area"]
                    if operation == "higher":
                        first_value, second_value = scene.height - first["y"], scene.height - second["y"]
                    elif operation == "zone_area":
                        x, y, w, h = expected_query["region_box_xywh"]
                        crop = scene.instance_mask[y:y + h, x:x + w]
                        first_value, second_value = [int(np.sum(crop == i["label"])) for i in (first, second)]
                    denominator = max(first_value, second_value)
                    margin = abs(first_value - second_value) / denominator if denominator else 0
                    unambiguous = margin >= 0.05
                    if operation == "larger_and_higher":
                        expected = "yes" if first["area"] > second["area"] and first["y"] < second["y"] else "no"
                        unambiguous &= abs(first["y"] - second["y"]) >= 2
                    else:
                        first_wins = first_value < second_value if operation == "smaller" else first_value > second_value
                        expected = "Defect A" if first_wins else "Defect B"
                    checks["ambiguity_tie_check"] = self._check(unambiguous, "Comparison values require at least 5% separation")
                    accepted &= unambiguous
            elif operation == "presence":
                expected = "yes" if len(filtered) else "no"
            elif operation == "more_inside":
                expected = "yes" if len(filtered) > len(items) - len(filtered) else "no"
            else:
                expected = str(len(filtered))
            answer_ok = str(key.get("reference_answer", "")).strip().lower() == expected.lower()
            checks["answer_recomputation"] = self._check(answer_ok, "Reference answer matches independent mask computation" if answer_ok else "Reference answer differs from independent mask computation")
            accepted &= answer_ok
        except (AttributeError, TypeError, ValueError, KeyError, IndexError, cv2.error):
            checks["question_contract"] = self._check(False, "Malformed or unsupported task/key")
            accepted = False
        return bool(accepted), {"task_id": task.get("task_id", "") if isinstance(task, dict) else "",
                                "status": "passed" if accepted else "rejected", "checks": checks}

    @staticmethod
    def _check(passed: bool, detail: str) -> Dict[str, str]:
        return {"status": "passed" if passed else "failed", "detail": detail}

    @staticmethod
    def to_public_safe(report: Dict[str, Any]) -> Dict[str, Any]:
        """Expose aggregate status only; per-instance lists reveal answer counts."""
        return {"task_id": report.get("task_id"), "status": report.get("status"),
                "checks": {name: {"status": result.get("status", "failed")}
                           for name, result in report.get("checks", {}).items()
                           if isinstance(result, dict)}}
