"""Visual Task Factory & VisiProof AI Orchestrator.

Coordinates benchmark generation jobs, independent validation pipelines,
storage persistence, and export bundling for manufacturing quality inspection
and legacy multimodal visual reasoning families.
"""

from __future__ import annotations

import datetime
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2

from .adapters import GripTaskAdapter, SyntheticGroundedAdapter, TraceTaskAdapter
from .defects.generation import DefectGenerator
from .defects.questions import DefectQuestionFactory, QuestionCategory
from .defects.validation import IndependentDefectValidator
from .defects.surfaces import SurfaceType
from .exporter import DatasetExporter
from .schemas import (
    AnswerKeyRecord,
    GenerationSpec,
    RunManifest,
    TaskRecord,
    ValidationCheck,
    ValidationReportRecord,
)
from .storage import BenchmarkStorage

FAMILY_TASK_TYPES: Dict[str, List[str]] = {
    "manufacturing_defects": [
        "identification",
        "counting",
        "spatial",
        "comparison",
        "region",
    ],
    "charts": [
        "order_statistic_label",
        "maximum_label",
        "minimum_label",
        "order_statistic_value",
    ],
    "gauges": [
        "minimum_scale_value",
        "lower_or_upper_half",
        "needle_value_nearest_tick",
        "danger_zone_status",
        "quarter_range_increase",
    ],
    "synthetic_charts": [
        "count_rows",
        "argmax",
        "argmin",
        "compare",
        "range",
        "threshold_count",
    ],
}

COMMIT_HASHES = {
    "autodefect_cv": "98c5d6d193b6a07393c220bfb5389a86d5608111",
    "industrialdefect_lib": "f2111a58492fd5c7ddad6a021eeaf167dab715b1",
    "mmad": "49db95b39b49acd344c7b915d0b422b09d303102",
}


