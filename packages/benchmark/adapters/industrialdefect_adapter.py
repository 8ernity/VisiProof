"""Original NumPy CutPaste-style anomaly synthesis with exact change masks.

This CPU implementation does not import IndustrialDefectLib, Torch or upstream
assets. Its generic anomalies are not semantic scratch/crack/dent ground truth.
"""

from numbers import Integral
from typing import Any, Dict, Tuple
import numpy as np


class IndustrialDefectAdapter:
    """Generate a local RGB perturbation and its binary changed-pixel mask."""

    def __init__(self, width: int = 512, height: int = 512):
        for name, value in (("width", width), ("height", height)):
            if isinstance(value, bool) or not isinstance(value, Integral) or not 64 <= value <= 2048:
                raise ValueError(f"{name} must be an integer between 64 and 2048")
        self.width = int(width)
        self.height = int(height)

    @property
    def is_available(self) -> bool:
        """The native NumPy backend is available without optional Torch packages."""
        return True

    def generate_anomaly_mask(
        self, base_image: np.ndarray, method: str = "cutpaste", seed: int = 42
    ) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
        """Return a new uint8 RGB image, a {0,255} mask, and measured metadata.

        Input dimensions must match the adapter configuration. The mask is
        calculated from the actual output difference, including on saturated
        black/white images where a simple intensity shift could change nothing.
        """
        if not isinstance(base_image, np.ndarray) or base_image.dtype != np.uint8:
            raise ValueError("base_image must be a uint8 RGB NumPy array")
        if base_image.shape != (self.height, self.width, 3):
            raise ValueError("base_image must have configured shape (height, width, 3)")
        methods = {"cutpaste", "cutpaste_scar", "texture_perturbation"}
        if not isinstance(method, str) or method not in methods:
            raise ValueError(f"Unsupported anomaly method {method!r}; expected {sorted(methods)}")
        if isinstance(seed, bool) or not isinstance(seed, Integral) or seed < 0:
            raise ValueError("seed must be a non-negative integer")

        rng = np.random.default_rng(int(seed))
        h, w = self.height, self.width
        selected = np.zeros((h, w), dtype=bool)
        if method == "cutpaste_scar":
            length = int(rng.integers(max(8, min(h, w) // 6), max(9, min(h, w) // 3)))
            thickness = max(3, min(h, w) // 64)
            angle = rng.uniform(0, np.pi)
            cx = int(rng.integers(length, w - length))
            cy = int(rng.integers(length, h - length))
            yy, xx = np.ogrid[:h, :w]
            along = (xx - cx) * np.cos(angle) + (yy - cy) * np.sin(angle)
            across = -(xx - cx) * np.sin(angle) + (yy - cy) * np.cos(angle)
            selected = (np.abs(along) <= length / 2) & (np.abs(across) <= thickness / 2)
        else:
            pw = int(rng.integers(max(4, w // 10), max(5, w // 4)))
            ph = int(rng.integers(max(4, h // 10), max(5, h // 4)))
            x = int(rng.integers(0, w - pw + 1))
            y = int(rng.integers(0, h - ph + 1))
            selected[y:y + ph, x:x + pw] = True

        ys, xs = np.nonzero(selected)
        x0, y0 = int(xs.min()), int(ys.min())
        bw, bh = int(xs.max() - x0 + 1), int(ys.max() - y0 + 1)
        source_x = int(rng.integers(0, w - bw + 1))
        source_y = int(rng.integers(0, h - bh + 1))
        source = base_image[source_y:source_y + bh, source_x:source_x + bw]
        local_mask = selected[y0:y0 + bh, x0:x0 + bw]
        pixels = source[local_mask].astype(np.int16)
        if method == "texture_perturbation":
            pixels += rng.choice([-55, 55], size=pixels.shape)
        else:
            pixels += int(rng.choice([-60, 60]))
        pixels = np.clip(pixels, 0, 255).astype(np.uint8)

        original = base_image[selected]
        unchanged = np.all(pixels == original, axis=1)
        # Saturated or coincident source pixels still need a visible anomaly.
        pixels[unchanged] = np.where(
            original[unchanged] < 128,
            original[unchanged].astype(np.int16) + 60,
            original[unchanged].astype(np.int16) - 60,
        ).astype(np.uint8)
        perturbed = base_image.copy()
        perturbed[selected] = pixels
        changed = np.any(perturbed != base_image, axis=2)
        mask = changed.astype(np.uint8) * 255
        metadata = {
            "method": method,
            "status": "synthesized",
            "implementation": "visiproof_numpy",
            "patch_bbox_xywh": [x0, y0, bw, bh],
            "area_px": int(np.count_nonzero(changed)),
        }
        return perturbed, mask, metadata
