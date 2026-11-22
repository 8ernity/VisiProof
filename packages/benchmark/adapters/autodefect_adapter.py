"""
AutoDefect-CV Adapter for VisiProof AI.
Wraps the procedural surface and defect generation methodology from AutoDefect-CV,
adapting it to the canonical DefectScene, TaskRecord, and AnswerKeyRecord contracts.
"""

from typing import Any, Dict, List, Optional
import numpy as np
from ..defects.generation import DefectGenerator, DefectType
from ..defects.annotations import DefectScene
from ..defects.surfaces import SurfaceType


class AutoDefectAdapter:
    """
    Adapter implementing the DefectSource protocol using procedural synthesis.
    """

    def __init__(self, width: int = 512, height: int = 512):
        self.width = width
        self.height = height

    def generate_scene(
        self,
        image_id: str,
        seed: int,
        surface: str = "brushed_steel",
        classes: Optional[List[str]] = None,
        min_instances: int = 1,
        max_instances: int = 3,
        lighting: str = "normal",
        noise_level: float = 0.02,
    ) -> DefectScene:
        generator = DefectGenerator(width=self.width, height=self.height, seed=seed)
        return generator.generate_scene(
            image_id=image_id,
            surface_type=surface,
            defect_classes=classes,
            min_instances=min_instances,
            max_instances=max_instances,
            lighting=lighting,
            noise_level=noise_level,
        )
