"""Canonical Pydantic v2 schemas for VisiProof AI (DATA_SCHEMA.md v2).

Ensures complete type validation and physical separation between public task records
and privileged reference answer keys.
"""

from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, computed_field, field_validator

PUBLIC_VALIDATION_CODES = frozenset("""mask_shape_alignment mask_values_binary mask_instance_alignment
    instance_labels_match component_count_match render_mask_alignment instances scene_integrity question_contract
    question_visibility region_boundary_margin half_boundary_margin quadrant_boundary_margin unique_extremum
    spatial_boundary_margin comparison_precondition ambiguity_tie_check answer_recomputation
    rendered_chart_file_valid operands_visible_in_chart numerical_bars_visible_and_positive independent_data_recomputation
    rendered_image_valid rendered_image_hash_match defect_evidence_unobscured region_overlay_geometry
    marker_annotations_visible marker_coordinate_grounding annotation_text_readability
    annotation_coordinate_in_bounds evidence_mark_pixel_grounded answer_ground_truth_present
    prompt_text_valid image_file_exists image_file_missing rendered_pixel_needle_geometry
    independent_geometric_answer_recomputation non_empty_prompt""".split())


def public_validation_code(code: Any) -> str:
    return code if isinstance(code, str) and code in PUBLIC_VALIDATION_CODES else "other_validation_failure"


def evaluation_mode(is_mock: Optional[bool], provider_id: str, successful_requests: int) -> str:
    """Only label proven real-provider successes as live evidence."""
    if is_mock is True:
        return "simulated"
    if is_mock is False and provider_id in {"openrouter", "openai", "groq", "gemini"} and successful_requests > 0:
        return "live"
    return "unverified"


def public_task_set_sha256(tasks: List[TaskRecord]) -> str:
    """Hash public task content independently of artifact location and input order."""
    records = [task.to_public_safe().model_dump(exclude={"image_path", "schema_version"})
               for task in sorted(tasks, key=lambda task: task.task_id)]
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False).encode("utf-8")).hexdigest()


def public_run_metadata(record: Dict[str, Any]) -> Dict[str, Any]:
    """Keep renderer choices and fixed instance counts in reviewer storage."""
    allowed = {"run_id", "status", "pipeline_version", "family", "total_generated", "total_accepted", "total_rejected",
               "created_at", "difficulty_distribution", "images_generated", "questions_generated", "family_distribution",
               "task_type_distribution", "dataset_version", "dataset_sha256", "dataset_hash_scope", "generator_sources",
               "export_scope", "exported_tasks", "exported_task_set_sha256", "exported_task_hash_scope"}
    result = {key: value for key, value in record.items() if key in allowed}
    result["config"] = {k: v for k, v in record.get("config", {}).items()
                        if k in {"family", "task_types", "difficulty_levels", "count", "seed", "output_format"}}
    result["artifacts"] = {k: v for k, v in record.get("artifacts", {}).items()
                           if k in {"tasks", "tasks_parquet", "validation", "validation_parquet", "manifest", "images_dir"}}
    if "generator_sources" in result:
        result["generator_sources"] = {key: value for key, value in result["generator_sources"].items()
            if key in {"visiproof_procedural", "question_factory", "independent_validator", "trace_commit", "grip_commit", "codebased_commit"}}
    return result


