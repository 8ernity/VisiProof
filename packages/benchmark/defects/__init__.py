"""
VisiProof AI — Manufacturing Surface Quality Inspection Defect Benchmark.
Defect domain generation, annotations, questions, and independent validation.
"""

from .surfaces import generate_surface_texture
from .generation import DefectGenerator, DefectType, SurfaceType
from .annotations import DefectInstance, DefectScene
from .questions import DefectQuestionFactory, QuestionCategory, DifficultyLevel
from .validation import IndependentDefectValidator

__all__ = [
    "generate_surface_texture",
    "DefectGenerator",
    "DefectType",
    "SurfaceType",
    "DefectInstance",
    "DefectScene",
    "DefectQuestionFactory",
    "QuestionCategory",
    "DifficultyLevel",
    "IndependentDefectValidator",
]
