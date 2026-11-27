"""Visual Task Factory & VisiProof AI Orchestrator.

Coordinates benchmark generation jobs, independent validation pipelines,
storage persistence, and export bundling for manufacturing quality inspection
and legacy multimodal visual reasoning families.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import shutil
import uuid
from functools import cached_property
from pathlib import Path
from typing import Dict, List, Optional
import cv2
import numpy as np

from .defects.generation import DefectGenerator
from .defects.questions import DefectQuestionFactory
from .defects.validation import IndependentDefectValidator
from .exporter import DatasetExporter
from .schemas import (
    AnswerKeyRecord,
    GenerationSpec,
    RunManifest,
    TaskRecord,
    ValidationCheck,
    ValidationReportRecord,
    public_task_set_sha256,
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

def _write_png(path: Path, pixels: np.ndarray, *, rgb: bool = False) -> str:
    """Persist lossless pixels, verify the file, and hash the encoded artifact."""
    encoded = cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR) if rgb else pixels
    if not cv2.imwrite(str(path), encoded):
        raise OSError(f"Could not write PNG: {path.name}")
    restored = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if restored is None or not np.array_equal(restored, encoded):
        raise OSError(f"PNG pixel verification failed: {path.name}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BenchmarkOrchestrator:
    """Orchestrates generation of benchmark runs."""

    def __init__(self, storage: Optional[BenchmarkStorage] = None):
        self.storage = storage or BenchmarkStorage()
        self.validator = IndependentDefectValidator()

    @cached_property
    def trace_adapter(self):
        from .adapters import TraceTaskAdapter
        return TraceTaskAdapter()

    @cached_property
    def grip_adapter(self):
        from .adapters import GripTaskAdapter
        return GripTaskAdapter()

    @cached_property
    def synthetic_adapter(self):
        from .adapters import SyntheticGroundedAdapter
        return SyntheticGroundedAdapter()

    def generate_run(self, spec: GenerationSpec, run_id: Optional[str] = None) -> RunManifest:
        """Execute a complete generation run based on the given specification."""
        run_id = run_id or f"run_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        run_dir_existed = self.storage.get_run_dir(run_id, create=False).exists()
        run_dir = self.storage.ensure_run_dir(run_id)
        try:
            return self._execute_generation(spec, run_id, run_dir)
        except Exception:
            # Prevent partial failed runs from leaving orphaned artifacts on disk
            if not run_dir_existed:
                shutil.rmtree(run_dir, ignore_errors=True)
            raise

    def _execute_generation(self, spec: GenerationSpec, run_id: str, run_dir: Path) -> RunManifest:
        images_dir = run_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)

        # Private directories for restricted oracle masks & annotations
        private_dir = run_dir / "private"
        masks_dir = private_dir / "masks"
        instances_dir = private_dir / "instances"
        annotations_dir = private_dir / "annotations"
        scenes_dir = private_dir / "scenes"
        substrates_dir = private_dir / "substrates"
        masks_dir.mkdir(parents=True, exist_ok=True)
        instances_dir.mkdir(parents=True, exist_ok=True)
        annotations_dir.mkdir(parents=True, exist_ok=True)
        scenes_dir.mkdir(parents=True, exist_ok=True)
        substrates_dir.mkdir(parents=True, exist_ok=True)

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
            if "comparison" in categories and (classes == ["none"] or max_inst < 2):
                raise ValueError("Comparison requires at least two defects; choose defect classes and max_instances >= 2.")
            task_idx = 1
            image_idx = 1

            while len(task_records) < total_requested:
                img_seed = base_seed + (image_idx * 17)
                img_id = f"img_{image_idx:05d}"
                gen = DefectGenerator(width=res[0], height=res[1], seed=img_seed)

                # Ensure minimum 2 instances when comparison is required
                effective_min = max(2, min_inst) if "comparison" in categories else min_inst
                effective_max = max_inst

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
                mask_hash = _write_png(masks_dir / f"{img_id}.png", scene.binary_mask)
                instance_hash = _write_png(instances_dir / f"{img_id}.png", scene.instance_mask)
                source_hash = _write_png(scenes_dir / f"{img_id}.png", scene.rgb_image, rgb=True)
                substrate_hash = _write_png(substrates_dir / f"{img_id}.png", scene.clean_substrate, rgb=True)

                # Save private annotation JSON
                ann_path = annotations_dir / f"{img_id}.json"
                annotation = scene.to_restricted_record()
                annotation.update({
                    "image_path": f"private/scenes/{img_id}.png",
                    "image_sha256": source_hash,
                    "mask_sha256": mask_hash,
                    "instance_mask_sha256": instance_hash,
                    "clean_substrate_path": f"private/substrates/{img_id}.png",
                    "clean_substrate_sha256": substrate_hash,
                    "image_pixel_sha256": scene.image_sha256,
                    "mask_pixel_sha256": scene.mask_sha256,
                })
                ann_path.write_text(json.dumps(annotation, indent=2), encoding="utf-8")

                # Track classes
                for inst in scene.instances:
                    class_dist[inst.class_name] = class_dist.get(inst.class_name, 0) + 1

                # Generate questions for this scene
                # Rotate across requested categories & difficulty levels
                for category_idx, cat_str in enumerate(categories):
                    if len(task_records) >= total_requested:
                        break

                    # Precondition guard: comparison requires at least 2 defects
                    if cat_str == "comparison" and scene.defect_count < 2:
                        continue

                    task_id = f"{run_id}_t{task_idx:04d}"
                    diff_level = levels[(image_idx - 1 + category_idx) % len(levels)]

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
                    img_sha = _write_png(img_full_path, challenge_img, rgb=True)

                    # Independent validation check (preserve 3-arg contract for validator compatibility)
                    is_valid, report_dict = self.validator.validate_task_and_answer(
                        scene=scene, task=task_dict, key=key_dict
                    )
                    if hasattr(self.validator, "verify_rendered_challenge"):
                        render_ok, render_checks = self.validator.verify_rendered_challenge(
                            scene,
                            task_dict,
                            rendered_image_path=img_full_path,
                            expected_file_sha256=img_sha,
                        )
                        report_dict.setdefault("checks", {}).update(render_checks)
                        is_valid = bool(is_valid and render_ok)
                        report_dict["status"] = "passed" if is_valid else "rejected"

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
                        rejection_codes=[c.name for c in val_checks if not c.passed],
                        validator_version="3.0.0",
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

        if family in ("manufacturing_defects", "defects", "manufacturing"):
            generator_sources = {"visiproof_procedural": "v1", "question_factory": "v3", "independent_validator": "v3"}
        else:
            generator_sources = {
                "trace_commit": "5657d0dd154f385ddc4053a89fc89b103af1a097",
                "grip_commit": "0681023279aec945228b44077ce20332d38fdded",
                "codebased_commit": "174f180175f0063ed0f81cb1690746c437a29fae",
            }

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
        manifest.dataset_sha256 = public_task_set_sha256(task_records)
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