class DefectOptions(BaseModel):
    """Configuration options for manufacturing defect generation."""
    surface: Literal["brushed_steel", "milled_aluminum", "ceramic_tile", "galvanized_steel"] = Field(default="brushed_steel", description="Surface substrate type")
    classes: List[str] = Field(
        default_factory=lambda: ["scratch", "crack", "dent", "pitting", "stain"],
        description="Enabled defect classes"
    )
    min_instances: int = Field(default=1, ge=0, le=10, description="Minimum defects per image")
    max_instances: int = Field(default=3, ge=0, le=10, description="Maximum defects per image")
    resolution: List[int] = Field(default_factory=lambda: [512, 512], description="[width, height] in pixels")
    lighting: Literal["normal", "dim", "harsh", "specular"] = Field(default="normal", description="Lighting condition")
    blur: Literal["none", "gaussian", "slight", "medium", "heavy", "motion"] = Field(default="none", description="Blur condition")
    noise: Literal["none", "low", "medium"] = Field(default="low", description="Noise level")

    @field_validator("resolution")
    @classmethod
    def validate_resolution(cls, v: List[int]) -> List[int]:
        if not isinstance(v, (list, tuple)) or len(v) != 2:
            raise ValueError("Resolution must be a list of two positive integers [width, height]")
        w, h = v[0], v[1]
        if isinstance(w, bool) or isinstance(h, bool) or not isinstance(w, int) or not isinstance(h, int):
            raise ValueError("Resolution dimensions must be integers")
        if w < 64 or h < 64:
            raise ValueError(f"Resolution dimensions too small: [{w}, {h}]. Minimum allowed is 64x64.")
        if w > 2048 or h > 2048:
            raise ValueError(f"Resolution dimensions exceed safe limits: [{w}, {h}]. Maximum allowed dimension is 2048.")
        if w * h > 2048 * 2048:
            raise ValueError(f"Total image pixels ({w * h}) exceed maximum allowed bound of 4,194,304 pixels.")
        return [w, h]

    @field_validator("classes")
    @classmethod
    def validate_classes(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("At least one defect class must be enabled")
        valid_classes = {"scratch", "crack", "dent", "pitting", "stain", "none"}
        sanitized = []
        for c in v:
            c_low = str(c).lower().strip()
            if c_low not in valid_classes:
                raise ValueError(f"Unsupported defect class '{c}'. Supported classes are {sorted(list(valid_classes))}")
            sanitized.append(c_low)
        return sanitized

    @field_validator("max_instances")
    @classmethod
    def validate_instance_bounds(cls, v: int, info) -> int:
        min_inst = info.data.get("min_instances", 0)
        if v < min_inst:
            raise ValueError(f"max_instances ({v}) cannot be less than min_instances ({min_inst})")
        return v


class GenerationSpec(BaseModel):
    """Specification for benchmark generation job."""
    family: str = Field(
        default="manufacturing_defects",
        description="Target task family: manufacturing_defects (primary), charts, gauges, synthetic_charts, combined"
    )
    task_types: List[str] = Field(
        default_factory=list,
        description="List of task types / question categories to include (e.g. identification, counting, spatial, comparison, region)"
    )
    difficulty_levels: List[int] = Field(default_factory=lambda: [1, 2, 3], description="Difficulty levels 1-5")
    count: int = Field(default=10, ge=1, le=100, description="Total number of tasks to generate")
    seed: int = Field(default=42, ge=0, description="Seed for deterministic reproducibility")
    output_format: Literal["jsonl", "parquet"] = Field(default="jsonl", description="Export format")
    defect_options: Optional[DefectOptions] = Field(default=None, description="Detailed defect generation settings")

    @field_validator("difficulty_levels")
    @classmethod
    def validate_difficulties(cls, v: List[int]) -> List[int]:
        if not v:
            raise ValueError("At least one difficulty level must be specified")
        for level in v:
            if not (1 <= level <= 5):
                raise ValueError(f"Difficulty level must be between 1 and 5, got {level}")
        return sorted(list(set(v)))


class TaskRecord(BaseModel):
    """Public task record sent to human evaluators and vision-language models.

    CRITICAL SECURITY INVARIANT: Must NEVER contain ground-truth reference answers,
    oracle calculation inputs, or hidden hints.
    """
    schema_version: str = Field(default="2.0", description="Schema specification version")
    task_id: str = Field(..., description="Unique stable task identifier")
    run_id: str = Field(..., description="Benchmark generation run identifier")
    image_id: Optional[str] = Field(default=None, description="Underlying image identifier")
    family: str = Field(..., description="Visual task family: manufacturing_defects, charts, gauges, etc.")
    task_type: str = Field(..., description="Specific task type or question category")
    difficulty: int = Field(..., ge=1, le=5, description="Difficulty level 1-5")
    seed: int = Field(..., description="Instance generation seed")
    image_path: str = Field(..., description="Relative path to generated image file")
    image_sha256: str = Field(..., min_length=64, max_length=64, description="SHA-256 cryptographic hash of image")
    question: str = Field(..., min_length=1, description="Image-grounded question prompt")
    answer_type: Literal["string", "label", "number", "boolean", "choice"] = Field(..., description="Expected answer type")
    options: Optional[List[str]] = Field(default=None, description="Candidate options for multiple choice tasks")
    evidence_refs: List[str] = Field(default_factory=list, description="IDs of visible scene evidence elements")
    validation_status: Literal["accepted", "rejected"] = Field(default="accepted", description="Independent validation status")

    def to_public_safe(self) -> TaskRecord:
        """Return a public-safe task record ensuring zero answer hints or instance count leakage in evidence_refs."""
        data = self.model_dump()
        data["evidence_refs"] = []
        return TaskRecord(**data)


class AnswerKeyRecord(BaseModel):
    """Privileged reference answer key.

    CRITICAL SECURITY INVARIANT: Kept in restricted storage. Must never be sent
    to evaluated vision-language models or exposed on unauthenticated public endpoints.
    """
    task_id: str = Field(..., description="Target task identifier")
    reference_answer: str = Field(..., description="Ground-truth reference answer string")
    answer_type: Literal["string", "label", "number", "boolean", "choice"] = Field(..., description="Answer type")
    scoring_rule: Dict[str, Any] = Field(default_factory=lambda: {"kind": "normalized_exact_match"})
    oracle_inputs: Dict[str, Any] = Field(default_factory=dict, description="Structured scene metadata used to compute answer")
    reference_method: str = Field(..., description="Identifier of deterministic algorithm used to derive answer")


class ValidationCheck(BaseModel):
    """Individual independent validation check record."""
    name: str = Field(..., description="Name of validation check")
    passed: bool = Field(..., description="Whether the check succeeded")
    details: str = Field(..., description="Descriptive diagnostic result or measured value (privileged)")

    def to_public_safe(self) -> ValidationCheck:
        """Sanitize check record to ensure zero ground truth or answer leakage."""
        safe_name = public_validation_code(self.name)
        safe_detail = "Check passed" if self.passed else f"Check failed: {safe_name}"
        return ValidationCheck(
            name=safe_name,
            passed=self.passed,
            details=safe_detail,
        )


class ValidationReportRecord(BaseModel):
    """Independent validation report for a generated task."""
    task_id: str = Field(..., description="Target task identifier")
    accepted: bool = Field(..., description="Overall acceptance decision")
    checks: List[ValidationCheck] = Field(default_factory=list, description="List of individual checks")
    rejection_codes: List[str] = Field(default_factory=list, description="List of failure check names")
    validator_version: str = Field(..., description="Version of validator suite")

    def to_public_safe(self) -> ValidationReportRecord:
        """Return public-safe validation summary stripped of all answer text and oracle derivation."""
        return ValidationReportRecord(
            task_id=self.task_id,
            accepted=self.accepted,
            checks=[c.to_public_safe() for c in self.checks],
            rejection_codes=sorted({public_validation_code(code) for code in self.rejection_codes}),
            validator_version=self.validator_version,
        )


class RunManifest(BaseModel):
    """Metadata manifest describing an entire benchmark generation run."""
    run_id: str = Field(..., description="Unique run identifier")
    pipeline_version: str = Field(default="2.0.0", description="Pipeline code version")
    dataset_version: str = "2.0"
    dataset_sha256: Optional[str] = None
    dataset_hash_scope: str = "all_generated_tasks"
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat())
    generator_sources: Dict[str, str] = Field(default_factory=dict, description="Upstream repository commits")
    total_generated: int = Field(default=0, ge=0)
    total_accepted: int = Field(default=0, ge=0)
    total_rejected: int = Field(default=0, ge=0)
    images_generated: int = Field(default=0, ge=0)
    questions_generated: int = Field(default=0, ge=0)
    family_distribution: Dict[str, int] = Field(default_factory=dict, description="Distribution of tasks across families")
    class_distribution: Dict[str, int] = Field(default_factory=dict, description="Distribution of defect classes")
    task_type_distribution: Dict[str, int] = Field(default_factory=dict, description="Distribution of task types")
    artifacts: Dict[str, str] = Field(default_factory=dict, description="Relative paths to exported artifacts")
    config: Dict[str, Any] = Field(default_factory=dict, description="Original generation request configuration")


