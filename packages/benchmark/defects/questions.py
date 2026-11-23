"""Deterministic, image-grounded questions with private query specifications."""

from __future__ import annotations

import hashlib
from enum import Enum
from typing import Any, Dict, Tuple

import cv2
import numpy as np

from .annotations import DefectScene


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


CLASSES = ["scratch", "crack", "dent", "pitting", "stain", "none"]
QUADRANTS = ["top-left", "top-right", "bottom-left", "bottom-right", "none"]
ZONE_RULE = " Zone membership uses the defect center; the right and bottom boundaries are excluded."


def inspection_zone(width: int, height: int) -> list[int]:
    """Visible left-side zone with half-open pixel bounds."""
    inset = max(3, min(width, height) // 16)
    return [inset, inset, width // 2 - inset, height - 2 * inset]


def question_contract(category: str, difficulty: int, width: int, height: int,
                      target_class: str) -> Tuple[str, Dict[str, Any], str, list[str] | None]:
    """Wording/query grammar only: the validator computes answers separately."""
    zone = inspection_zone(width, height)
    specs = {
        "counting": [
            ("How many distinct defects are visible on the surface?", "all"),
            ("How many defect centers lie in the upper half of the surface?", "upper"),
            ("How many defect centers lie in the top-left quadrant?", "top-left"),
            (f"How many '{target_class}' defects are visible on the surface?", "class"),
            (f"How many '{target_class}' defect centers lie inside highlighted Zone 1?", "class_zone"),
        ],
        "identification": [
            ("What type of defect is indicated by Target A? Answer 'none' if the surface is defect-free.", "target"),
            ("What type of defect has the largest visible surface footprint? Answer 'none' if absent.", "largest"),
            ("What type of defect has the smallest visible surface footprint? Answer 'none' if absent.", "smallest"),
            ("What type is the largest defect whose center lies in the upper half? Answer 'none' if absent.", "largest_upper"),
            ("What type is the largest defect whose center lies inside highlighted Zone 1? Answer 'none' if absent.", "largest_zone"),
        ],
        "spatial": [
            ("In which quadrant does the center of Target A lie? Answer 'none' if absent.", "target_quadrant"),
            ("Does the center of Target A lie in the upper half or lower half? Answer 'none' if absent.", "target_half"),
            ("In which quadrant does the center of the largest defect lie? Answer 'none' if absent.", "largest_quadrant"),
            (f"In which quadrant does the center of the largest '{target_class}' defect lie? Answer 'none' if absent.", "class_quadrant"),
            ("In which quadrant is the largest defect whose center lies inside highlighted Zone 1? Answer 'none' if absent.", "zone_quadrant"),
        ],
        "comparison": [
            ("Which marked defect has the larger surface area, Defect A or Defect B?", "larger"),
            ("Which marked defect has the smaller surface area, Defect A or Defect B?", "smaller"),
            ("Which marked defect's center is closer to the top edge, Defect A or Defect B?", "higher"),
            ("Is Defect A both larger in surface area and closer to the top edge than Defect B?", "larger_and_higher"),
            ("Which marked defect has more surface area inside highlighted Zone 1, Defect A or Defect B?", "zone_area"),
        ],
        "region": [
            ("Are any defect centers inside the highlighted Zone 1?", "presence"),
            ("How many defect centers lie inside the highlighted Zone 1?", "count"),
            (f"How many '{target_class}' defect centers lie inside highlighted Zone 1?", "class_count"),
            ("Are more defect centers inside highlighted Zone 1 than outside it?", "more_inside"),
            (f"How many '{target_class}' defect centers are both inside Zone 1 and in the upper half?", "class_upper_count"),
        ],
    }
    question, operation = specs[category][difficulty - 1]
    query: Dict[str, Any] = {"operation": operation}
    if operation in ("class", "class_zone", "class_quadrant", "class_count", "class_upper_count"):
        query["target_class"] = target_class
    if category == "region" or operation in ("class_zone", "largest_zone", "zone_quadrant", "zone_area"):
        query["region_box_xywh"] = zone
        question += ZONE_RULE
    if category == "counting" or (category == "region" and difficulty in (2, 3, 5)):
        return question, query, "number", None
    if category == "identification":
        return question, query, "label", CLASSES.copy()
    if category == "spatial":
        return question, query, "choice", ["upper half", "lower half", "none"] if difficulty == 2 else QUADRANTS.copy()
    if (category == "comparison" and difficulty == 4) or category == "region":
        return question, query, "boolean", ["yes", "no"]
    return question, query, "choice", ["Defect A", "Defect B"]


class DefectQuestionFactory:
    """Create questions without model calls or mutation of the source scene."""

    def __init__(self, seed: int = 42):
        self.seed = seed

    def reseed(self, seed: int) -> None:
        self.seed = seed

    def generate_task(self, scene: DefectScene, category: QuestionCategory | str,
                      difficulty: int = 1, task_id: str = "task_001",
                      run_id: str = "run_001") -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        category = QuestionCategory(category).value
        if isinstance(difficulty, bool) or not isinstance(difficulty, int) or difficulty not in range(1, 6):
            raise ValueError("Difficulty must be an integer from 1 to 5")
        if (not isinstance(scene.rgb_image, np.ndarray) or scene.rgb_image.dtype != np.uint8
                or scene.rgb_image.shape != (scene.height, scene.width, 3)
                or not isinstance(scene.instance_mask, np.ndarray)
                or scene.instance_mask.shape != (scene.height, scene.width)):
            raise ValueError("Invalid scene image or instance mask dimensions")
        if any(inst.class_name not in CLASSES[:-1] for inst in scene.instances):
            raise ValueError("Unsupported defect class")
        items = []
        for inst in scene.instances:
            ys, xs = np.nonzero(scene.instance_mask == inst.mask_value)
            if not len(xs):
                raise ValueError("An annotated instance has no mask pixels")
            items.append({"class": inst.class_name, "mask_value": inst.mask_value,
                          "area": len(xs), "cx": float(xs.mean()), "cy": float(ys.mean())})
        target_class = items[0]["class"] if items else "scratch"
        question, query, answer_type, options = question_contract(
            category, difficulty, scene.width, scene.height, target_class)
        image = scene.rgb_image.copy()
        protected = scene.instance_mask > 0
        occupied = protected.copy()
        annotations_visible = True
        if "region_box_xywh" in query:
            x, y, w, h = query["region_box_xywh"]
            cv2.rectangle(image, (x, y), (x + w, y + h), (255, 115, 25), 1)
            image[protected] = scene.rgb_image[protected]
            annotations_visible &= self._mark(image, {"cx": x, "cy": y}, "Zone 1", occupied)
        if category in ("identification", "spatial") and query["operation"].startswith("target") and items:
            annotations_visible &= self._mark(image, items[0], "Target A", occupied)
        if category == "comparison":
            for item, label in zip(items[:2], ("Defect A", "Defect B")):
                annotations_visible &= self._mark(image, item, label, occupied)

        selected = items
        operation = query["operation"]
        if "target_class" in query:
            selected = [i for i in selected if i["class"] == query["target_class"]]
        if "region_box_xywh" in query:
            x, y, w, h = query["region_box_xywh"]
            selected = [i for i in selected if x <= i["cx"] < x + w and y <= i["cy"] < y + h]
        if operation in ("upper", "largest_upper", "class_upper_count"):
            selected = [i for i in selected if i["cy"] < scene.height / 2]
        if operation == "top-left":
            selected = [i for i in selected if i["cx"] < scene.width / 2 and i["cy"] < scene.height / 2]

        rejected = not annotations_visible
        if category == "counting":
            answer = str(len(selected))
        elif category in ("identification", "spatial"):
            if operation.startswith("target"):
                chosen = items[0] if items else None
            else:
                ranked = sorted(selected, key=lambda i: i["area"], reverse=operation != "smallest")
                chosen = ranked[0] if ranked else None
                if len(ranked) > 1:
                    rejected |= abs(ranked[0]["area"] - ranked[1]["area"]) / max(ranked[0]["area"], ranked[1]["area"]) < 0.05
            if chosen is None:
                answer = "none"
            elif category == "identification":
                answer = chosen["class"]
            elif operation == "target_half":
                answer = "upper half" if chosen["cy"] < scene.height / 2 else "lower half"
            else:
                answer = ("top" if chosen["cy"] < scene.height / 2 else "bottom") + "-" + ("left" if chosen["cx"] < scene.width / 2 else "right")
        elif category == "comparison":
            if len(items) < 2:
                answer, rejected = "unanswerable", True
            else:
                a, b = items[:2]
                va, vb = a["area"], b["area"]
                if operation == "higher":
                    va, vb = scene.height - a["cy"], scene.height - b["cy"]
                elif operation == "zone_area":
                    x, y, w, h = query["region_box_xywh"]
                    region = scene.instance_mask[y:y + h, x:x + w]
                    va, vb = [int(np.count_nonzero(region == i["mask_value"])) for i in (a, b)]
                rejected |= (abs(va - vb) / max(va, vb) if max(va, vb) else 0) < 0.05
                if operation == "larger_and_higher":
                    answer = "yes" if a["area"] > b["area"] and a["cy"] < b["cy"] else "no"
                    rejected |= abs(a["cy"] - b["cy"]) < 2
                else:
                    winner_a = va < vb if operation == "smaller" else va > vb
                    answer = "Defect A" if winner_a else "Defect B"
        elif operation == "presence":
            answer = "yes" if selected else "no"
        elif operation == "more_inside":
            answer = "yes" if len(selected) > len(items) - len(selected) else "no"
        else:
            answer = str(len(selected))
        task = {"schema_version": "2.0", "task_id": task_id, "run_id": run_id,
                "image_id": scene.image_id, "image_path": f"images/{task_id}.png",
                "image_sha256": hashlib.sha256(image.tobytes()).hexdigest(),
                "family": "manufacturing_defects", "task_type": category,
                "difficulty": difficulty, "seed": scene.seed, "question": question,
                "answer_type": answer_type, "options": options, "evidence_refs": [],
                "validation_status": "rejected" if rejected else "accepted"}
        key = {"task_id": task_id, "reference_answer": answer, "answer_type": answer_type,
               "scoring_rule": {"kind": "exact_numeric" if answer_type == "number" else "normalized_exact_match"},
               "oracle_inputs": query, "reference_method": "synthetic_mask_geometry_v3"}
        return task, key, image

    @staticmethod
    def _mark(image: np.ndarray, item: Dict[str, Any], text: str, occupied: np.ndarray) -> bool:
        """Place a readable caption in free space without covering any specimen pixel."""
        height, width = image.shape[:2]
        cx, cy = int(round(item["cx"])), int(round(item["cy"]))
        scale = max(0.25, min(0.45, width / 700))
        (tw, th), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        bw, bh = tw + 6, th + baseline + 6
        candidates = [(cx + 9, cy - bh - 9), (cx - bw - 9, cy - bh - 9),
                      (cx + 9, cy + 9), (cx - bw - 9, cy + 9)]
        candidates.extend((x, y) for y in range(1, height - bh, max(8, bh))
                          for x in range(1, width - bw, max(8, bw // 2)))
        for x, y in candidates:
            if x < 1 or y < 1 or x + bw >= width or y + bh >= height or occupied[y:y + bh, x:x + bw].any():
                continue
            preserved = image[occupied].copy()
            endpoint = (max(x, min(cx, x + bw - 1)), max(y, min(cy, y + bh - 1)))
            cv2.line(image, (cx, cy), endpoint, (255, 100, 20), 1)
            image[occupied] = preserved
            cv2.rectangle(image, (x, y), (x + bw - 1, y + bh - 1), (255, 255, 255), -1)
            cv2.putText(image, text, (x + 3, y + th + 3), cv2.FONT_HERSHEY_SIMPLEX,
                        scale, (100, 25, 0), 1, cv2.LINE_AA)
            occupied[y:y + bh, x:x + bw] = True
            return True
        return False
