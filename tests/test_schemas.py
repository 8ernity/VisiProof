"""Tests for canonical Pydantic v2 benchmark schemas."""

import pytest
from pydantic import ValidationError
from packages.benchmark.schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    GenerationSpec,
    ModelPrediction,
    RunManifest,
    TaskRecord,
    ValidationCheck,
    ValidationReportRecord,
)


def test_generation_spec_valid():
    spec = GenerationSpec(
        family="gauges",
        difficulty_levels=[1, 2, 3],
        count=25,
        seed=42,
    )
    assert spec.family == "gauges"
    assert spec.difficulty_levels == [1, 2, 3]
    assert spec.count == 25
    assert spec.seed == 42


def test_generation_spec_invalid_difficulty():
    with pytest.raises(ValidationError):
        GenerationSpec(family="charts", difficulty_levels=[0, 6])


def test_generation_spec_count_limit():
    with pytest.raises(ValidationError):
        GenerationSpec(family="charts", count=150)  # Max is 100


def test_task_record_schema():
    task = TaskRecord(
        schema_version="1.0",
        task_id="run_01_task_001",
        run_id="run_01",
        family="gauges",
        task_type="minimum_scale_value",
        difficulty=1,
        seed=10,
        image_path="images/run_01_task_001.png",
        image_sha256="a" * 64,
        question="What is the minimum value?",
        answer_type="string",
        evidence_refs=["gauge_dial"],
        validation_status="accepted",
    )
    dumped = task.model_dump()
    assert "reference_answer" not in dumped, "CRITICAL: reference_answer leaked into TaskRecord!"
    assert dumped["task_id"] == "run_01_task_001"


def test_answer_key_record_schema():
    ans = AnswerKeyRecord(
        task_id="run_01_task_001",
        reference_answer="0",
        answer_type="string",
        scoring_rule={"kind": "normalized_exact_match"},
        oracle_inputs={"min_value": 0},
        reference_method="geometric_oracle_v1",
    )
    assert ans.reference_answer == "0"
    assert ans.oracle_inputs["min_value"] == 0


def test_validation_report_schema():
    checks = [
        ValidationCheck(name="pixel_check", passed=True, details="OK"),
        ValidationCheck(name="math_check", passed=False, details="Mismatch"),
    ]
    report = ValidationReportRecord(
        task_id="run_01_task_001",
        accepted=False,
        checks=checks,
        rejection_codes=["math_check"],
        validator_version="v1",
    )
    assert not report.accepted
    assert report.rejection_codes == ["math_check"]


def test_validation_report_public_sanitization():
    """Verify that to_public_safe strictly sanitizes diagnostic details."""
    checks = [
        ValidationCheck(name="needle_check", passed=True, details="Needle angle is 45.2 deg, value 180"),
        ValidationCheck(name="answer_recomputation", passed=True, details="Recomputed ground truth answer: 'E6J4'"),
    ]
    report = ValidationReportRecord(
        task_id="t_leak_test",
        accepted=True,
        checks=checks,
        validator_version="v2",
    )

    public_rep = report.to_public_safe()
    assert public_rep.task_id == "t_leak_test"
    assert public_rep.accepted is True
    for chk in public_rep.checks:
        assert "E6J4" not in chk.details, "Ground truth answer MUST NOT appear in public check details!"
        assert "180" not in chk.details
        assert chk.details == "Check passed"