class BenchmarkOrchestrator:
    """Orchestrates generation of benchmark runs."""

    def __init__(self, storage: Optional[BenchmarkStorage] = None):
        self.storage = storage or BenchmarkStorage()
        self.trace_adapter = TraceTaskAdapter()
        self.grip_adapter = GripTaskAdapter()
        self.synthetic_adapter = SyntheticGroundedAdapter()
        self.validator = IndependentDefectValidator()

    def generate_run(self, spec: GenerationSpec, run_id: Optional[str] = None) -> RunManifest:
        """Execute a complete generation run based on the given specification."""
        run_id = run_id or f"run_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        run_dir = self.storage.get_run_dir(run_id)
        images_dir = run_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)

        # Private directories for restricted oracle masks & annotations
        private_dir = run_dir / "private"
        masks_dir = private_dir / "masks"
        instances_dir = private_dir / "instances"
        annotations_dir = private_dir / "annotations"
        masks_dir.mkdir(parents=True, exist_ok=True)
        instances_dir.mkdir(parents=True, exist_ok=True)
        annotations_dir.mkdir(parents=True, exist_ok=True)

        task_records: List[TaskRecord] = []
        answer_records: List[AnswerKeyRecord] = []
        val_records: List[ValidationReportRecord] = []

        total_requested = spec.count
        family = spec.family.lower()
        base_seed = spec.seed
        current_seed = base_seed

        # Validate task_types if provided
        if spec.task_types:
            if family in FAMILY_TASK_TYPES:
                supported = FAMILY_TASK_TYPES[family]
                invalid = [tt for tt in spec.task_types if tt not in supported]
                if invalid:
                    raise ValueError(
                        f"Unsupported task type(s) {invalid} for family '{family}'. Supported: {supported}"
                    )
            elif family in ("combined", "all"):
                all_supported = [tt for sublist in FAMILY_TASK_TYPES.values() for tt in sublist]
                invalid = [tt for tt in spec.task_types if tt not in all_supported]
                if invalid:
                    raise ValueError(
                        f"Unsupported task type(s) {invalid} for combined family. Supported: {all_supported}"
                    )

        images_count = 0
        class_dist: Dict[str, int] = {}
        task_type_dist: Dict[str, int] = {}

        # -------------------------------------------------------------
        # PRIMARY VISIPROOF DOMAIN: Manufacturing Surface Quality Inspection
        # -------------------------------------------------------------
        if family in ("manufacturing_defects", "defects", "manufacturing"):
            defect_opts = spec.defect_options
            surface = defect_opts.surface if defect_opts else "brushed_steel"
            classes = defect_opts.classes if defect_opts else ["scratch", "crack", "dent", "pitting", "stain"]
            min_inst = defect_opts.min_instances if defect_opts else 1
            max_inst = defect_opts.max_instances if defect_opts else 3
            lighting = defect_opts.lighting if defect_opts else "normal"
            blur = defect_opts.blur if defect_opts else "none"
            res = defect_opts.resolution if (defect_opts and len(defect_opts.resolution) == 2) else [512, 512]
            noise = 0.02 if (not defect_opts or defect_opts.noise == "low") else (0.05 if defect_opts.noise == "medium" else 0.0)

            levels = spec.difficulty_levels or [1, 2, 3, 4, 5]
            categories = spec.task_types or [
                "identification",
                "counting",
                "spatial",
                "comparison",
                "region",
            ]

            q_factory = DefectQuestionFactory(seed=base_seed)
            task_idx = 1
            image_idx = 1

            while len(task_records) < total_requested:
                img_seed = base_seed + (image_idx * 17)
                img_id = f"img_{image_idx:05d}"
                gen = DefectGenerator(width=res[0], height=res[1], seed=img_seed)

                # Ensure minimum 2 instances when comparison is required
                effective_min = 2 if categories == ["comparison"] else min_inst
                effective_max = max(effective_min, max_inst)

                scene = gen.generate_scene(
                    image_id=img_id,
                    surface_type=surface,
                    defect_classes=classes,
                    min_instances=effective_min,
                    max_instances=effective_max,
                    lighting=lighting,
                    noise_level=noise,
                    blur=blur,
                )
                images_count += 1

                # Save private ground truth mask and instance mask
                cv2.imwrite(str(masks_dir / f"{img_id}.png"), scene.binary_mask)
                cv2.imwrite(str(instances_dir / f"{img_id}.png"), scene.instance_mask)

                # Save private annotation JSON
                ann_path = annotations_dir / f"{img_id}.json"
                ann_path.write_text(json.dumps(scene.to_restricted_record(), indent=2), encoding="utf-8")

                # Track classes
                for inst in scene.instances:
                    class_dist[inst.class_name] = class_dist.get(inst.class_name, 0) + 1

                # Generate questions for this scene
                # Rotate across requested categories & difficulty levels
                for cat_str in categories:
                    if len(task_records) >= total_requested:
                        break

                    # Precondition guard: comparison requires at least 2 defects
                    if cat_str == "comparison" and scene.defect_count < 2:
                        continue

                    task_id = f"{run_id}_t{task_idx:04d}"
                    diff_level = levels[(task_idx - 1) % len(levels)]

                    task_dict, key_dict, challenge_img = q_factory.generate_task(
                        scene=scene,
                        category=cat_str,
                        difficulty=diff_level,
                        task_id=task_id,
                        run_id=run_id,
                    )

                    # Save the challenge image (with any rendered visual markers)
                    img_filename = f"{task_id}.png"
                    img_full_path = images_dir / img_filename
                    cv2.imwrite(str(img_full_path), challenge_img)

                    # Calculate SHA-256 of challenge image
                    import hashlib
                    img_sha = hashlib.sha256(challenge_img.tobytes()).hexdigest()

                    # Independent validation check
                    is_valid, report_dict = self.validator.validate_task_and_answer(
                        scene=scene, task=task_dict, key=key_dict
                    )

                    val_checks = []
                    for c_name, c_res in report_dict.get("checks", {}).items():
                        if isinstance(c_res, dict):
                            val_checks.append(ValidationCheck(
                                name=c_name,
                                passed=(c_res.get("status") == "passed"),
                                details=str(c_res)
                            ))
                        elif isinstance(c_res, list):
                            val_checks.append(ValidationCheck(
                                name=c_name,
                                passed=all(item.get("status") == "passed" for item in c_res if isinstance(item, dict)),
                                details=f"{len(c_res)} instance checks evaluated"
                            ))

                    val_record = ValidationReportRecord(
                        task_id=task_id,
                        accepted=is_valid,
                        checks=val_checks,
                        rejection_codes=[] if is_valid else ["validation_rule_failure"],
                        validator_version="2.0.0",
                    )

                    # Create canonical TaskRecord and AnswerKeyRecord
                    task_rec = TaskRecord(
                        schema_version="2.0",
                        task_id=task_id,
                        run_id=run_id,
                        image_id=img_id,
                        family="manufacturing_defects",
                        task_type=cat_str,
                        difficulty=diff_level,
                        seed=img_seed,
                        image_path=f"images/{img_filename}",
                        image_sha256=img_sha,
                        question=task_dict["question"],
                        answer_type=task_dict["answer_type"],
                        options=task_dict.get("options"),
                        evidence_refs=[],
                        validation_status="accepted" if is_valid else "rejected",
                    )

                    oracle_inputs = dict(key_dict.get("oracle_inputs", {}))
                    oracle_inputs["evidence_refs"] = [f"inst_{i.instance_id}" for i in scene.instances]
                    oracle_inputs["instance_count"] = len(scene.instances)
                    oracle_inputs["instances"] = [i.model_dump() for i in scene.instances]

                    ans_rec = AnswerKeyRecord(
                        task_id=task_id,
                        reference_answer=key_dict["reference_answer"],
                        answer_type=key_dict["answer_type"],
                        scoring_rule=key_dict.get("scoring_rule", {"kind": "normalized_exact_match"}),
                        oracle_inputs=oracle_inputs,
                        reference_method=key_dict.get("reference_method", "independent_geometry_v2"),
                    )

                    task_records.append(task_rec)
                    answer_records.append(ans_rec)
                    val_records.append(val_record)
                    task_type_dist[cat_str] = task_type_dist.get(cat_str, 0) + 1
                    task_idx += 1

                image_idx += 1

        # -------------------------------------------------------------
        # LEGACY INTERNAL CAPABILITIES (Charts, Gauges, Synthetic)
        # Preserved for backward compatibility
        # -------------------------------------------------------------
        elif family == "gauges":
            levels = spec.difficulty_levels or [1, 2, 3, 4, 5]
            scene_idx = 0
            while len(task_records) < total_requested:
                scene_seed = current_seed + scene_idx
                results = self.grip_adapter.generate(
                    run_id=run_id,
                    seed=scene_seed,
                    output_images_dir=images_dir,
                    difficulty_levels=levels,
                    task_types=spec.task_types or None,
                )
                scene_idx += 1
                if not results:
                    break
                for t, a, v in results:
                    if len(task_records) < total_requested:
                        task_records.append(t)
                        answer_records.append(a)
                        val_records.append(v)

        elif family == "synthetic_charts":
            levels = spec.difficulty_levels or [1, 2, 3, 4, 5]
            synth_types = spec.task_types or None
            synth_levels = levels
            if synth_types:
                synth_level_map = {
                    "count_rows": 1, "argmax": 2, "argmin": 2,
                    "compare": 3, "range": 4, "threshold_count": 5
                }
                compatible_levels = [synth_level_map[tt] for tt in synth_types if tt in synth_level_map]
                if compatible_levels:
                    if spec.difficulty_levels:
                        overlap = [l for l in spec.difficulty_levels if l in compatible_levels]
                        if not overlap:
                            raise ValueError(
                                f"Requested synthetic task types {synth_types} are incompatible with requested difficulty levels {spec.difficulty_levels}. "
                                f"Compatible difficulty levels: {compatible_levels}."
                            )
                        synth_levels = overlap
                    else:
                        synth_levels = compatible_levels

            for i in range(total_requested):
                inst_seed = current_seed + i
                level = synth_levels[i % len(synth_levels)]
                results = self.synthetic_adapter.generate(
                    run_id=run_id,
                    seed=inst_seed,
                    output_images_dir=images_dir,
                    difficulty=level,
                    task_types=synth_types,
                )
                for t, a, v in results:
                    if len(task_records) < total_requested:
                        task_records.append(t)
                        answer_records.append(a)
                        val_records.append(v)

        elif family == "charts":
            levels = spec.difficulty_levels or [1, 2, 3]
            for i in range(total_requested):
                inst_seed = current_seed + i
                diff = levels[i % len(levels)]
                task_type = spec.task_types[i % len(spec.task_types)] if spec.task_types else "order_statistic_label"
                t, a, v = self.trace_adapter.generate(
                    run_id=run_id,
                    seed=inst_seed,
                    output_images_dir=images_dir,
                    difficulty=diff,
                    task_type=task_type,
                )
                task_records.append(t)
                answer_records.append(a)
                val_records.append(v)

        elif family in ("combined", "all"):
            levels = spec.difficulty_levels or [1, 2, 3, 4, 5]
            active_families = []
            if spec.task_types:
                for fam_name in ["charts", "gauges", "synthetic_charts"]:
                    if any(tt in FAMILY_TASK_TYPES.get(fam_name, []) for tt in spec.task_types):
                        active_families.append(fam_name)
            if not active_families:
                active_families = ["charts", "gauges", "synthetic_charts"]

            k = len(active_families)
            base_count = total_requested // k
            remainder = total_requested % k
            counts = {fam: base_count + (1 if idx < remainder else 0) for idx, fam in enumerate(active_families)}

            if "charts" in active_families:
                trace_types = [tt for tt in spec.task_types if tt in FAMILY_TASK_TYPES["charts"]] if spec.task_types else None
                for i in range(counts["charts"]):
                    inst_seed = current_seed + i
                    diff = levels[i % len(levels)]
                    ttype = trace_types[i % len(trace_types)] if trace_types else "order_statistic_label"
                    t, a, v = self.trace_adapter.generate(
                        run_id=run_id,
                        seed=inst_seed,
                        output_images_dir=images_dir,
                        difficulty=diff,
                        task_type=ttype,
                    )
                    task_records.append(t)
                    answer_records.append(a)
                    val_records.append(v)

            if "gauges" in active_families:
                grip_types = [tt for tt in spec.task_types if tt in FAMILY_TASK_TYPES["gauges"]] if spec.task_types else None
                g_target = counts["gauges"]
                grip_seed = current_seed + 1000
                initial_count = len([t for t in task_records if t.family == "gauges"])
                while len([t for t in task_records if t.family == "gauges"]) - initial_count < g_target:
                    results = self.grip_adapter.generate(
                        run_id=run_id,
                        seed=grip_seed,
                        output_images_dir=images_dir,
                        difficulty_levels=levels,
                        task_types=grip_types or None,
                    )
                    grip_seed += 1
                    if not results:
                        break
                    for t, a, v in results:
                        if len([t for t in task_records if t.family == "gauges"]) - initial_count < g_target:
                            task_records.append(t)
                            answer_records.append(a)
                            val_records.append(v)

            if "synthetic_charts" in active_families:
                synth_types = [tt for tt in spec.task_types if tt in FAMILY_TASK_TYPES["synthetic_charts"]] if spec.task_types else None
                s_target = counts["synthetic_charts"]
                synth_seed = current_seed + 2000
                initial_count = len([t for t in task_records if t.family == "synthetic_charts"])
                while len([t for t in task_records if t.family == "synthetic_charts"]) - initial_count < s_target:
                    diff = levels[len(task_records) % len(levels)]
                    results = self.synthetic_adapter.generate(
                        run_id=run_id,
                        seed=synth_seed,
                        output_images_dir=images_dir,
                        difficulty=diff,
                        task_types=synth_types or None,
                    )
                    synth_seed += 1
                    for t, a, v in results:
                        if len([t for t in task_records if t.family == "synthetic_charts"]) - initial_count < s_target:
                            task_records.append(t)
                            answer_records.append(a)
                            val_records.append(v)

        else:
            raise ValueError(
                f"Unsupported task family: '{family}'. Supported: manufacturing_defects, charts, gauges, synthetic_charts, combined"
            )

        total_accepted = sum(1 for v in val_records if v.accepted)
        total_rejected = sum(1 for v in val_records if not v.accepted)

        # Build accurate family distribution breakdown
        family_distribution: Dict[str, int] = {}
        for t in task_records:
            family_distribution[t.family] = family_distribution.get(t.family, 0) + 1

        artifacts = {
            "tasks": "tasks.jsonl",
            "answer_key": "answer_key.jsonl",
            "validation": "validation.jsonl",
            "manifest": "manifest.json",
            "images_dir": "images/",
            "private_dir": "private/",
        }
        if spec.output_format == "parquet":
            artifacts["tasks_parquet"] = "tasks.parquet"
            artifacts["validation_parquet"] = "validation.parquet"
            artifacts["answer_key_parquet"] = "answer_key.parquet"

        generator_sources = dict(COMMIT_HASHES)
        generator_sources["trace_commit"] = TraceTaskAdapter.COMMIT_SHA
        generator_sources["grip_commit"] = GripTaskAdapter.COMMIT_SHA
        generator_sources["codebased_commit"] = SyntheticGroundedAdapter.COMMIT_SHA

        manifest = RunManifest(
            run_id=run_id,
            pipeline_version="2.0.0",
            created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            generator_sources=generator_sources,
            total_generated=len(task_records),
            total_accepted=total_accepted,
            total_rejected=total_rejected,
            images_generated=images_count if images_count > 0 else len(task_records),
            questions_generated=len(task_records),
            family_distribution=family_distribution,
            class_distribution=class_dist,
            task_type_distribution=task_type_dist,
            artifacts=artifacts,
            config=spec.model_dump(),
        )

        # 1. Export artifact files to filesystem
        DatasetExporter.export_run_artifacts(
            run_dir=run_dir,
            manifest=manifest,
            tasks=task_records,
            answers=answer_records,
            validations=val_records,
            output_format=spec.output_format,
        )

        # 2. Persist to SQLite
        self.storage.save_run(
            manifest=manifest,
            tasks=task_records,
            answers=answer_records,
            validations=val_records,
        )

        return manifest
