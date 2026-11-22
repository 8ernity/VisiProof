"""Visual Task Factory - Core Benchmark Package.

Provides canonical schemas, adapters, validators, storage, and evaluation engines.
"""

from .schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    GenerationSpec,
    ModelPrediction,
    RunManifest,
    TaskRecord,
    ValidationCheck,
    ValidationReportRecord,
)

__all__ = [
    "AnswerKeyRecord",
    "EvaluationSummary",
    "GenerationSpec",
    "ModelPrediction",
    "RunManifest",
    "TaskRecord",
    "ValidationCheck",
    "ValidationReportRecord",
]
