"""
Deterministic Question and Ground-Truth Answer Generator for VisiProof AI.
Covers the Five Question Categories across Five Difficulty Levels (L1 to L5)
with independent oracle derivation and visual marker rendering.
"""

from enum import Enum
import random
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np

from .annotations import DefectInstance, DefectScene


class QuestionCategory(str, Enum):
    IDENTIFICATION = "identification"
    COUNTING = "counting"
    SPATIAL = "spatial"
    COMPARISON = "comparison"
    REGION = "region"


class DifficultyLevel(int, Enum):
    L1 = 1
    L2 = 2
    L3 = 3
    L4 = 4
    L5 = 5


class DefectQuestionFactory:
    """
    Constructs deterministic benchmark questions and reference answers
    derived directly from validated DefectScene geometry.
    """

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.py_rng = random.Random(seed)

    def reseed(self, seed: int) -> None:
        self.seed = seed
        self.py_rng = random.Random(seed)

    def generate_task(
        self,
        scene: DefectScene,
        category: QuestionCategory | str,
        difficulty: int = 1,
        task_id: str = "task_001",
        run_id: str = "run_001",
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        """
        Generates:
        1. Public TaskRecord dict (safe for VLM evaluation, no oracle leakage)
        2. Restricted AnswerKeyRecord dict (protected oracle derivation)
        3. Challenge RGB image (with visible region/label overlays rendered if required)
        """
        if isinstance(category, str):
            category = QuestionCategory(category)

        # Work on a copy of the RGB image in case visual markers (A/B or region box) are needed
        challenge_img = scene.rgb_image.copy()

        if category == QuestionCategory.IDENTIFICATION:
            task, key, challenge_img = self._generate_identification(scene, difficulty, task_id, run_id, challenge_img)
        elif category == QuestionCategory.COUNTING:
            task, key, challenge_img = self._generate_counting(scene, difficulty, task_id, run_id, challenge_img)
        elif category == QuestionCategory.SPATIAL:
            task, key, challenge_img = self._generate_spatial(scene, difficulty, task_id, run_id, challenge_img)
        elif category == QuestionCategory.COMPARISON:
            task, key, challenge_img = self._generate_comparison(scene, difficulty, task_id, run_id, challenge_img)
        elif category == QuestionCategory.REGION:
            task, key, challenge_img = self._generate_region(scene, difficulty, task_id, run_id, challenge_img)
        else:
            task, key, challenge_img = self._generate_counting(scene, difficulty, task_id, run_id, challenge_img)

        return task, key, challenge_img

    def _generate_identification(
        self, scene: DefectScene, difficulty: int, task_id: str, run_id: str, img: np.ndarray
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        all_classes = ["scratch", "crack", "dent", "pitting", "stain", "none"]

        if scene.defect_count == 0:
            question = "What type of defect is visible on the inspected surface?"
            ref_answer = "none"
            oracle_inputs = {"defect_count": 0, "instance_ids": [], "query_type": "default"}
        elif difficulty == 1 or scene.defect_count == 1:
            inst = scene.instances[0]
            question = "What type of defect is visible on the inspected metal surface?"
            ref_answer = inst.class_name
            oracle_inputs = {"instance_id": inst.instance_id, "class": inst.class_name, "query_type": "default"}
        elif difficulty == 2:
            inst = scene.instances[0]
            question = f"What defect type is located in the {inst.quadrant} quadrant?"
            ref_answer = inst.class_name
            oracle_inputs = {
                "instance_id": inst.instance_id,
                "class": inst.class_name,
                "quadrant": inst.quadrant,
                "query_type": "quadrant",
            }
        elif difficulty == 4:
            # Largest defect class
            largest_inst = max(scene.instances, key=lambda x: x.area_px)
            question = "What defect type has the largest surface footprint on this inspected component?"
            ref_answer = largest_inst.class_name
            oracle_inputs = {
                "instance_id": largest_inst.instance_id,
                "class": largest_inst.class_name,
                "query_type": "largest",
            }
        else:
            # L3 or L5: multi-defect with Target A marker
            inst = scene.instances[0]
            cx, cy = int(inst.centroid_xy[0]), int(inst.centroid_xy[1])
            # Draw visible letter indicator
            cv2.circle(img, (cx, cy), 32, (249, 108, 79), 2, cv2.LINE_AA)
            cv2.putText(img, "Target A", (cx - 28, cy - 38), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 32, 62), 2, cv2.LINE_AA)
            cv2.putText(img, "Target A", (cx - 28, cy - 38), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

            if difficulty == 5:
                question = "What is the primary classification of the marked flaw 'Target A' on this surface?"
            else:
                question = "What type of defect is marked inside indicator 'Target A'?"
            ref_answer = inst.class_name
            oracle_inputs = {"target_label": "Target A", "instance_id": inst.instance_id, "class": inst.class_name, "query_type": "default"}

        options = ["scratch", "crack", "dent", "pitting", "stain", "none"]

        task = {
            "schema_version": "2.0",
            "task_id": task_id,
            "run_id": run_id,
            "image_id": scene.image_id,
            "image_path": f"images/{scene.image_id}.png",
            "image_sha256": scene.image_sha256,
            "family": "manufacturing_defects",
            "task_type": "identification",
            "difficulty": difficulty,
            "seed": scene.seed,
            "question": question,
            "answer_type": "choice",
            "options": options,
            "validation_status": "accepted",
        }

        key = {
            "task_id": task_id,
            "reference_answer": ref_answer,
            "answer_type": "choice",
            "scoring_rule": {"kind": "canonical_class_match", "version": "v2"},
            "oracle_inputs": oracle_inputs,
            "reference_method": "deterministic_scene_instance_class_v2",
        }

        return task, key, img

    def _generate_counting(
        self, scene: DefectScene, difficulty: int, task_id: str, run_id: str, img: np.ndarray
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        if difficulty == 3:
            # Count in upper half
            mid_y = scene.height / 2.0
            upper_count = sum(1 for inst in scene.instances if inst.centroid_xy[1] < mid_y)
            question = "How many defects are located in the upper half of the surface?"
            ref_answer = str(upper_count)
            oracle_inputs = {
                "half": "upper",
                "count": upper_count,
                "instance_ids": [inst.instance_id for inst in scene.instances if inst.centroid_xy[1] < mid_y],
            }
        elif difficulty == 4 and scene.defect_count > 0:
            # Class-conditioned counting (L4)
            target_class = scene.instances[0].class_name
            class_count = sum(1 for inst in scene.instances if inst.class_name == target_class)
            question = f"How many '{target_class}' defects are visible on the metal surface?"
            ref_answer = str(class_count)
            oracle_inputs = {
                "target_class": target_class,
                "count": class_count,
                "instance_ids": [inst.instance_id for inst in scene.instances if inst.class_name == target_class],
            }
        elif difficulty == 5:
            # Count in lower half (L5)
            mid_y = scene.height / 2.0
            lower_count = sum(1 for inst in scene.instances if inst.centroid_xy[1] >= mid_y)
            question = "How many defects are located in the lower half of the surface?"
            ref_answer = str(lower_count)
            oracle_inputs = {
                "half": "lower",
                "count": lower_count,
                "instance_ids": [inst.instance_id for inst in scene.instances if inst.centroid_xy[1] >= mid_y],
            }
        else:
            # L1 / L2 global count
            count = scene.defect_count
            question = "How many distinct defects are visible on the metal surface?"
            ref_answer = str(count)
            oracle_inputs = {
                "count": count,
                "instance_ids": [inst.instance_id for inst in scene.instances],
            }

        task = {
            "schema_version": "2.0",
            "task_id": task_id,
            "run_id": run_id,
            "image_id": scene.image_id,
            "image_path": f"images/{scene.image_id}.png",
            "image_sha256": scene.image_sha256,
            "family": "manufacturing_defects",
            "task_type": "counting",
            "difficulty": difficulty,
            "seed": scene.seed,
            "question": question,
            "answer_type": "number",
            "options": ["0", "1", "2", "3", "4", "5"],
            "validation_status": "accepted",
        }

        key = {
            "task_id": task_id,
            "reference_answer": ref_answer,
            "answer_type": "number",
            "scoring_rule": {"kind": "integer_exact_match", "version": "v2"},
            "oracle_inputs": oracle_inputs,
            "reference_method": "independent_instance_mask_count_v2",
        }

        return task, key, img

    def _generate_spatial(
        self, scene: DefectScene, difficulty: int, task_id: str, run_id: str, img: np.ndarray
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        if scene.defect_count == 0:
            question = "In which quadrant is the primary defect located?"
            ref_answer = "none"
            options = ["top-left", "top-right", "bottom-left", "bottom-right", "none"]
            oracle_inputs = {"defect_count": 0, "query_type": "largest"}
        elif difficulty == 2:
            # L2: Half-plane localization
            inst = scene.instances[0]
            mid_y = scene.height / 2.0
            ref_answer = "upper half" if inst.centroid_xy[1] < mid_y else "lower half"
            question = "Is the primary defect located in the upper half or lower half of the surface?"
            options = ["upper half", "lower half", "none"]
            oracle_inputs = {
                "primary_instance_id": inst.instance_id,
                "centroid_xy": inst.centroid_xy,
                "query_type": "half_plane",
            }
        elif difficulty == 4 and scene.defect_count > 0:
            # L4: Class-conditioned spatial query
            target_class = scene.instances[0].class_name
            matching = [inst for inst in scene.instances if inst.class_name == target_class]
            inst = max(matching, key=lambda x: x.area_px)
            question = f"In which quadrant is the primary {target_class} defect located?"
            ref_answer = inst.quadrant
            options = ["top-left", "top-right", "bottom-left", "bottom-right", "none"]
            oracle_inputs = {
                "target_class": target_class,
                "instance_id": inst.instance_id,
                "quadrant": inst.quadrant,
                "query_type": "class_specific",
            }
        else:
            # L1, L3, L5: Find largest instance quadrant
            largest_inst = max(scene.instances, key=lambda inst: inst.area_px)
            if difficulty == 1:
                question = "In which quadrant of the surface is the visible defect located?"
            elif difficulty == 5:
                question = "In which quadrant of the component is the largest surface anomaly positioned?"
            else:
                question = "In which quadrant of the surface is the largest visible defect located?"
            ref_answer = largest_inst.quadrant
            options = ["top-left", "top-right", "bottom-left", "bottom-right", "none"]
            oracle_inputs = {
                "largest_instance_id": largest_inst.instance_id,
                "area_px": largest_inst.area_px,
                "centroid_xy": largest_inst.centroid_xy,
                "quadrant": largest_inst.quadrant,
                "query_type": "largest",
            }

        task = {
            "schema_version": "2.0",
            "task_id": task_id,
            "run_id": run_id,
            "image_id": scene.image_id,
            "image_path": f"images/{scene.image_id}.png",
            "image_sha256": scene.image_sha256,
            "family": "manufacturing_defects",
            "task_type": "spatial",
            "difficulty": difficulty,
            "seed": scene.seed,
            "question": question,
            "answer_type": "choice",
            "options": options,
            "validation_status": "accepted",
        }

        key = {
            "task_id": task_id,
            "reference_answer": ref_answer,
            "answer_type": "choice",
            "scoring_rule": {"kind": "canonical_enum_match", "version": "v2"},
            "oracle_inputs": oracle_inputs,
            "reference_method": "centroid_quadrant_geometry_v2",
        }

        return task, key, img

    def _generate_comparison(
        self, scene: DefectScene, difficulty: int, task_id: str, run_id: str, img: np.ndarray
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        # Precondition check: comparison requires at least 2 distinct defects
        if scene.defect_count >= 2:
            inst_a = scene.instances[0]
            inst_b = scene.instances[1]
            cxa, cya = int(inst_a.centroid_xy[0]), int(inst_a.centroid_xy[1])
            cxb, cyb = int(inst_b.centroid_xy[0]), int(inst_b.centroid_xy[1])

            # Draw visible letter labels A and B on the challenge image
            cv2.circle(img, (cxa, cya), 30, (249, 108, 79), 2, cv2.LINE_AA)
            cv2.putText(img, "Defect A", (cxa - 28, cya - 36), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 32, 62), 2, cv2.LINE_AA)
            cv2.putText(img, "Defect A", (cxa - 28, cya - 36), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

            cv2.circle(img, (cxb, cyb), 30, (79, 160, 249), 2, cv2.LINE_AA)
            cv2.putText(img, "Defect B", (cxb - 28, cyb - 36), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 32, 62), 2, cv2.LINE_AA)
            cv2.putText(img, "Defect B", (cxb - 28, cyb - 36), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

            if difficulty == 3:
                question = "Comparing Defect A and Defect B, which defect covers a greater number of surface pixels?"
            elif difficulty == 4:
                question = "Between the two marked surface anomalies (Defect A and Defect B), which has the greater physical extent?"
            elif difficulty == 5:
                question = "Which marked surface defect represents a more severe structural flaw by total surface footprint, Defect A or Defect B?"
            else:
                question = "Which marked defect has the larger surface area, Defect A or Defect B?"

            if inst_a.area_px > inst_b.area_px:
                ref_answer = "Defect A"
            else:
                ref_answer = "Defect B"

            oracle_inputs = {
                "defect_a": {"id": inst_a.instance_id, "area_px": inst_a.area_px},
                "defect_b": {"id": inst_b.instance_id, "area_px": inst_b.area_px},
                "area_diff_ratio": abs(inst_a.area_px - inst_b.area_px) / max(inst_a.area_px, inst_b.area_px),
            }
        else:
            # Malformed comparison precondition - flagged for rejection by validator
            question = "Which marked defect has the larger surface area, Defect A or Defect B?"
            ref_answer = "unanswerable"
            oracle_inputs = {"defect_count": scene.defect_count, "error": "Insufficient instances for pairwise comparison"}

        task = {
            "schema_version": "2.0",
            "task_id": task_id,
            "run_id": run_id,
            "image_id": scene.image_id,
            "image_path": f"images/{scene.image_id}.png",
            "image_sha256": scene.image_sha256,
            "family": "manufacturing_defects",
            "task_type": "comparison",
            "difficulty": difficulty,
            "seed": scene.seed,
            "question": question,
            "answer_type": "choice",
            "options": ["Defect A", "Defect B"],
            "validation_status": "accepted" if scene.defect_count >= 2 else "rejected",
        }

        key = {
            "task_id": task_id,
            "reference_answer": ref_answer,
            "answer_type": "choice",
            "scoring_rule": {"kind": "choice_normalized_match", "version": "v2"},
            "oracle_inputs": oracle_inputs,
            "reference_method": "recomputed_instance_pixel_area_comparison_v2",
        }

        return task, key, img

    def _generate_region(
        self, scene: DefectScene, difficulty: int, task_id: str, run_id: str, img: np.ndarray
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        w, h = scene.width, scene.height

        # Define an explicit rectangular inspection zone in one half of the image
        rx = 35
        ry = 35
        rw = int(w * 0.45)
        rh = int(h * 0.85)

        # Render visible inspection frame on challenge image
        overlay = img.copy()
        cv2.rectangle(overlay, (rx, ry), (rx + rw, ry + rh), (249, 108, 79), -1)
        # 15% opacity tint for inspection zone
        cv2.addWeighted(overlay, 0.15, img, 0.85, 0, img)
        # Solid border and label
        cv2.rectangle(img, (rx, ry), (rx + rw, ry + rh), (249, 108, 79), 2, cv2.LINE_AA)
        cv2.putText(img, "Zone 1", (rx + 8, ry + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 32, 62), 2, cv2.LINE_AA)
        cv2.putText(img, "Zone 1", (rx + 8, ry + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

        # Count defects whose centroid lies inside Zone 1
        inside_count = 0
        inside_ids = []
        for inst in scene.instances:
            cx, cy = inst.centroid_xy
            if rx <= cx <= (rx + rw) and ry <= cy <= (ry + rh):
                inside_count += 1
                inside_ids.append(inst.instance_id)

        if difficulty in [1, 2]:
            # Binary presence question (L1/L2)
            question = "Are there any defects located inside the highlighted 'Zone 1' area?"
            ref_answer = "yes" if inside_count > 0 else "no"
            answer_type = "choice"
            options = ["yes", "no"]
            query_type = "presence"
        elif difficulty == 4:
            # Comparative region question (L4): more defects inside vs outside
            outside_count = scene.defect_count - inside_count
            question = "Are there more defects inside the highlighted 'Zone 1' area than outside it?"
            ref_answer = "yes" if inside_count > outside_count else "no"
            answer_type = "choice"
            options = ["yes", "no"]
            query_type = "compare_outside"
        elif difficulty == 5:
            # L5: Boundary-critical count
            question = "How many defect centroids are contained strictly within the highlighted 'Zone 1' inspection frame?"
            ref_answer = str(inside_count)
            answer_type = "number"
            options = ["0", "1", "2", "3", "4"]
            query_type = "count"
        else:
            # L3: Standard region count
            question = "How many defects are located inside the highlighted 'Zone 1' area?"
            ref_answer = str(inside_count)
            answer_type = "number"
            options = ["0", "1", "2", "3", "4"]
            query_type = "count"

        task = {
            "schema_version": "2.0",
            "task_id": task_id,
            "run_id": run_id,
            "image_id": scene.image_id,
            "image_path": f"images/{scene.image_id}.png",
            "image_sha256": scene.image_sha256,
            "family": "manufacturing_defects",
            "task_type": "region",
            "difficulty": difficulty,
            "seed": scene.seed,
            "question": question,
            "answer_type": answer_type,
            "options": options,
            "validation_status": "accepted",
        }

        key = {
            "task_id": task_id,
            "reference_answer": ref_answer,
            "answer_type": answer_type,
            "scoring_rule": {"kind": "choice_normalized_match" if answer_type == "choice" else "integer_exact_match", "version": "v2"},
            "oracle_inputs": {
                "region_box_xywh": [rx, ry, rw, rh],
                "inside_count": inside_count,
                "inside_instance_ids": inside_ids,
                "query_type": query_type,
            },
            "reference_method": "instance_centroid_inside_region_v2",
        }

        return task, key, img
