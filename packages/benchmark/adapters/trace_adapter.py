"""Bar Chart Task Adapter for VisiProof AI.

Provides scoped, safe task creation for bar chart benchmark tasks with dynamic task-type
selection, genuine difficulty progression, typed answers, and strong evidence validation.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageStat

# Prefer installed trace-tasks dependency; fall back to local research/trace/src only if present
try:
    from trace_tasks.tasks.registry import create_task
except ImportError:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
    CHART_SRC = PROJECT_ROOT / "research" / "trace" / "src"
    if CHART_SRC.exists() and str(CHART_SRC) not in sys.path:
        sys.path.insert(0, str(CHART_SRC))
    from trace_tasks.tasks.registry import create_task
from ..schemas import AnswerKeyRecord, TaskRecord, ValidationCheck, ValidationReportRecord


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 digest of a binary file."""
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class TraceTaskAdapter:
    """Adapter for benchmark chart tasks with typed answers and real difficulty scaling."""

    SUPPORTED_TASKS = {
        "order_statistic_label": "task_charts__single_series__order_statistic_label",
        "maximum_label": "task_charts__single_series__order_statistic_label",
        "minimum_label": "task_charts__single_series__order_statistic_label",
        "order_statistic_value": "task_charts__single_series__order_statistic_value",
    }

    COMMIT_SHA = "5657d0dd154f385ddc4053a89fc89b103af1a097"
    VERSION = "trace_adapter_v3"

    def __init__(self, task_type: str = "order_statistic_label"):
        if task_type not in self.SUPPORTED_TASKS:
            task_type = "order_statistic_label"
        self.task_type = task_type
        self.trace_task_id = self.SUPPORTED_TASKS[task_type]

    def _get_params_for_difficulty(self, difficulty: int, task_type: str) -> Dict[str, Any]:
        """Derive chart generation parameters that enforce genuine difficulty complexity."""
        level = max(1, min(5, difficulty))

        # Complexity scaling: bar count increases with difficulty level
        count_map = {
            1: (5, 6),     # 5-6 bars: small series, easily readable
            2: (7, 9),     # 7-9 bars: standard series
            3: (10, 13),   # 10-13 bars: moderate cognitive load
            4: (14, 17),   # 14-17 bars: high cognitive load
            5: (18, 22),   # 18-22 bars: dense, complex comparison
        }
        min_c, max_c = count_map[level]

        params: Dict[str, Any] = {
            "mark_count_min": min_c,
            "mark_count_max": max_c,
        }

        # Query and ranking parameters
        if task_type in ("maximum_label", "minimum_label"):
            # Pinned TRACE cannot construct rank 1; reuse its supported scene and derive the extremum below.
            params["query_id"] = "median_order_statistic_label"
            params["scene_variant"] = "bar"
        elif task_type == "order_statistic_value":
            params["query_id"] = "median_order_statistic_value"
        else:
            # Standard order statistic label (median)
            params["query_id"] = "median_order_statistic_label"

        return params

    def generate(
        self,
        run_id: str,
        seed: int,
        output_images_dir: Path,
        difficulty: int = 2,
        task_type: Optional[str] = None,
    ) -> Tuple[TaskRecord, AnswerKeyRecord, ValidationReportRecord]:
        """Generate one deterministic chart task instance with typed answer and verification."""
        active_task_type = task_type or self.task_type
        if active_task_type not in self.SUPPORTED_TASKS:
            active_task_type = "order_statistic_label"

        task_id_trace = self.SUPPORTED_TASKS[active_task_type]
        task = create_task(task_id_trace)

        params = self._get_params_for_difficulty(difficulty, active_task_type)
        output = task.generate(instance_seed=seed, params=params, max_attempts=5)
        question, raw_ans, ann_val = output.prompt, output.answer_gt.value, output.annotation_gt.value
        oracle_extras = {}
        if active_task_type in ("maximum_label", "minimum_label"):
            marks = [entity["attrs"] for entity in output.trace_payload["scene_ir"]["entities"]
                     if entity["entity_type"] == "bar"]
            target_value = (max if active_task_type == "maximum_label" else min)(mark["value"] for mark in marks)
            selected = [mark for mark in marks if mark["value"] == target_value]
            if len(selected) != 1:
                raise ValueError("Extremum question requires one unique maximum/minimum label")
            raw_ans, ann_val = selected[0]["label"], selected[0]["mark_center_px"]
            order = "highest" if active_task_type == "maximum_label" else "lowest"
            question = f"Identify the label of the bar with the 1st-{order} distinct displayed value. Answer with the exact visible label."
            oracle_extras = {"values_by_label": {mark["label"]: mark["value"] for mark in marks},
                             "source_query_id": params["query_id"]}

        canonical_task_id = f"{run_id}_trace_{seed:04d}_L{difficulty}"
        output_images_dir.mkdir(parents=True, exist_ok=True)
        img_filename = f"{canonical_task_id}.png"
        img_path = output_images_dir / img_filename
        output.image.save(img_path, format="PNG")
        img_sha256 = compute_sha256(img_path)

        # Independent Validation Pipeline
        checks: List[ValidationCheck] = []

        # 1. Image dimensions and non-blank render check
        res_ok = output.image.width >= 512 and output.image.height >= 384
        stat = ImageStat.Stat(output.image.convert("L"))
        has_content = stat.stddev[0] > 10.0  # Image must have non-trivial visual variation
        img_valid = res_ok and has_content
        checks.append(ValidationCheck(
            name="rendered_image_valid",
            passed=img_valid,
            details=f"Resolution: {output.image.size}, pixel stddev: {stat.stddev[0]:.2f}",
        ))

        # 2. Annotation coordinate bounds check
        ann_valid = False
        mark_pixel_contrast_ok = False
        if isinstance(ann_val, (list, tuple)) and len(ann_val) == 2:
            x, y = float(ann_val[0]), float(ann_val[1])
            ann_valid = (0 <= x <= output.image.width) and (0 <= y <= output.image.height)

            # Check that evidence mark pixel differs from white background (255, 255, 255)
            ix, iy = int(round(x)), int(round(y))
            if 0 <= ix < output.image.width and 0 <= iy < output.image.height:
                rgb = output.image.getpixel((ix, iy))[:3]
                # Non-white pixel indicates mark/bar/dot present at annotated coordinates
                mark_pixel_contrast_ok = any(c < 240 for c in rgb)

        checks.append(ValidationCheck(
            name="annotation_coordinate_in_bounds",
            passed=ann_valid,
            details=f"Point: {ann_val} within image bounds [0, 0, {output.image.width}, {output.image.height}]",
        ))

        checks.append(ValidationCheck(
            name="evidence_mark_pixel_grounded",
            passed=mark_pixel_contrast_ok,
            details="Mark pixel coordinates align with visible chart rendering" if mark_pixel_contrast_ok else "Mark coordinates do not overlap rendered ink",
        ))

        # 3. Typed Ground truth answer validation
        ans_str = str(raw_ans).strip()
        ans_type = "number" if isinstance(raw_ans, (int, float)) or active_task_type == "order_statistic_value" else "label"
        ans_valid = len(ans_str) > 0
        checks.append(ValidationCheck(
            name="answer_ground_truth_present",
            passed=ans_valid,
            details=f"Ground truth answer present (type: {ans_type})",
        ))

        # 4. Prompt text valid & non-empty
        prompt_valid = len(question.strip()) > 10
        checks.append(ValidationCheck(
            name="prompt_text_valid",
            passed=prompt_valid,
            details=f"Prompt length: {len(question)} characters",
        ))

        accepted = all(c.passed for c in checks)
        rejection_codes = [c.name for c in checks if not c.passed]

        task_rec = TaskRecord(
            schema_version="1.0",
            task_id=canonical_task_id,
            run_id=run_id,
            family="charts",
            task_type=active_task_type,
            difficulty=difficulty,
            seed=seed,
            image_path=f"images/{img_filename}",
            image_sha256=img_sha256,
            question=question,
            answer_type=ans_type,
            evidence_refs=["statistic_mark_point"],
            validation_status="accepted" if accepted else "rejected",
        )

        ans_rec = AnswerKeyRecord(
            task_id=canonical_task_id,
            reference_answer=ans_str,
            answer_type=ans_type,
            scoring_rule={"kind": "normalized_exact_match" if ans_type == "label" else "exact_numeric"},
            oracle_inputs={
                "task_type": active_task_type,
                "annotation_point": ann_val,
                "trace_task_id": task_id_trace,
                "difficulty_level": difficulty,
                **oracle_extras,
            },
            reference_method="trace_scene_extremum_v3" if oracle_extras else "trace_deterministic_scene_v2",
        )

        val_rec = ValidationReportRecord(
            task_id=canonical_task_id,
            accepted=accepted,
            checks=checks,
            rejection_codes=rejection_codes,
            validator_version=self.VERSION,
        )

        return task_rec, ans_rec, val_rec
