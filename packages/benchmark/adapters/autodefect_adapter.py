"""AutoDefect-compatible interface backed by VisiProof's original CPU renderer.

No upstream AutoDefect-CV source or assets are imported. Semantic classes, masks
and annotations come from the canonical in-project generator.
"""

from typing import List, Optional
from ..defects.annotations import DefectScene
from ..defects.generation import DefectGenerator


class AutoDefectAdapter:
    """Translate adapter options into the canonical scene-generation contract."""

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
        return DefectGenerator(self.width, self.height, seed).generate_scene(
            image_id=image_id,
            surface_type=surface,
            defect_classes=classes,
            min_instances=min_instances,
            max_instances=max_instances,
            lighting=lighting,
            noise_level=noise_level,
        )