class ModelPrediction(BaseModel):
    """Evaluation prediction and scoring record for a task."""
    evaluation_id: str = Field(..., description="Evaluation execution identifier")
    task_id: str = Field(..., description="Target task identifier")
    model_id: str = Field(..., description="Evaluated vision-language model ID")
    is_mock: Optional[bool] = None
    provider_id: str = "unknown"
    provenance: Dict[str, Any] = Field(default_factory=dict)
    response_text: str = Field(default="", description="Raw model response")
    parsed_answer: Optional[str] = Field(default=None, description="Extracted answer candidate")
    status: Literal["succeeded", "failed", "skipped"] = Field(..., description="API call status")
    latency_ms: float = Field(default=0.0, ge=0.0, description="Inference latency in milliseconds")
    tokens: Optional[int] = Field(default=None, description="Reported token count")
    scoring_rule_version: str = Field(default="v2", description="Scoring rule version")
    correct: Optional[bool] = Field(default=None, description="Scoring correctness decision (None if failed/skipped)")
    error_message: Optional[str] = Field(default=None, description="Error message if API call failed")
    error_category: Optional[str] = Field(default=None, description="Evidence-backed failure category")


class EvaluationCheckpointPlan(BaseModel):
    """Private frozen execution plan; scoring fingerprints never enter public responses."""
    task: TaskRecord
    image_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    scoring_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvaluationSummary(BaseModel):
    """Aggregate benchmark evaluation results."""
    evaluation_id: str
    run_id: str
    model_id: str
    is_mock: Optional[bool] = Field(default=False, description="Whether this is simulated; None for unverified legacy data")
    provider_id: str = "unknown"
    provenance: Dict[str, Any] = Field(default_factory=dict)
    total_tasks: int = 0
    evaluated_tasks: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    accuracy: Optional[float] = Field(default=None, description="Accuracy over successful requests, or None if 0 requests succeeded")
    difficulty_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    task_type_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    class_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    error_examples: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat())

    @computed_field
    @property
    def evaluation_mode(self) -> str:
        return evaluation_mode(self.is_mock, self.provider_id, self.successful_requests)
