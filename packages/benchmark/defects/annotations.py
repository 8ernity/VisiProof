"""
Canonical Defect Instance and Scene Annotation Models for VisiProof AI.
Supports per-instance segmentation masks, bounding boxes, pixel areas,
centroids, quadrant localization, and cryptographic hash verification.
"""

from __future__ import annotations
import hashlib
from typing import Any, Dict, List, Optional
import numpy as np
from pydantic import BaseModel, Field


class DefectInstance(BaseModel):
    """
    Instance-level annotation for a single verified defect.
    """
    instance_id: str = Field(description="Unique instance identifier, e.g. def_1")
    class_name: str = Field(description="Semantic defect class: scratch, crack, dent, pitting, stain")
    bbox_xywh: List[int] = Field(description="Bounding box [x, y, w, h] in pixels with top-left origin")
    centroid_xy: List[float] = Field(description="Center of mass [cx, cy] in pixels")
    area_px: int = Field(description="Total count of non-zero pixels in this instance mask")
    mask_value: int = Field(description="Unique integer value for this instance in instance_mask.png")
    visible: bool = Field(default=True, description="Whether the defect is visually discernible")
    quadrant: str = Field(
        default="top-left",
        description="Surface quadrant: top-left, top-right, bottom-left, bottom-right"
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "class": self.class_name,
            "bbox_xywh": self.bbox_xywh,
            "centroid_xy": self.centroid_xy,
            "area_px": self.area_px,
            "mask_value": self.mask_value,
            "visible": self.visible,
            "quadrant": self.quadrant,
        }


class DefectScene:
    """
    Complete in-memory synthetic defect scene with RGB image, masks, and metadata.
    """
    def __init__(
        self,
        image_id: str,
        rgb_image: np.ndarray,
        clean_substrate: np.ndarray,
        binary_mask: np.ndarray,
        instance_mask: np.ndarray,
        instances: List[DefectInstance],
        surface_type: str,
        seed: int,
        render_conditions: Optional[Dict[str, Any]] = None,
    ):
        self.image_id = image_id
        self.rgb_image = rgb_image
        self.clean_substrate = clean_substrate
        self.binary_mask = binary_mask
        self.instance_mask = instance_mask
        self.instances = instances
        self.surface_type = surface_type
        self.seed = seed
        self.render_conditions = render_conditions or {}

        self.height, self.width = rgb_image.shape[:2]
        self.image_sha256 = hashlib.sha256(rgb_image.tobytes()).hexdigest()
        self.mask_sha256 = hashlib.sha256(binary_mask.tobytes()).hexdigest()

    @property
    def defect_count(self) -> int:
        return len(self.instances)

    @property
    def defect_classes(self) -> List[str]:
        return sorted(list(set(inst.class_name for inst in self.instances)))

    def to_restricted_record(self) -> Dict[str, Any]:
        """
        Internal oracle representation for authorized reviewer / audit inspection.
        Never exposed publicly or sent to evaluated models.
        """
        return {
            "schema_version": "2.0",
            "image_id": self.image_id,
            "image_path": f"images/{self.image_id}.png",
            "image_sha256": self.image_sha256,
            "width": self.width,
            "height": self.height,
            "mask_path": f"private/masks/{self.image_id}.png",
            "instance_mask_path": f"private/instances/{self.image_id}.png",
            "mask_sha256": self.mask_sha256,
            "seed": self.seed,
            "surface": self.surface_type,
            "render_conditions": self.render_conditions,
            "defect_count": self.defect_count,
            "defect_classes": self.defect_classes,
            "instances": [inst.to_dict() for inst in self.instances],
        }
