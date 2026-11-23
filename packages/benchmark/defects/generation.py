"""Seeded, original procedural manufacturing flaws with exact instance geometry."""

from enum import Enum
import re
from typing import List, Optional, Tuple

import cv2
import numpy as np

from .annotations import DefectInstance, DefectScene
from .surfaces import SurfaceType, generate_surface_texture


class DefectType(str, Enum):
    SCRATCH = "scratch"
    CRACK = "crack"
    DENT = "dent"
    PITTING = "pitting"
    STAIN = "stain"
    NONE = "none"


class DefectGenerator:
    """Generate visible separated instances; fail if required placement is impossible."""

    def __init__(self, width: int = 512, height: int = 512, seed: int = 42):
        if any(isinstance(v, bool) or not isinstance(v, (int, np.integer)) or not 64 <= v <= 2048
               for v in (width, height)):
            raise ValueError("Image dimensions must be integers between 64 and 2048")
        self.width, self.height = int(width), int(height)
        self.reseed(seed)

    def reseed(self, seed: int) -> None:
        if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
            raise ValueError("seed must be a nonnegative integer")
        self.seed = int(seed)
        self.rng = np.random.default_rng(seed)

    def _determine_quadrant(self, cx: float, cy: float) -> str:
        return f"{'top' if cy < self.height / 2 else 'bottom'}-{'left' if cx < self.width / 2 else 'right'}"

    def _compute_mask_stats(self, mask: np.ndarray, instance_val: int) -> Tuple[List[int], List[float], int]:
        rows, cols = np.where(mask == instance_val)
        if not rows.size:
            return [0, 0, 0, 0], [0.0, 0.0], 0
        return (
            [int(cols.min()), int(rows.min()), int(np.ptp(cols) + 1), int(np.ptp(rows) + 1)],
            [float(cols.mean()), float(rows.mean())], int(rows.size),
        )

    def _inject(self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int,
                cx: int, cy: int, kind: DefectType) -> DefectInstance:
        if not isinstance(img, np.ndarray) or img.shape != (self.height, self.width, 3) or img.dtype != np.uint8:
            raise ValueError("img must be an RGB uint8 array matching the generator dimensions")
        if not isinstance(instance_mask, np.ndarray) or instance_mask.shape != img.shape[:2] or instance_mask.dtype != np.uint8:
            raise ValueError("instance_mask must be a matching uint8 array")
        if isinstance(inst_id, bool) or not isinstance(inst_id, int) or not 1 <= inst_id <= 255:
            raise ValueError("inst_id must be an integer between 1 and 255")
        if any(isinstance(v, bool) or not isinstance(v, (int, np.integer)) for v in (cx, cy)):
            raise ValueError("Defect center coordinates must be integers")
        radius = max(5, min(32, int(min(self.width, self.height) * self.rng.uniform(0.065, 0.11))))
        if not radius + 2 <= cx < self.width - radius - 2 or not radius + 2 <= cy < self.height - radius - 2:
            raise ValueError("Defect center is too close to an image edge")
        side = radius * 2 + 1
        support = np.zeros((side, side), np.uint8)
        delta = np.zeros((side, side, 3), np.float32)
        yy, xx = np.indices((side, side), dtype=np.float32)
        dx, dy = xx - radius, yy - radius

        if kind == DefectType.SCRATCH:
            angle = float(self.rng.uniform(0, np.pi))
            offset = np.array([np.cos(angle), np.sin(angle)]) * radius * 0.85
            a = tuple(np.rint(radius - offset).astype(int))
            b = tuple(np.rint(radius + offset).astype(int))
            thickness = max(1, radius // 10)
            cv2.line(support, a, b, 255, thickness + 2)
            delta[support > 0] = 42
            core = np.zeros_like(support)
            cv2.line(core, a, b, 255, thickness)
            delta[core > 0] = -95
        elif kind == DefectType.CRACK:
            xcoords = np.linspace(2, side - 3, 7)
            ycoords = radius + self.rng.uniform(-radius * 0.4, radius * 0.4, 7)
            points = np.rint(np.column_stack([xcoords, ycoords])).astype(np.int32)
            cv2.polylines(support, [points], False, 255, max(2, radius // 9))
            branch = points[3]
            tip = (int(branch[0] + radius * 0.3), max(1, int(branch[1] - radius * 0.7)))
            cv2.line(support, tuple(branch), tip, 255, max(1, radius // 12))
            delta[support > 0] = -105
        elif kind == DefectType.DENT:
            inside = dx * dx + dy * dy <= radius * radius
            sigma = radius * 0.48
            depth = radius * 0.7
            z = -depth * np.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma))
            gx, gy = -z * dx / (sigma * sigma), -z * dy / (sigma * sigma)
            normals = np.dstack([-gx, -gy, np.ones_like(gx)])
            normals /= np.linalg.norm(normals, axis=2, keepdims=True)
            light = np.array([-1, -1, 1], np.float32) / np.sqrt(3)
            shade = (normals @ light - light[2]) * 180 - 8
            support[inside] = 255
            delta[:] = shade[..., None]
        elif kind == DefectType.PITTING:
            for angle in np.linspace(0, 2 * np.pi, 6, endpoint=False):
                pit_r = max(2, int(radius * 0.35))
                center = (int(radius + np.cos(angle) * radius * 0.36),
                          int(radius + np.sin(angle) * radius * 0.36))
                cv2.circle(support, center, pit_r + 1, 255, -1)
                cv2.circle(delta, center, pit_r + 1, (38, 38, 38), -1)
                cv2.circle(delta, center, pit_r, (-100, -100, -100), -1)
        elif kind == DefectType.STAIN:
            angle = np.arctan2(dy, dx)
            edge = radius * (0.78 + 0.12 * np.sin(angle * 5) + 0.05 * np.cos(angle * 3))
            inside = np.hypot(dx, dy) <= edge
            support[inside] = 255
            delta[:] = (-28, -52, -78)
        else:
            raise ValueError(f"Cannot inject defect type: {kind}")

        ys, xs = slice(cy - radius, cy + radius + 1), slice(cx - radius, cx + radius + 1)
        patch_labels = instance_mask[ys, xs]
        occupied = support > 0
        if np.any(patch_labels[occupied]):
            raise ValueError("Defect injection would overwrite an existing instance")
        patch = img[ys, xs]
        patch[occupied] = np.clip(patch.astype(np.float32) + delta, 0, 255).astype(np.uint8)[occupied]
        patch_labels[occupied] = inst_id
        bbox, centroid, area = self._compute_mask_stats(instance_mask, inst_id)
        return DefectInstance(instance_id=f"def_{inst_id}", class_name=kind.value,
                              bbox_xywh=bbox, centroid_xy=centroid, area_px=area,
                              mask_value=inst_id, visible=True,
                              quadrant=self._determine_quadrant(*centroid))

    def inject_scratch(self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int) -> DefectInstance:
        return self._inject(img, instance_mask, inst_id, cx, cy, DefectType.SCRATCH)

    def inject_crack(self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, start_x: int, start_y: int) -> DefectInstance:
        return self._inject(img, instance_mask, inst_id, start_x, start_y, DefectType.CRACK)

    def inject_dent(self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int) -> DefectInstance:
        return self._inject(img, instance_mask, inst_id, cx, cy, DefectType.DENT)

    def inject_pitting(self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int) -> DefectInstance:
        return self._inject(img, instance_mask, inst_id, cx, cy, DefectType.PITTING)

    def inject_stain(self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int) -> DefectInstance:
        return self._inject(img, instance_mask, inst_id, cx, cy, DefectType.STAIN)

    def generate_scene(
        self, image_id: str,
        surface_type: SurfaceType | str = SurfaceType.BRUSHED_STEEL,
        defect_classes: Optional[List[str]] = None,
        min_instances: int = 1, max_instances: int = 4,
        lighting: str = "normal", noise_level: float = 0.02, blur: str = "none",
    ) -> DefectScene:
        """Generate identical pixels for repeated calls with the same seed and settings."""
        if any(isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 10
               for v in (min_instances, max_instances)) or max_instances < min_instances:
            raise ValueError("Instance bounds must satisfy 0 <= min_instances <= max_instances <= 10")
        if not isinstance(image_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", image_id):
            raise ValueError("image_id must be 1..128 ASCII letters, digits, underscores or hyphens")
        if blur not in {"none", "gaussian", "slight", "medium", "heavy", "motion"}:
            raise ValueError(f"Unsupported blur condition: {blur}")
        classes = list(DefectType)[:-1] if defect_classes is None else [DefectType(c) for c in defect_classes]
        if not classes:
            raise ValueError("At least one defect class must be selected; use 'none' for a clean control")
        if DefectType.NONE in classes and len(classes) != 1:
            raise ValueError("The clean 'none' class cannot be mixed with defect classes")
        self.reseed(self.seed)
        material = SurfaceType(surface_type)
        clean = generate_surface_texture(material, self.width, self.height, self.seed, lighting, noise_level)
        rgb = clean.copy()
        labels = np.zeros((self.height, self.width), np.uint8)
        target_count = 0 if classes == [DefectType.NONE] else int(self.rng.integers(min_instances, max_instances + 1))
        instances = []
        separation = 75 if DefectType.PITTING in classes else 45
        separation = min(separation, max(5, min(self.width, self.height) // 3))
        if separation % 2 == 0:
            separation += 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (separation, separation))
        margin = max(8, min(35, int(min(self.width, self.height) * 0.13)))
        candidate_labels = np.zeros_like(labels)
        candidate_rgb = clean.copy()
        previous_bbox = None
        for inst_id in range(1, target_count + 1):
            kind = classes[int(self.rng.integers(len(classes)))]
            blocked = cv2.dilate((labels > 0).astype(np.uint8), kernel) > 0
            for _ in range(150):
                cx = int(self.rng.integers(margin, self.width - margin))
                cy = int(self.rng.integers(margin, self.height - margin))
                if previous_bbox is not None:
                    px, py, pw, ph = previous_bbox
                    candidate_rgb[py:py + ph, px:px + pw] = clean[py:py + ph, px:px + pw]
                    candidate_labels[py:py + ph, px:px + pw] = 0
                try:
                    inst = self._inject(candidate_rgb, candidate_labels, inst_id, cx, cy, kind)
                except ValueError:
                    continue
                previous_bbox = inst.bbox_xywh
                x, y, w, h = previous_bbox
                region = np.s_[y:y + h, x:x + w]
                support = candidate_labels[region] > 0
                if np.any(support & blocked[region]):
                    continue
                rgb[region][support] = candidate_rgb[region][support]
                labels[region][support] = inst_id
                instances.append(inst)
                break
            else:
                raise ValueError(f"Cannot place {target_count} separated defects at {self.width}x{self.height}; reduce instances or increase resolution")

        if blur in {"gaussian", "slight", "medium", "heavy"}:
            size, sigma = (5, 1.0) if blur in {"gaussian", "slight"} else (9, 2.0)
            rgb = cv2.GaussianBlur(rgb, (size, size), sigma)
            clean = cv2.GaussianBlur(clean, (size, size), sigma)
        elif blur == "motion":
            motion = np.zeros((7, 7), np.float32)
            motion[3] = 1 / 7
            rgb, clean = cv2.filter2D(rgb, -1, motion), cv2.filter2D(clean, -1, motion)

        return DefectScene(image_id, rgb, clean, np.where(labels > 0, 255, 0).astype(np.uint8),
                           labels, instances, material.value, self.seed,
                           {"surface": material.value, "lighting": lighting, "noise_level": noise_level,
                            "blur": blur, "target_instances": target_count,
                            "generator": "visiproof_procedural_v1", "separation_kernel": separation})
