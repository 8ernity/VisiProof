"""Original, CPU-only procedural RGB substrates; no external texture assets."""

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
    """Return seeded uint8 RGB; noise is a fraction of the 0..255 intensity range."""
    if any(isinstance(v, bool) or not isinstance(v, (int, np.integer)) or not 64 <= v <= 2048
           for v in (width, height)):
        raise ValueError("Image dimensions must be integers between 64 and 2048")
    material = SurfaceType(surface_type)
    if lighting not in {"normal", "dim", "harsh", "specular"}:
        raise ValueError(f"Unsupported lighting condition: {lighting}")
    if not isinstance(noise_level, (int, float)) or not np.isfinite(noise_level) or not 0 <= noise_level <= 0.2:
        raise ValueError("noise_level must be finite and between 0 and 0.2")
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")

    rng = np.random.default_rng(seed)
    yy, xx = np.indices((height, width), dtype=np.float32)
    if material == SurfaceType.BRUSHED_STEEL:
        grain = rng.normal(0, 8, (height, 1)).astype(np.float32)
        gray = 166 + cv2.GaussianBlur(grain, (1, 3), 0) + rng.normal(0, 2, (height, width))
        tint = (0.97, 1.0, 1.03)
    elif material == SurfaceType.MILLED_ALUMINUM:
        radius = np.hypot(xx - width * 0.42, yy - height * 0.46)
        gray = 184 + 9 * np.sin(radius * 0.8) + 4 * np.sin(radius * 0.17)
        tint = (1.0, 1.0, 1.0)
    elif material == SurfaceType.CERAMIC_TILE:
        coarse = rng.normal(0, 3, (max(2, height // 16), max(2, width // 16))).astype(np.float32)
        gray = 213 + cv2.resize(coarse, (width, height), interpolation=cv2.INTER_CUBIC)
        gray += rng.normal(0, 1, (height, width))
        tint = (1.01, 1.0, 0.97)
    else:
        sites = np.full((height, width), 255, np.uint8)
        rows, cols = np.mgrid[8:height:24, 8:width:24]
        rows = np.clip(rows + rng.integers(-7, 8, rows.shape), 0, height - 1)
        cols = np.clip(cols + rng.integers(-7, 8, cols.shape), 0, width - 1)
        sites[rows, cols] = 0
        _, labels = cv2.distanceTransformWithLabels(sites, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        reflectance = rng.normal(0, 15, int(labels.max()) + 1).astype(np.float32)
        gray = 170 + cv2.GaussianBlur(reflectance[labels], (3, 3), 0)
        tint = (0.99, 1.0, 1.01)

    if lighting == "dim":
        gray = gray * 0.75
    elif lighting == "harsh":
        gray = gray + 35 * (xx / width + yy / height - 1)
    elif lighting == "specular":
        spot = ((xx / width - 0.3) ** 2 + (yy / height - 0.3) ** 2) / 0.08
        gray = gray + 35 * np.exp(-spot)

    gray = gray + rng.normal(0, noise_level * 255, (height, width))
    vignette = 1 - 0.07 * ((xx / width - 0.5) ** 2 + (yy / height - 0.5) ** 2)
    return np.clip((gray * vignette)[..., None] * np.array(tint), 0, 255).astype(np.uint8)
