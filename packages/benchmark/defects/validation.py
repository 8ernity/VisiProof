"""Independent raster, annotation, final-render, and deterministic answer verification."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .annotations import DefectScene

VALIDATOR_DEFECT_CLASSES = ("scratch", "crack", "dent", "pitting", "stain")
IDENTIFICATION_LABELS = [*VALIDATOR_DEFECT_CLASSES, "none"]
QUADRANT_OPTIONS = ["top-left", "top-right", "bottom-left", "bottom-right", "none"]
HALF_OPTIONS = ["upper half", "lower half", "none"]
COMPARISON_OPTIONS = ["Defect A", "Defect B"]
BOOLEAN_OPTIONS = ["yes", "no"]

_OPERATION_SPEC: Dict[Tuple[str, int], Tuple[str, str, bool, bool, Tuple[str, ...]]] = {
    ("counting", 1): ("all", "number", False, False, ("how many", "distinct defects")),
    ("counting", 2): ("upper", "number", False, False, ("how many", "upper half")),
    ("counting", 3): ("top-left", "number", False, False, ("how many", "top-left")),
    ("counting", 4): ("class", "number", True, False, ("how many", "defects are visible")),
    ("counting", 5): ("class_zone", "number", True, True, ("how many", "zone 1")),
    ("identification", 1): ("target", "label", False, False, ("what type of defect", "target a")),
    ("identification", 2): ("largest", "label", False, False, ("what type of defect", "largest", "footprint")),
    ("identification", 3): ("smallest", "label", False, False, ("what type of defect", "smallest", "footprint")),
    ("identification", 4): ("largest_upper", "label", False, False, ("largest defect", "upper half")),
    ("identification", 5): ("largest_zone", "label", False, True, ("largest defect", "zone 1")),
    ("spatial", 1): ("target_quadrant", "choice", False, False, ("quadrant", "target a")),
    ("spatial", 2): ("target_half", "choice", False, False, ("target a", "upper half", "lower half")),
    ("spatial", 3): ("largest_quadrant", "choice", False, False, ("quadrant", "largest defect")),
    ("spatial", 4): ("class_quadrant", "choice", True, False, ("quadrant", "largest")),
    ("spatial", 5): ("zone_quadrant", "choice", False, True, ("quadrant", "largest defect", "zone 1")),
    ("comparison", 1): ("larger", "choice", False, False, ("larger surface area", "defect a", "defect b")),
    ("comparison", 2): ("smaller", "choice", False, False, ("smaller surface area", "defect a", "defect b")),
    ("comparison", 3): ("higher", "choice", False, False, ("closer to the top edge", "defect a", "defect b")),
    ("comparison", 4): ("larger_and_higher", "boolean", False, False, ("defect a", "larger in surface area", "closer to the top edge", "defect b")),
    ("comparison", 5): ("zone_area", "choice", False, True, ("more surface area", "zone 1", "defect a", "defect b")),
    ("region", 1): ("presence", "boolean", False, True, ("any defect centers", "zone 1")),
    ("region", 2): ("count", "number", False, True, ("how many defect centers", "zone 1")),
    ("region", 3): ("class_count", "number", True, True, ("how many", "defect centers", "zone 1")),
    ("region", 4): ("more_inside", "boolean", False, True, ("more defect centers", "zone 1")),
    ("region", 5): ("class_upper_count", "number", True, True, ("how many", "zone 1", "upper half")),
}


def _expected_zone_bounds(width: int, height: int) -> List[int]:
    """Independently compute left-side inspection zone bounds from image dimensions."""
    inset = max(3, min(width, height) // 16)
    return [inset, inset, width // 2 - inset, height - 2 * inset]


def _expected_options(category: str, level: int, answer_type: str) -> Optional[List[str]]:
    if answer_type == "number":
        return None
    if category == "identification":
        return list(IDENTIFICATION_LABELS)
    if category == "spatial":
        return list(HALF_OPTIONS) if level == 2 else list(QUADRANT_OPTIONS)
    if answer_type == "boolean":
        return list(BOOLEAN_OPTIONS)
    return list(COMPARISON_OPTIONS)


def _bresenham_line(x0: int, y0: int, x1: int, y1: int) -> List[Tuple[int, int]]:
    points: List[Tuple[int, int]] = []
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        points.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
    return points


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
                    if inst.class_name not in VALIDATOR_DEFECT_CLASSES or not inst.visible:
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

    @staticmethod
    def _verify_question_contract(
        category: str,
        level: int,
        task: Dict[str, Any],
        key: Dict[str, Any],
        query: Dict[str, Any],
        width: int,
        height: int,
        target_class: str,
    ) -> Tuple[bool, Optional[str]]:
        spec = _OPERATION_SPEC.get((category, level))
        if spec is None:
            return False, None
        expected_op, expected_atype, expects_target_class, expects_zone, required_phrases = spec
        question_text = str(task.get("question", ""))
        q_lower = question_text.lower()

        if query.get("operation") != expected_op:
            return False, expected_op
        allowed_keys = {"operation"}
        if expects_target_class:
            allowed_keys.add("target_class")
        if expects_zone:
            allowed_keys.add("region_box_xywh")
        if set(query.keys()) != allowed_keys:
            return False, expected_op
        if expects_target_class:
            if query.get("target_class") != target_class or target_class not in VALIDATOR_DEFECT_CLASSES:
                return False, expected_op
            if f"'{target_class.lower()}'" not in q_lower:
                return False, expected_op
        if expects_zone:
            expected_zone = _expected_zone_bounds(width, height)
            if query.get("region_box_xywh") != expected_zone:
                return False, expected_op
            if "excluded" not in q_lower or "zone 1" not in q_lower:
                return False, expected_op
        for phrase in required_phrases:
            if phrase not in q_lower:
                return False, expected_op

        expected_opts = _expected_options(category, level, expected_atype)
        ok = (
            task.get("answer_type") == key.get("answer_type") == expected_atype
            and task.get("options") == expected_opts
            and task.get("task_id") == key.get("task_id")
            and task.get("evidence_refs", []) == []
            and not any(k in task for k in ("reference_answer", "oracle_inputs", "instances", "mask_path"))
        )
        return bool(ok), expected_op

    def verify_rendered_challenge(
        self,
        scene: DefectScene,
        task: Dict[str, Any],
        query: Optional[Dict[str, Any]] = None,
        items: Optional[List[Dict[str, Any]]] = None,
        *,
        rendered_image_path: Optional[Path] = None,
        rendered_image: Optional[np.ndarray] = None,
        expected_file_sha256: Optional[str] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Independently inspect the saved/rendered challenge PNG pixels and visual overlays."""
        checks: Dict[str, Any] = {}
        accepted = True

        if items is None:
            items = []
            for inst in scene.instances:
                rows, cols = np.where(scene.instance_mask == inst.mask_value)
                if len(cols):
                    items.append({"class": inst.class_name, "label": inst.mask_value,
                                  "area": int(len(cols)), "x": float(cols.mean()), "y": float(rows.mean())})

        category = task.get("task_type")
        level = task.get("difficulty", 1)
        spec = _OPERATION_SPEC.get((category, level)) if isinstance(level, int) and not isinstance(level, bool) else None
        if query is None:
            query = {}
            if spec is not None:
                op, _, _, expects_zone, _ = spec
                query["operation"] = op
                if expects_zone:
                    query["region_box_xywh"] = _expected_zone_bounds(scene.width, scene.height)

        loaded_rgb: Optional[np.ndarray] = None
        if rendered_image_path is not None:
            path = Path(rendered_image_path)
            if not path.is_file():
                checks["rendered_image_valid"] = self._check(False, "Rendered challenge PNG does not exist")
                return False, checks
            try:
                raw_bytes = path.read_bytes()
            except OSError:
                checks["rendered_image_valid"] = self._check(False, "Rendered challenge PNG is unreadable")
                return False, checks

            file_sha = hashlib.sha256(raw_bytes).hexdigest()
            if expected_file_sha256 is not None:
                hash_ok = file_sha == expected_file_sha256
                checks["rendered_image_hash_match"] = self._check(
                    hash_ok, "Saved challenge PNG bytes match recorded file SHA-256" if hash_ok else "Saved challenge PNG bytes differ from expected SHA-256"
                )
                accepted &= hash_ok

            decoded = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
            decode_ok = (
                decoded is not None
                and isinstance(decoded, np.ndarray)
                and decoded.ndim == 3
                and decoded.shape == (scene.height, scene.width, 3)
                and decoded.dtype == np.uint8
            )
            checks["rendered_image_valid"] = self._check(
                decode_ok,
                f"Challenge PNG decoded cleanly as {scene.width}x{scene.height} RGB" if decode_ok else "Challenge PNG failed decode or dimension/channel verification",
            )
            if not decode_ok:
                return False, checks
            loaded_rgb = cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB)
            # Also check pixel hash if task["image_sha256"] holds raw pixel digest (before TaskRecord file hash overwrite)
            pixel_sha = hashlib.sha256(loaded_rgb.tobytes()).hexdigest()
            task_sha = task.get("image_sha256")
            if task_sha and task_sha not in (pixel_sha, file_sha):
                checks["rendered_image_hash_match"] = self._check(False, "Reloaded pixels/bytes do not match task image_sha256")
                accepted = False
        elif rendered_image is not None:
            decode_ok = (
                isinstance(rendered_image, np.ndarray)
                and rendered_image.ndim == 3
                and rendered_image.shape == (scene.height, scene.width, 3)
                and rendered_image.dtype == np.uint8
            )
            checks["rendered_image_valid"] = self._check(decode_ok, "In-memory rendered image shape/dtype valid")
            if not decode_ok:
                return False, checks
            loaded_rgb = rendered_image
        else:
            return True, checks

        # 1. Visual evidence protection: defect pixels in rendered challenge must remain completely intact
        defect_pixels = scene.instance_mask > 0
        unobscured = bool(np.array_equal(loaded_rgb[defect_pixels], scene.rgb_image[defect_pixels]))
        checks["defect_evidence_unobscured"] = self._check(
            unobscured,
            "All defect pixels remain unobscured by overlays and captions" if unobscured else "Rendered overlays/annotations obscured defect pixels",
        )
        accepted &= unobscured

        # 2. Independent Zone 1 outline verification against query geometry
        diff = np.any(loaded_rgb != scene.rgb_image, axis=2)
        if "region_box_xywh" in query:
            rx, ry, rw, rh = query["region_box_xywh"]
            x2, y2 = min(scene.width - 1, rx + rw), min(scene.height - 1, ry + rh)
            x1, y1 = max(0, rx), max(0, ry)
            border_mask = np.zeros((scene.height, scene.width), dtype=bool)
            border_mask[y1:y2 + 1, x1] = True
            border_mask[y1:y2 + 1, x2] = True
            border_mask[y1, x1:x2 + 1] = True
            border_mask[y2, x1:x2 + 1] = True
            # Exclude defect pixels (protected) and bright white caption boxes overlapping the line
            white_box = np.all(loaded_rgb >= 245, axis=2) & diff
            unprotected_border = border_mask & (~defect_pixels) & (~white_box)
            border_count = int(np.count_nonzero(unprotected_border))
            if border_count == 0:
                zone_ok = False
            else:
                bp = loaded_rgb[unprotected_border]
                orange_match = (bp[:, 0] >= 220) & (bp[:, 1] >= 80) & (bp[:, 1] <= 145) & (bp[:, 2] <= 60)
                zone_ok = float(np.mean(orange_match)) >= 0.85
            checks["region_overlay_geometry"] = self._check(
                zone_ok,
                "Zone 1 perimeter matches expected region_box_xywh pixels" if zone_ok else "Zone 1 outline missing or shifted from expected coordinates",
            )
            accepted &= zone_ok

        # 3. Verify required marker caption boxes, text contrast/readability, and anchor grounding
        category = task.get("task_type")
        operation = query.get("operation", "")
        required_anchors: List[Tuple[str, float, float]] = []
        if "region_box_xywh" in query:
            rx, ry, _, _ = query["region_box_xywh"]
            required_anchors.append(("Zone 1", float(rx), float(ry)))
        if category in ("identification", "spatial") and operation.startswith("target") and items:
            required_anchors.append(("Target A", items[0]["x"], items[0]["y"]))
        if category == "comparison" and len(items) >= 2:
            required_anchors.append(("Defect A", items[0]["x"], items[0]["y"]))
            required_anchors.append(("Defect B", items[1]["x"], items[1]["y"]))

        if required_anchors:
            # Locate caption boxes via solid white background (R,G,B >= 245) altered from scene
            white_diff = (np.all(loaded_rgb >= 245, axis=2) & diff).astype(np.uint8)
            num_labels, comp_labels, stats, _ = cv2.connectedComponentsWithStats(white_diff, connectivity=8)
            boxes: List[Tuple[int, int, int, int]] = []
            for label_idx in range(1, num_labels):
                bx, by, bw, bh, _ = [int(v) for v in stats[label_idx]]
                if bw >= 20 and bh >= 10:
                    boxes.append((bx, by, bw, bh))

            readable_boxes: List[Tuple[int, int, int, int]] = []
            readability_ok = bool(boxes)
            for bx, by, bw, bh in boxes:
                patch = loaded_rgb[by:by + bh, bx:bx + bw]
                luma = 0.299 * patch[:, :, 0] + 0.587 * patch[:, :, 1] + 0.114 * patch[:, :, 2]
                bright = luma[luma >= 240]
                dark = luma[luma <= 165]
                in_bounds = 0 <= bx and 0 <= by and bx + bw <= scene.width and by + bh <= scene.height
                no_overlap_defect = not bool(np.any(defect_pixels[by:by + bh, bx:bx + bw]))
                box_readable = (
                    in_bounds
                    and no_overlap_defect
                    and len(bright) >= 20
                    and len(dark) >= 10
                    and float(bright.mean() - dark.mean()) >= 90.0
                )
                if box_readable:
                    readable_boxes.append((bx, by, bw, bh))
                else:
                    readability_ok = False

            checks["annotation_text_readability"] = self._check(
                readability_ok and len(readable_boxes) >= 1,
                "Caption boxes meet stroke visibility and contrast thresholds"
                if (readability_ok and readable_boxes)
                else "Annotation text failed contrast or visibility check",
            )
            accepted &= readability_ok and bool(readable_boxes)

            # Verify each required anchor connects to a readable caption box via orange connector or adjacency
            grounded_anchors = 0
            matched_box_indices: set[int] = set()
            for _, ax_f, ay_f in required_anchors:
                ax, ay = int(round(ax_f)), int(round(ay_f))
                best_idx: Optional[int] = None
                best_dist = float("inf")
                for b_idx, (bx, by, bw, bh) in enumerate(readable_boxes):
                    ex = max(bx, min(ax, bx + bw - 1))
                    ey = max(by, min(ay, by + bh - 1))
                    dist = float(np.hypot(ex - ax, ey - ay))
                    if dist <= 2.0:
                        if dist < best_dist:
                            best_dist = dist
                            best_idx = b_idx
                        continue
                    pts = _bresenham_line(ax, ay, ex, ey)
                    unprotected_pts = [
                        (px, py) for px, py in pts
                        if 0 <= px < scene.width and 0 <= py < scene.height and not defect_pixels[py, px]
                    ]
                    if not unprotected_pts:
                        continue
                    # Allow 1px tolerance perpendicular to Bresenham anti-aliased/endpoint rounding
                    hits = 0
                    for px, py in unprotected_pts:
                        y_lo, y_hi = max(0, py - 1), min(scene.height, py + 2)
                        x_lo, x_hi = max(0, px - 1), min(scene.width, px + 2)
                        neighborhood = loaded_rgb[y_lo:y_hi, x_lo:x_hi]
                        ndiff = diff[y_lo:y_hi, x_lo:x_hi]
                        orange = (
                            ndiff
                            & (neighborhood[:, :, 0] >= 210)
                            & (neighborhood[:, :, 1] >= 70)
                            & (neighborhood[:, :, 1] <= 145)
                            & (neighborhood[:, :, 2] <= 60)
                        )
                        white = ndiff & np.all(neighborhood >= 245, axis=2)
                        if np.any(orange | white):
                            hits += 1
                    if hits / len(unprotected_pts) >= 0.75 and dist < best_dist:
                        best_dist = dist
                        best_idx = b_idx

                if best_idx is not None:
                    grounded_anchors += 1
                    matched_box_indices.add(best_idx)

            markers_present = grounded_anchors == len(required_anchors)
            # If two boxes didn't merge edge-to-edge, each anchor should also resolve distinctly
            grounding_ok = markers_present and (len(matched_box_indices) == len(required_anchors) or len(readable_boxes) >= 1)
            if len(readable_boxes) >= len(required_anchors):
                grounding_ok = markers_present and len(matched_box_indices) == len(required_anchors)

            checks["marker_annotations_visible"] = self._check(
                markers_present,
                f"Verified {grounded_anchors}/{len(required_anchors)} required rendered markers"
                if markers_present
                else f"Only {grounded_anchors}/{len(required_anchors)} required rendered markers present",
            )
            checks["marker_coordinate_grounding"] = self._check(
                grounding_ok,
                "Rendered marker connectors ground cleanly to intended coordinates"
                if grounding_ok
                else "Rendered marker boxes missing or misaligned with target coordinates",
            )
            accepted &= markers_present and grounding_ok

        return bool(accepted), checks

    def validate_task_and_answer(
        self,
        scene: DefectScene,
        task: Dict[str, Any],
        key: Dict[str, Any],
        *,
        rendered_image_path: Optional[Path] = None,
        rendered_image: Optional[np.ndarray] = None,
        expected_file_sha256: Optional[str] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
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
            raw_query = key.get("oracle_inputs", {})
            # Orchestration appends private audit records; they cannot alter query semantics.
            query = {k: v for k, v in raw_query.items() if k not in ("instances", "instance_count", "evidence_refs")}
            contract_ok, operation = self._verify_question_contract(
                category, level, task, key, query, scene.width, scene.height, target_class
            )
            checks["question_contract"] = self._check(contract_ok, "Wording, query, answer type and visible options must match")
            accepted &= contract_ok

            spec = _OPERATION_SPEC.get((category, level))
            if spec is None or operation is None:
                raise ValueError("Unsupported category or difficulty")
            expected_op, _, expects_target_class, expects_zone, _ = spec
            eval_query: Dict[str, Any] = {"operation": expected_op}
            if expects_target_class:
                eval_query["target_class"] = target_class
            if expects_zone:
                eval_query["region_box_xywh"] = _expected_zone_bounds(scene.width, scene.height)

            visible = task.get("validation_status") != "rejected"
            checks["question_visibility"] = self._check(visible, "Factory must have room for readable annotations and unambiguous operands")
            accepted &= visible

            filtered = list(items)
            if "target_class" in eval_query:
                filtered = [i for i in filtered if i["class"] == eval_query["target_class"]]
            if "region_box_xywh" in eval_query:
                left, top, width, height = eval_query["region_box_xywh"]
                clear = all(not (
                    (top - 1 <= i["y"] <= top + height + 1 and min(abs(i["x"] - left), abs(i["x"] - left - width)) <= 1)
                    or (left - 1 <= i["x"] <= left + width + 1 and min(abs(i["y"] - top), abs(i["y"] - top - height)) <= 1))
                    for i in filtered)
                checks["region_boundary_margin"] = self._check(clear, "Centers must be more than one pixel from zone boundaries")
                accepted &= clear
                filtered = [i for i in filtered if left <= i["x"] < left + width and top <= i["y"] < top + height]
            if expected_op in ("upper", "largest_upper", "class_upper_count"):
                clear = all(abs(i["y"] - scene.height / 2) > 1 for i in filtered)
                checks["half_boundary_margin"] = self._check(clear, "Centers must be more than one pixel from the half divider")
                accepted &= clear
                filtered = [i for i in filtered if i["y"] < scene.height / 2]
            if expected_op == "top-left":
                clear = all(abs(i["y"] - scene.height / 2) > 1 and abs(i["x"] - scene.width / 2) > 1 for i in filtered)
                checks["quadrant_boundary_margin"] = self._check(clear, "Centers must be more than one pixel from quadrant dividers")
                accepted &= clear
                filtered = [i for i in filtered if i["x"] < scene.width / 2 and i["y"] < scene.height / 2]

            if category == "counting":
                expected = str(len(filtered))
            elif category in ("identification", "spatial"):
                if expected_op.startswith("target"):
                    target = items[0] if items else None
                else:
                    ordered = sorted(filtered, key=lambda i: i["area"], reverse=expected_op != "smallest")
                    target = ordered[0] if ordered else None
                    separated = len(ordered) < 2 or abs(ordered[0]["area"] - ordered[1]["area"]) / max(ordered[0]["area"], ordered[1]["area"]) >= 0.05
                    checks["unique_extremum"] = self._check(separated, "Extremum must have at least 5% area separation")
                    accepted &= separated
                if target is None:
                    expected = "none"
                elif category == "identification":
                    expected = target["class"]
                elif expected_op == "target_half":
                    expected = "upper half" if target["y"] < scene.height / 2 else "lower half"
                else:
                    expected = ("top" if target["y"] < scene.height / 2 else "bottom") + "-" + ("left" if target["x"] < scene.width / 2 else "right")
                if target is not None and category == "spatial":
                    clear = abs(target["y"] - scene.height / 2) > 1
                    if expected_op != "target_half":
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
                    if expected_op == "higher":
                        first_value, second_value = scene.height - first["y"], scene.height - second["y"]
                    elif expected_op == "zone_area":
                        x, y, w, h = eval_query["region_box_xywh"]
                        crop = scene.instance_mask[y:y + h, x:x + w]
                        first_value, second_value = [int(np.sum(crop == i["label"])) for i in (first, second)]
                    denominator = max(first_value, second_value)
                    margin = abs(first_value - second_value) / denominator if denominator else 0
                    unambiguous = margin >= 0.05
                    if expected_op == "larger_and_higher":
                        expected = "yes" if first["area"] > second["area"] and first["y"] < second["y"] else "no"
                        unambiguous &= abs(first["y"] - second["y"]) >= 2
                    else:
                        first_wins = first_value < second_value if expected_op == "smaller" else first_value > second_value
                        expected = "Defect A" if first_wins else "Defect B"
                    checks["ambiguity_tie_check"] = self._check(unambiguous, "Comparison values require at least 5% separation")
                    accepted &= unambiguous
            elif expected_op == "presence":
                expected = "yes" if len(filtered) else "no"
            elif expected_op == "more_inside":
                expected = "yes" if len(filtered) > len(items) - len(filtered) else "no"
            else:
                expected = str(len(filtered))
            answer_ok = str(key.get("reference_answer", "")).strip().lower() == expected.lower()
            checks["answer_recomputation"] = self._check(answer_ok, "Reference answer matches independent mask computation" if answer_ok else "Reference answer differs from independent mask computation")
            accepted &= answer_ok

            if rendered_image_path is not None or rendered_image is not None:
                render_ok, render_checks = self.verify_rendered_challenge(
                    scene,
                    task,
                    eval_query,
                    items,
                    rendered_image_path=rendered_image_path,
                    rendered_image=rendered_image,
                    expected_file_sha256=expected_file_sha256,
                )
                checks.update(render_checks)
                accepted &= render_ok
        except (AttributeError, TypeError, ValueError, KeyError, IndexError, cv2.error):
            if "question_contract" not in checks:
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
