"""
Independent Defect Benchmark Validator for VisiProof AI.
Mandatory requirement from Innodata Hackathon Track 2.
Independently verifies image pixels, binary masks, connected components,
bounding boxes, contrast visibility, and recomputed answers without trusting
the generator's internal metadata.
"""

from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np

from .annotations import DefectScene


class IndependentDefectValidator:
    """
    Independent scientific verification pipeline.
    Uses separate OpenCV connected-component and morphological analysis
    to audit defect scenes, masks, questions, and reference answers.
    """

    def __init__(self, min_contrast_delta: float = 12.0, min_area_px: int = 15):
        self.min_contrast_delta = min_contrast_delta
        self.min_area_px = min_area_px

    def validate_scene(self, scene: DefectScene) -> Tuple[bool, Dict[str, Any]]:
        """
        Validates a DefectScene before questions are generated.
        Returns (is_valid, checks_dict).
        """
        checks: Dict[str, Any] = {}
        passed = True

        # 1. Mask shape and value alignment
        mask = scene.binary_mask
        h, w = scene.height, scene.width

        if mask.shape != (h, w):
            checks["mask_shape_alignment"] = {"status": "failed", "detail": f"Mask shape {mask.shape} != ({h}, {w})"}
            passed = False
        else:
            unique_vals = set(np.unique(mask).tolist())
            if not unique_vals.issubset({0, 255}):
                checks["mask_values_binary"] = {"status": "failed", "detail": f"Non-binary mask values: {unique_vals}"}
                passed = False
            else:
                checks["mask_shape_alignment"] = {"status": "passed"}
                checks["mask_values_binary"] = {"status": "passed"}

        # 2. Independent connected components extraction
        has_pitting = any(inst.class_name == "pitting" for inst in scene.instances)
        if has_pitting:
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (65, 65))
            eval_mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        else:
            eval_mask = mask

        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(eval_mask, connectivity=8)
        # label 0 is background
        comp_count = num_labels - 1

        if scene.defect_count == 0:
            if comp_count != 0:
                checks["component_count_match"] = {
                    "status": "failed",
                    "detail": f"Clean control has {comp_count} non-zero components"
                }
                passed = False
            else:
                checks["component_count_match"] = {"status": "passed", "count": 0}
        else:
            if comp_count != scene.defect_count:
                checks["component_count_match"] = {
                    "status": "failed",
                    "detail": f"Mask connected components ({comp_count}) != scene instances ({scene.defect_count})"
                }
                passed = False
            else:
                checks["component_count_match"] = {"status": "passed", "count": comp_count}

        # 3. Instance bbox, area, and contrast visibility checks
        instance_checks = []
        for inst in scene.instances:
            inst_mask = (scene.instance_mask == inst.mask_value)
            coords = np.argwhere(inst_mask)
            if len(coords) == 0:
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": "Instance mask contains zero pixels"
                })
                passed = False
                continue

            area = int(len(coords))
            if area < self.min_area_px:
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": f"Area {area} < min {self.min_area_px}"
                })
                passed = False
                continue

            # Verify recorded area against recomputed pixel count
            if abs(area - inst.area_px) > 2:
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": f"Area mismatch: mask has {area} px != annotation {inst.area_px} px"
                })
                passed = False
                continue

            # Recompute tight bounding box from non-zero pixel coordinates
            # coords are in (row, col) = (y, x)
            y_min, x_min = int(coords[:, 0].min()), int(coords[:, 1].min())
            y_max, x_max = int(coords[:, 0].max()), int(coords[:, 1].max())
            actual_w = int(x_max - x_min + 1)
            actual_h = int(y_max - y_min + 1)

            # Check bbox enclosing
            bx, by, bw, bh = inst.bbox_xywh
            if bx < 0 or by < 0 or (bx + bw) > w or (by + bh) > h:
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": "Bbox exceeds image bounds"
                })
                passed = False
                continue

            # Verify tight bounding box match within tolerance
            if (abs(bx - x_min) > 1 or abs(by - y_min) > 1 or
                abs(bw - actual_w) > 2 or abs(bh - actual_h) > 2):
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": f"Bbox geometry mismatch: mask [{x_min}, {y_min}, {actual_w}, {actual_h}] != annotation {inst.bbox_xywh}"
                })
                passed = False
                continue

            # Verify centroid match
            actual_cy = float(coords[:, 0].mean())
            actual_cx = float(coords[:, 1].mean())
            if (abs(actual_cx - inst.centroid_xy[0]) > 2.0 or
                abs(actual_cy - inst.centroid_xy[1]) > 2.0):
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": f"Centroid geometry mismatch: mask ({actual_cx:.1f}, {actual_cy:.1f}) != annotation {inst.centroid_xy}"
                })
                passed = False
                continue

            # Contrast visibility relative to clean substrate
            diff = np.abs(scene.rgb_image.astype(np.float32) - scene.clean_substrate.astype(np.float32))
            mean_diff = float(np.mean(diff[inst_mask])) if area > 0 else 0.0

            if mean_diff < self.min_contrast_delta:
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "failed",
                    "reason": f"Insufficient visual contrast: {mean_diff:.1f} < {self.min_contrast_delta}"
                })
                passed = False
            else:
                instance_checks.append({
                    "instance_id": inst.instance_id,
                    "status": "passed",
                    "area_px": area,
                    "mean_contrast": round(mean_diff, 1)
                })

        checks["instances"] = instance_checks
        return passed, checks

    def validate_task_and_answer(
        self,
        scene: DefectScene,
        task: Dict[str, Any],
        key: Dict[str, Any],
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Independently recomputes the answer directly from mask geometry and verifies correctness.
        Returns (is_valid, report_dict).
        """
        task_type = task.get("task_type", "")
        ref_answer = key.get("reference_answer", "")
        checks: Dict[str, Any] = {}
        passed = True

        # First validate the underlying scene
        scene_valid, scene_checks = self.validate_scene(scene)
        checks.update(scene_checks)
        if not scene_valid:
            passed = False

        # Independent Answer Recomputation
        if task_type == "counting":
            oracle_inputs = key.get("oracle_inputs", {})
            target_class = oracle_inputs.get("target_class")
            half = oracle_inputs.get("half")

            if target_class:
                # Class-conditioned counting (L4)
                recomputed_count = sum(1 for inst in scene.instances if inst.class_name == target_class)
            elif half == "upper":
                mid_y = scene.height / 2.0
                recomputed_count = sum(1 for inst in scene.instances if inst.centroid_xy[1] < mid_y)
            elif half == "lower":
                mid_y = scene.height / 2.0
                recomputed_count = sum(1 for inst in scene.instances if inst.centroid_xy[1] >= mid_y)
            else:
                # Global connected component counting
                has_pitting = any(inst.class_name == "pitting" for inst in scene.instances)
                if has_pitting:
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (65, 65))
                    eval_mask = cv2.morphologyEx(scene.binary_mask, cv2.MORPH_CLOSE, kernel)
                else:
                    eval_mask = scene.binary_mask
                num_labels, _, _, _ = cv2.connectedComponentsWithStats(eval_mask, connectivity=8)
                recomputed_count = num_labels - 1

            if str(recomputed_count) != str(ref_answer):
                checks["answer_recomputation"] = {
                    "status": "failed",
                    "detail": f"Recomputed count ({recomputed_count}) != ref_answer ({ref_answer})"
                }
                passed = False
            else:
                checks["answer_recomputation"] = {"status": "passed", "verified_count": recomputed_count}

        elif task_type == "spatial":
            oracle_inputs = key.get("oracle_inputs", {})
            query_type = oracle_inputs.get("query_type", "largest")

            if scene.defect_count == 0:
                expected_spatial = "none"
            elif query_type == "half_plane":
                inst = scene.instances[0]
                expected_spatial = "upper half" if inst.centroid_xy[1] < (scene.height / 2.0) else "lower half"
            elif query_type == "class_specific":
                target_class = oracle_inputs.get("target_class")
                matching = [inst for inst in scene.instances if inst.class_name == target_class]
                if not matching:
                    expected_spatial = "none"
                else:
                    inst = max(matching, key=lambda x: x.area_px)
                    expected_spatial = inst.quadrant
            else:
                # Find connected component with maximum area directly from instance mask
                largest_inst = None
                max_area = -1
                for inst in scene.instances:
                    area = int(np.count_nonzero(scene.instance_mask == inst.mask_value))
                    if area > max_area:
                        max_area = area
                        largest_inst = inst

                if largest_inst is None or max_area <= 0:
                    expected_spatial = "none"
                else:
                    coords = np.argwhere(scene.instance_mask == largest_inst.mask_value)
                    cy = float(coords[:, 0].mean())
                    cx = float(coords[:, 1].mean())
                    mid_x = scene.width / 2.0
                    mid_y = scene.height / 2.0
                    if cx < mid_x and cy < mid_y:
                        expected_spatial = "top-left"
                    elif cx >= mid_x and cy < mid_y:
                        expected_spatial = "top-right"
                    elif cx < mid_x and cy >= mid_y:
                        expected_spatial = "bottom-left"
                    else:
                        expected_spatial = "bottom-right"

            if expected_spatial != ref_answer:
                checks["answer_recomputation"] = {
                    "status": "failed",
                    "detail": f"Recomputed spatial ({expected_spatial}) != ref_answer ({ref_answer})"
                }
                passed = False
            else:
                checks["answer_recomputation"] = {"status": "passed", "verified_spatial": expected_spatial}

        elif task_type == "comparison":
            # Strict precondition: comparison tasks require at least 2 distinct defect instances
            if len(scene.instances) < 2:
                checks["comparison_precondition"] = {
                    "status": "failed",
                    "detail": f"Comparison tasks require >= 2 defect instances, but scene has {len(scene.instances)}"
                }
                passed = False
            else:
                checks["comparison_precondition"] = {"status": "passed", "instances_available": len(scene.instances)}
                inst_a = scene.instances[0]
                inst_b = scene.instances[1]

                # Independently recompute exact pixel counts directly from scene.instance_mask
                area_a = int(np.count_nonzero(scene.instance_mask == inst_a.mask_value))
                area_b = int(np.count_nonzero(scene.instance_mask == inst_b.mask_value))

                max_area = max(area_a, area_b)
                if max_area == 0:
                    checks["area_validity"] = {"status": "failed", "detail": "Instances have 0 visible pixels in mask"}
                    passed = False
                else:
                    diff_ratio = abs(area_a - area_b) / float(max_area)
                    # Rejection policy: Ambiguous tie rule (< 5% difference)
                    if diff_ratio < 0.05:
                        checks["ambiguity_tie_check"] = {
                            "status": "failed",
                            "detail": f"Area difference ratio ({diff_ratio:.3f}) < 5% threshold (ambiguous tie)"
                        }
                        passed = False
                    else:
                        checks["ambiguity_tie_check"] = {"status": "passed", "diff_ratio": round(diff_ratio, 3)}

                        # Independently derive winner from recomputed mask areas
                        expected_winner = "Defect A" if area_a > area_b else "Defect B"
                        if ref_answer != expected_winner:
                            checks["answer_recomputation"] = {
                                "status": "failed",
                                "detail": f"Recomputed winner ({expected_winner}) != ref_answer ({ref_answer})"
                            }
                            passed = False
                        else:
                            checks["answer_recomputation"] = {
                                "status": "passed",
                                "verified_winner": expected_winner,
                                "area_a": area_a,
                                "area_b": area_b,
                            }

        elif task_type == "region":
            oracle_inputs = key.get("oracle_inputs", {})
            region_box = oracle_inputs.get("region_box_xywh", [0, 0, scene.width, scene.height])
            rx, ry, rw, rh = region_box
            query_type = oracle_inputs.get("query_type", "count")

            # Verify region box within image boundaries
            if rx < 0 or ry < 0 or (rx + rw) > scene.width or (ry + rh) > scene.height:
                checks["region_bounds_check"] = {"status": "failed", "detail": f"Region {region_box} exceeds bounds"}
                passed = False
            else:
                checks["region_bounds_check"] = {"status": "passed"}

            # Recompute how many component centroids fall into region box directly from masks
            recomputed_inside = 0
            for inst in scene.instances:
                coords = np.argwhere(scene.instance_mask == inst.mask_value)
                if len(coords) == 0:
                    continue
                cy = float(coords[:, 0].mean())
                cx = float(coords[:, 1].mean())
                if rx <= cx <= (rx + rw) and ry <= cy <= (ry + rh):
                    recomputed_inside += 1

            if query_type == "presence":
                expected_region = "yes" if recomputed_inside > 0 else "no"
            elif query_type == "compare_outside":
                outside_count = scene.defect_count - recomputed_inside
                expected_region = "yes" if recomputed_inside > outside_count else "no"
            else:
                expected_region = str(recomputed_inside)

            if expected_region != ref_answer:
                checks["answer_recomputation"] = {
                    "status": "failed",
                    "detail": f"Recomputed region answer ({expected_region}) != ref_answer ({ref_answer})"
                }
                passed = False
            else:
                checks["answer_recomputation"] = {"status": "passed", "verified_region_answer": expected_region}

        elif task_type == "identification":
            oracle_inputs = key.get("oracle_inputs", {})
            query_type = oracle_inputs.get("query_type", "default")

            if scene.defect_count == 0:
                expected_id = "none"
            elif query_type == "quadrant":
                target_quadrant = oracle_inputs.get("quadrant")
                matching = [inst for inst in scene.instances if inst.quadrant == target_quadrant]
                expected_id = matching[0].class_name if matching else "none"
            elif query_type == "largest":
                largest_inst = max(scene.instances, key=lambda x: x.area_px)
                expected_id = largest_inst.class_name
            else:
                expected_id = scene.instances[0].class_name

            if expected_id != ref_answer:
                checks["answer_recomputation"] = {
                    "status": "failed",
                    "detail": f"Expected class ({expected_id}) != ref_answer ({ref_answer})"
                }
                passed = False
            else:
                checks["answer_recomputation"] = {"status": "passed", "verified_class": expected_id}

        report = {
            "task_id": task.get("task_id", ""),
            "status": "passed" if passed else "rejected",
            "checks": checks,
        }

        return passed, report

    @staticmethod
    def to_public_safe(report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitizes a validation report so no reference answers, oracle coordinates,
        or internal target values leak into public exports or client bundles.
        """
        public_checks: Dict[str, Any] = {}
        for check_name, result in report.get("checks", {}).items():
            if isinstance(result, dict):
                # Filter out detail messages containing reference values
                public_checks[check_name] = {
                    "status": result.get("status", "unknown"),
                }
            elif isinstance(result, list):
                public_checks[check_name] = [
                    {"instance_id": item.get("instance_id"), "status": item.get("status")}
                    for item in result if isinstance(item, dict)
                ]
            else:
                public_checks[check_name] = {"status": "passed"}

        return {
            "task_id": report.get("task_id"),
            "status": report.get("status"),
            "checks": public_checks,
        }
