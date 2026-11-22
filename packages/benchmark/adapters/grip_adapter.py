"""Gauge Task Adapter for VisiProof AI.

Integrates analog gauge reading benchmarks with 5-level difficulty progression:
- L1: Minimum scale value
- L2: Lower or upper half classification
- L3: Needle value rounded to nearest tick mark
- L4: Danger zone status & threshold excess
- L5: Extrapolative +25% scale increase projection
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Ensure gauge generator is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
GAUGE_DIR = PROJECT_ROOT / "research" / "grip" / "Dataset" / "gauge_reading_dataset_3000"
if str(GAUGE_DIR) not in sys.path:
    sys.path.insert(0, str(GAUGE_DIR))

from generate_gauge_reading_dataset import make_scene, render as render_gauge
from .grip_validator import GripValidationAdapter
from ..schemas import AnswerKeyRecord, TaskRecord, ValidationReportRecord


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 digest of a binary file."""
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class GripTaskAdapter:
    """Adapter for multi-level gauge reasoning tasks."""

    COMMIT_SHA = "0681023279aec945228b44077ce20332d38fdded"
    VERSION = "grip_adapter_v2"

    SUPPORTED_TASK_TYPES = [
        "minimum_scale_value",
        "lower_or_upper_half",
        "needle_value_nearest_tick",
        "danger_zone_status",
        "quarter_range_increase",
    ]

    def __init__(self):
        pass

    def generate(
        self,
        run_id: str,
        seed: int,
        output_images_dir: Path,
        difficulty_levels: Optional[List[int]] = None,
        task_types: Optional[List[str]] = None,
    ) -> List[Tuple[TaskRecord, AnswerKeyRecord, ValidationReportRecord]]:
        """Generate gauge tasks for specified difficulty levels and optional task type filters."""
        if not difficulty_levels:
            difficulty_levels = [1, 2, 3, 4, 5]

        scene = make_scene(seed)
        canonical_stem = f"{run_id}_grip_gauge_{seed:04d}"
        output_images_dir.mkdir(parents=True, exist_ok=True)
        img_filename = f"{canonical_stem}.png"
        img_path = output_images_dir / img_filename

        # Render 600x600 gauge dial
        render_gauge(scene, img_path)
        img_sha256 = compute_sha256(img_path)

        results: List[Tuple[TaskRecord, AnswerKeyRecord, ValidationReportRecord]] = []

        # Iterate questions and filter by requested difficulty levels and task types
        for q in scene["questions"]:
            level = q["difficulty_level"]
            qtype = q["question_type"]

            if level not in difficulty_levels:
                continue

            if task_types and qtype not in task_types:
                continue

            canonical_task_id = f"{canonical_stem}_L{level}"

            # Independent validation via GripValidationAdapter
            accepted, checks, rejection_codes = GripValidationAdapter.validate_task(
                image_path=img_path,
                scene=scene,
                question=q,
            )

            # Assign canonical answer type and scoring rule
            if qtype in ("minimum_scale_value", "needle_value_nearest_tick"):
                answer_type = "number"
                scoring_rule = {"kind": "exact_numeric", "mode": "exact"}
            elif qtype == "lower_or_upper_half":
                answer_type = "label"
                scoring_rule = {"kind": "normalized_exact_match"}
            else:
                answer_type = "string"
                scoring_rule = {"kind": "compound_match"}

            task_rec = TaskRecord(
                schema_version="1.0",
                task_id=canonical_task_id,
                run_id=run_id,
                family="gauges",
                task_type=qtype,
                difficulty=level,
                seed=seed,
                image_path=f"images/{img_filename}",
                image_sha256=img_sha256,
                question=q["question_text"],
                answer_type=answer_type,
                evidence_refs=["gauge_dial", "needle_tip", "scale_ticks"],
                validation_status="accepted" if accepted else "rejected",
            )

            ans_rec = AnswerKeyRecord(
                task_id=canonical_task_id,
                reference_answer=str(q["ground_truth"]),
                answer_type=answer_type,
                scoring_rule=scoring_rule,
                oracle_inputs={
                    "needle_value": str(scene.get("needle_value")),
                    "minimum_value": str(scene.get("minimum_value")),
                    "maximum_value": str(scene.get("maximum_value")),
                    "danger_zone_threshold": str(scene.get("danger_zone_threshold_fraction")),
                    "needle_angle_degrees": scene.get("needle_angle_degrees"),
                },
                reference_method="grip_exact_rational_geometry_v2",
            )

            val_rec = ValidationReportRecord(
                task_id=canonical_task_id,
                accepted=accepted,
                checks=checks,
                rejection_codes=rejection_codes,
                validator_version=GripValidationAdapter.VERSION,
            )

            results.append((task_rec, ans_rec, val_rec))

        return results
