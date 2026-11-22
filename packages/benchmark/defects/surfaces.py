"""
Procedural Industrial Surface Substrate Generator for VisiProof AI.
Generates realistic metallic and ceramic textures with controllable grain,
directional striations, circular milling patterns, and vignetting.
"""

from enum import Enum
import cv2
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
    """
    rng = np.random.RandomState(seed)
    w, h = width, height

    if isinstance(surface_type, str):
        try:
            surface_type = SurfaceType(surface_type)
        except ValueError:
            surface_type = SurfaceType.BRUSHED_STEEL

    if surface_type == SurfaceType.BRUSHED_STEEL:
        # Metallic gray base with horizontal/vertical brushed striations
        base_val = 165.0
        base = np.full((h, w), base_val, dtype=np.float32)
        # Directional striations along the horizontal axis
        raw_striations = rng.normal(0, 8.5, size=(h, 1)).repeat(w, axis=1)
        striations = cv2.GaussianBlur(raw_striations, (1, 7), 0)
        fine_grain = rng.normal(0, 4.0, size=(h, w)).astype(np.float32)
        gray = base + striations + fine_grain

    elif surface_type == SurfaceType.MILLED_ALUMINUM:
        # Concentric tool-path milling rings from lathe / CNC face-mill
        y, x = np.ogrid[:h, :w]
        cx, cy = w // 2, h // 2
        r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        rings = 16.0 * np.sin(r / 7.5)
        base = np.full((h, w), 180.0, dtype=np.float32)
        fine_grain = rng.normal(0, 3.5, size=(h, w)).astype(np.float32)
        gray = base + rings + fine_grain

    elif surface_type == SurfaceType.CERAMIC_TILE:
        # Smooth off-white glazed substrate with low-frequency density variation
        base = np.full((h, w), 215.0, dtype=np.float32)
        low_res = rng.normal(0, 12.0, size=(h // 8, w // 8)).astype(np.float32)
        low_noise = cv2.resize(cv2.GaussianBlur(low_res, (9, 9), 0), (w, h))
        fine_grain = rng.normal(0, 2.5, size=(h, w)).astype(np.float32)
        gray = base + low_noise + fine_grain

    elif surface_type == SurfaceType.GALVANIZED_STEEL:
        # Crystalline spangle zinc bloom pattern
        base = np.full((h, w), 170.0, dtype=np.float32)
        spangle_res = rng.normal(0, 18.0, size=(h // 16, w // 16)).astype(np.float32)
        spangle_large = cv2.resize(spangle_res, (w, h), interpolation=cv2.INTER_NEAREST)
        spangle_smooth = cv2.GaussianBlur(spangle_large, (11, 11), 0)
        fine_grain = rng.normal(0, 5.0, size=(h, w)).astype(np.float32)
        gray = base + spangle_smooth * 0.6 + fine_grain

    else:
        gray = rng.normal(160.0, 6.0, size=(h, w)).astype(np.float32)

    # Apply lighting profile
    if lighting == "harsh":
        # Directional gradient across diagonal
        Y, X = np.indices((h, w))
        grad = ((X / w) + (Y / h) - 1.0) * 35.0
        gray = gray + grad
    elif lighting == "dim":
        gray = gray * 0.75
    elif lighting == "specular":
        # Glancing highlight spot
        Y, X = np.indices((h, w))
        spot = np.exp(-((X - w * 0.3) ** 2 + (Y - h * 0.3) ** 2) / (2 * (w * 0.25) ** 2)) * 40.0
        gray = gray + spot

    # Additional noise level
    if noise_level > 0:
        extra_noise = rng.normal(0, noise_level * 100.0, size=(h, w)).astype(np.float32)
        gray = gray + extra_noise

    # Lens vignetting
    Y, X = np.indices((h, w))
    dist_norm = np.sqrt((X - w / 2.0) ** 2 + (Y - h / 2.0) ** 2) / (w * 0.707)
    vignette = 1.0 - 0.12 * dist_norm
    gray = np.clip(gray * vignette, 0, 255).astype(np.uint8)

    # Convert to 3-channel RGB (with subtle metallic neutral balance)
    rgb = cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)
    if surface_type == SurfaceType.BRUSHED_STEEL:
        # Subtle cool tint for steel (slight blue boost)
        rgb[:, :, 0] = np.clip(rgb[:, :, 0].astype(np.float32) * 0.98, 0, 255).astype(np.uint8)
        rgb[:, :, 2] = np.clip(rgb[:, :, 2].astype(np.float32) * 1.03, 0, 255).astype(np.uint8)
    elif surface_type == SurfaceType.MILLED_ALUMINUM:
        # Neutral high-reflectance silver
        pass
    elif surface_type == SurfaceType.CERAMIC_TILE:
        # Slightly warm cream tint
        rgb[:, :, 0] = np.clip(rgb[:, :, 0].astype(np.float32) * 1.02, 0, 255).astype(np.uint8)
        rgb[:, :, 2] = np.clip(rgb[:, :, 2].astype(np.float32) * 0.97, 0, 255).astype(np.uint8)

    return rgb
