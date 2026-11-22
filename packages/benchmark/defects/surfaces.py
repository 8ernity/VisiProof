"""
Procedural Industrial Surface Substrate Generator for VisiProof AI.
[PENDING MEMBER 2 IMPLEMENTATION — Computer Vision & Benchmark Engineering]

Defines the surface substrate contract and taxonomy for synthetic metal generation.
Actual procedural synthesis implementation is assigned to Member 2.
"""

from enum import Enum
import numpy as np


class SurfaceType(str, Enum):
    BRUSHED_STEEL = "brushed_steel"
    MILLED_ALUMINUM = "milled_aluminum"
    CERAMIC_TILE = "ceramic_tile"
    GALVANIZED_STEEL = "galvanized_steel"


def generate_surface_texture(
    surface_type: SurfaceType | str = SurfaceType.BRUSHED_STEEL,
    width: int = 512,
    height: int = 512,
    seed: int = 42,
    lighting: str = "normal",
    noise_level: float = 0.02,
) -> np.ndarray:
    """
    Generates a deterministic (H, W, 3) uint8 RGB surface substrate.
    
    Pending Member 2 implementation.
    Raises NotImplementedError when called.
    """
    raise NotImplementedError(
        "Computer Vision module pending Member 2 implementation: surface texture synthesis"
    )
