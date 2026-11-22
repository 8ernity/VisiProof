"""
Deterministic Manufacturing Defect Generation Engine for VisiProof AI.
Supports verified procedural synthesis of scratches, cracks, dents, pitting,
surface stains/discoloration, and clean defect-free controls with exact instance masks.
"""

from enum import Enum
import math
import random
from typing import Any, Dict, List, Optional, Tuple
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
    """
    Procedural defect generator producing calibrated synthetic metal surfaces
    with deterministic defect instances, binary masks, and instance annotations.
    """

    def __init__(self, width: int = 512, height: int = 512, seed: int = 42):
        self.width = width
        self.height = height
        self.seed = seed
        self.rng = np.random.RandomState(seed)
        self.py_rng = random.Random(seed)

    def reseed(self, seed: int) -> None:
        self.seed = seed
        self.rng = np.random.RandomState(seed)
        self.py_rng = random.Random(seed)

    def _determine_quadrant(self, cx: float, cy: float) -> str:
        mid_x = self.width / 2.0
        mid_y = self.height / 2.0
        if cx < mid_x and cy < mid_y:
            return "top-left"
        elif cx >= mid_x and cy < mid_y:
            return "top-right"
        elif cx < mid_x and cy >= mid_y:
            return "bottom-left"
        else:
            return "bottom-right"

    def _compute_mask_stats(
        self, mask: np.ndarray, instance_val: int
    ) -> Tuple[List[int], List[float], int]:
        """
        Extracts bbox [x, y, w, h], centroid [cx, cy], and area from an instance mask.
        """
        coords = np.argwhere(mask == instance_val)
        if len(coords) == 0:
            return [0, 0, 0, 0], [0.0, 0.0], 0

        # coords are in (y, x) order
        y_min, x_min = coords.min(axis=0)
        y_max, x_max = coords.max(axis=0)
        w = int(x_max - x_min + 1)
        h = int(y_max - y_min + 1)
        area = int(len(coords))
        cy = float(coords[:, 0].mean())
        cx = float(coords[:, 1].mean())

        return [int(x_min), int(y_min), w, h], [round(cx, 1), round(cy, 1)], area

    def inject_scratch(
        self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int
    ) -> DefectInstance:
        """
        Injects a linear abrasion scratch with bright specular edge and dark trough.
        """
        w, h = self.width, self.height
        length = self.py_rng.randint(60, 160)
        angle = self.py_rng.uniform(0.1, math.pi - 0.1)

        dx = (length / 2.0) * math.cos(angle)
        dy = (length / 2.0) * math.sin(angle)

        x1 = int(np.clip(cx - dx, 15, w - 15))
        y1 = int(np.clip(cy - dy, 15, h - 15))
        x2 = int(np.clip(cx + dx, 15, w - 15))
        y2 = int(np.clip(cy + dy, 15, h - 15))

        # Render scratch mask
        scratch_mask = np.zeros((h, w), dtype=np.uint8)
        thickness = self.py_rng.randint(2, 4)
        cv2.line(scratch_mask, (x1, y1), (x2, y2), 255, thickness=thickness + 1, lineType=cv2.LINE_AA)

        # Apply dark groove and bright specular highlight to RGB image
        for c in range(3):
            # Highlight edge
            specular = np.zeros((h, w), dtype=np.uint8)
            cv2.line(specular, (x1 + 1, y1 + 1), (x2 + 1, y2 + 1), 255, thickness=1, lineType=cv2.LINE_AA)
            img[:, :, c] = np.where(specular > 0, np.clip(img[:, :, c].astype(np.int16) + 75, 0, 255).astype(np.uint8), img[:, :, c])

            # Dark groove
            core = np.zeros((h, w), dtype=np.uint8)
            cv2.line(core, (x1, y1), (x2, y2), 255, thickness=thickness, lineType=cv2.LINE_AA)
            img[:, :, c] = np.where(core > 0, np.clip(img[:, :, c].astype(np.int16) - 90, 0, 255).astype(np.uint8), img[:, :, c])

        instance_mask[scratch_mask > 0] = inst_id
        bbox, centroid, area = self._compute_mask_stats(instance_mask, inst_id)
        quadrant = self._determine_quadrant(centroid[0], centroid[1])

        return DefectInstance(
            instance_id=f"def_{inst_id}",
            class_name="scratch",
            bbox_xywh=bbox,
            centroid_xy=centroid,
            area_px=area,
            mask_value=inst_id,
            visible=True,
            quadrant=quadrant,
        )

    def inject_crack(
        self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, start_x: int, start_y: int
    ) -> DefectInstance:
        """
        Injects an irregular branching fracture line using a 2D random walk.
        """
        w, h = self.width, self.height
        steps = self.py_rng.randint(55, 110)
        curr_x, curr_y = float(start_x), float(start_y)
        angle = self.py_rng.uniform(0, 2 * math.pi)
        points = [(int(curr_x), int(curr_y))]

        for _ in range(steps):
            angle += self.py_rng.uniform(-0.55, 0.55)
            step_len = self.py_rng.uniform(2.0, 3.8)
            curr_x += step_len * math.cos(angle)
            curr_y += step_len * math.sin(angle)
            curr_x = max(15, min(w - 15, curr_x))
            curr_y = max(15, min(h - 15, curr_y))
            points.append((int(curr_x), int(curr_y)))

        pts = np.array(points, dtype=np.int32).reshape((-1, 1, 2))
        thickness = self.py_rng.randint(2, 3)

        crack_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.polylines(crack_mask, [pts], isClosed=False, color=255, thickness=thickness + 1, lineType=cv2.LINE_AA)

        # Apply dark jagged fracture line into RGB image
        for c in range(3):
            sub_mask = np.zeros((h, w), dtype=np.uint8)
            cv2.polylines(sub_mask, [pts], isClosed=False, color=255, thickness=thickness, lineType=cv2.LINE_AA)
            img[:, :, c] = np.where(sub_mask > 0, np.clip(img[:, :, c].astype(np.int16) - 110, 0, 255).astype(np.uint8), img[:, :, c])

        instance_mask[crack_mask > 0] = inst_id
        bbox, centroid, area = self._compute_mask_stats(instance_mask, inst_id)
        quadrant = self._determine_quadrant(centroid[0], centroid[1])

        return DefectInstance(
            instance_id=f"def_{inst_id}",
            class_name="crack",
            bbox_xywh=bbox,
            centroid_xy=centroid,
            area_px=area,
            mask_value=inst_id,
            visible=True,
            quadrant=quadrant,
        )

    def inject_dent(
        self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int
    ) -> DefectInstance:
        """
        Injects a physical 3D indentation with authentic highlight ridge and shadow crescent.
        Constructed from a smooth heightfield z(x, y) with Lambertian normal illumination.
        """
        w, h = self.width, self.height
        radius = self.py_rng.randint(22, 45)
        depth = self.py_rng.uniform(18.0, 32.0)

        y_indices, x_indices = np.indices((h, w), dtype=np.float32)
        dx = x_indices - cx
        dy = y_indices - cy
        dist_sq = dx ** 2 + dy ** 2
        r_sq = float(radius ** 2)

        # Gaussian depression heightfield
        inside = dist_sq <= r_sq * 1.5
        z = -depth * np.exp(-dist_sq / (2.0 * (radius * 0.45) ** 2))

        # Surface gradient
        dz_dx = -z * (-dx / ((radius * 0.45) ** 2))
        dz_dy = -z * (-dy / ((radius * 0.45) ** 2))

        # Surface normal: (-dz/dx, -dz/dy, 1) normalized
        norm_len = np.sqrt(dz_dx ** 2 + dz_dy ** 2 + 1.0)
        nx = -dz_dx / norm_len
        ny = -dz_dy / norm_len
        nz = 1.0 / norm_len

        # Directional light source from upper-left at ~45 degrees: (-0.6, -0.6, 0.7)
        lx, ly, lz = -0.577, -0.577, 0.577
        dot = nx * lx + ny * ly + nz * lz
        shade = (dot - 0.577) * 90.0  # differential shading

        # Blend shaded depression onto the image
        dent_region = (dist_sq <= r_sq)
        for c in range(3):
            val = img[:, :, c].astype(np.float32) + shade
            img[:, :, c] = np.where(dent_region, np.clip(val, 0, 255).astype(np.uint8), img[:, :, c])

        instance_mask[dent_region] = inst_id
        bbox, centroid, area = self._compute_mask_stats(instance_mask, inst_id)
        quadrant = self._determine_quadrant(centroid[0], centroid[1])

        return DefectInstance(
            instance_id=f"def_{inst_id}",
            class_name="dent",
            bbox_xywh=bbox,
            centroid_xy=centroid,
            area_px=area,
            mask_value=inst_id,
            visible=True,
            quadrant=quadrant,
        )

    def inject_pitting(
        self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int
    ) -> DefectInstance:
        """
        Injects a localized cluster of circular casting pores / corrosion pits.
        """
        w, h = self.width, self.height
        num_pits = self.py_rng.randint(3, 6)
        pit_mask = np.zeros((h, w), dtype=np.uint8)
        prev_pt = None

        for _ in range(num_pits):
            px = int(np.clip(cx + self.py_rng.randint(-14, 14), 15, w - 15))
            py = int(np.clip(cy + self.py_rng.randint(-14, 14), 15, h - 15))
            r = self.py_rng.randint(6, 12)

            # Circular pit
            cv2.circle(pit_mask, (px, py), r, 255, -1)
            if prev_pt is not None:
                cv2.line(pit_mask, prev_pt, (px, py), 255, max(4, r // 2))
            prev_pt = (px, py)

            # Shading: dark core + bright specular rim
            for c in range(3):
                # specular rim
                rim = np.zeros((h, w), dtype=np.uint8)
                cv2.circle(rim, (px + 1, py + 1), r + 2, 255, 1)
                img[:, :, c] = np.where(rim > 0, np.clip(img[:, :, c].astype(np.int16) + 60, 0, 255).astype(np.uint8), img[:, :, c])

                # dark inner cavity
                core = np.zeros((h, w), dtype=np.uint8)
                cv2.circle(core, (px, py), r, 255, -1)
                img[:, :, c] = np.where(core > 0, np.clip(img[:, :, c].astype(np.int16) - 100, 0, 255).astype(np.uint8), img[:, :, c])

        instance_mask[pit_mask > 0] = inst_id
        bbox, centroid, area = self._compute_mask_stats(instance_mask, inst_id)
        quadrant = self._determine_quadrant(centroid[0], centroid[1])

        return DefectInstance(
            instance_id=f"def_{inst_id}",
            class_name="pitting",
            bbox_xywh=bbox,
            centroid_xy=centroid,
            area_px=area,
            mask_value=inst_id,
            visible=True,
            quadrant=quadrant,
        )

    def inject_stain(
        self, img: np.ndarray, instance_mask: np.ndarray, inst_id: int, cx: int, cy: int
    ) -> DefectInstance:
        """
        Injects a diffuse thermal oxidation or chemical discoloration stain patch.
        """
        w, h = self.width, self.height
        rx = self.py_rng.randint(35, 65)
        ry = self.py_rng.randint(25, 50)
        angle = self.py_rng.randint(0, 180)

        overlay = np.zeros((h, w), dtype=np.float32)
        cv2.ellipse(overlay, (cx, cy), (rx, ry), angle, 0, 360, 1.0, -1)
        feathered = cv2.GaussianBlur(overlay, (21, 21), 0)

        # Thermal heat tint: yellowish/brownish discoloration
        # Darkens green/blue slightly more than red
        stain_mask = feathered > 0.25
        delta_r = feathered * 35.0
        delta_g = feathered * 55.0
        delta_b = feathered * 75.0

        img[:, :, 0] = np.clip(img[:, :, 0].astype(np.float32) - delta_r, 0, 255).astype(np.uint8)
        img[:, :, 1] = np.clip(img[:, :, 1].astype(np.float32) - delta_g, 0, 255).astype(np.uint8)
        img[:, :, 2] = np.clip(img[:, :, 2].astype(np.float32) - delta_b, 0, 255).astype(np.uint8)

        instance_mask[stain_mask] = inst_id
        bbox, centroid, area = self._compute_mask_stats(instance_mask, inst_id)
        quadrant = self._determine_quadrant(centroid[0], centroid[1])

        return DefectInstance(
            instance_id=f"def_{inst_id}",
            class_name="stain",
            bbox_xywh=bbox,
            centroid_xy=centroid,
            area_px=area,
            mask_value=inst_id,
            visible=True,
            quadrant=quadrant,
        )

    def generate_scene(
        self,
        image_id: str = "img_00001",
        surface_type: SurfaceType | str = SurfaceType.BRUSHED_STEEL,
        defect_classes: Optional[List[str]] = None,
        min_instances: int = 1,
        max_instances: int = 3,
        lighting: str = "normal",
        noise_level: float = 0.02,
        blur: str = "none",
    ) -> DefectScene:
        """
        Generates a complete DefectScene with RGB image, binary mask, and annotations.
        """
        w, h = self.width, self.height

        # 1. Generate clean substrate
        clean_substrate = generate_surface_texture(
            surface_type=surface_type,
            width=w,
            height=h,
            seed=self.seed,
            lighting=lighting,
            noise_level=noise_level,
        )
        rgb_image = clean_substrate.copy()

        # 2. Setup instance mask
        instance_mask = np.zeros((h, w), dtype=np.uint8)
        instances: List[DefectInstance] = []

        # Available classes
        if defect_classes is None:
            available_classes = ["scratch", "crack", "dent", "pitting", "stain"]
        else:
            available_classes = [c.lower() for c in defect_classes if c.lower() != "none"]

        # Clean control check
        if not available_classes or (defect_classes and "none" in [c.lower() for c in defect_classes] and len(defect_classes) == 1):
            target_count = 0
        else:
            target_count = self.py_rng.randint(min_instances, max(min_instances, max_instances))

        # 3. Robust candidate-level defect placement with verified mask separation
        # Pitting requires 75px kernel separation to prevent merging under the validator's 65px morphological close
        kernel_size = 75 if any(c == "pitting" for c in available_classes) else 45
        sep_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        margin = 60
        max_attempts_per_defect = 75

        for idx in range(1, target_count + 1):
            chosen_class = self.py_rng.choice(available_classes)
            placed = False

            for attempt in range(max_attempts_per_defect):
                cx = self.py_rng.randint(margin, w - margin)
                cy = self.py_rng.randint(margin, h - margin)

                cand_img = rgb_image.copy()
                cand_inst_mask = np.zeros((h, w), dtype=np.uint8)

                if chosen_class == "scratch":
                    inst = self.inject_scratch(cand_img, cand_inst_mask, idx, cx, cy)
                elif chosen_class == "crack":
                    inst = self.inject_crack(cand_img, cand_inst_mask, idx, cx, cy)
                elif chosen_class == "dent":
                    inst = self.inject_dent(cand_img, cand_inst_mask, idx, cx, cy)
                elif chosen_class == "pitting":
                    inst = self.inject_pitting(cand_img, cand_inst_mask, idx, cx, cy)
                elif chosen_class == "stain":
                    inst = self.inject_stain(cand_img, cand_inst_mask, idx, cx, cy)
                else:
                    inst = self.inject_scratch(cand_img, cand_inst_mask, idx, cx, cy)

                cand_defect_mask = (cand_inst_mask == idx)
                if not np.any(cand_defect_mask):
                    continue

                # Verify mask-level non-overlap and minimum visual separation against already placed defects
                if len(instances) > 0:
                    existing_mask = (instance_mask > 0).astype(np.uint8)
                    dilated_existing = cv2.dilate(existing_mask, sep_kernel)
                    if np.any(cand_defect_mask & (dilated_existing > 0)):
                        continue

                # Candidate is verified non-overlapping and distinguishable: commit to scene
                rgb_image = cand_img
                instance_mask[cand_defect_mask] = idx
                instances.append(inst)
                placed = True
                break

            if not placed:
                # If cannot find spaced position after max attempts, break safely
                pass

        # 4. Phase 2.3: Recalculate exact geometry after final rendering
        for inst in instances:
            im = (instance_mask == inst.mask_value)
            coords = np.argwhere(im)
            if len(coords) > 0:
                inst.area_px = int(len(coords))
                ymin, xmin = coords.min(axis=0)
                ymax, xmax = coords.max(axis=0)
                inst.bbox_xywh = [int(xmin), int(ymin), int(xmax - xmin + 1), int(ymax - ymin + 1)]
                inst.centroid_xy = [float(coords[:, 1].mean()), float(coords[:, 0].mean())]
                inst.quadrant = self._determine_quadrant(inst.centroid_xy[0], inst.centroid_xy[1])

        # Apply deterministic blur condition if requested
        if blur in ["gaussian", "slight", "medium", "heavy", "motion"]:
            if blur in ["slight", "gaussian"]:
                rgb_image = cv2.GaussianBlur(rgb_image, (5, 5), sigmaX=1.2)
                clean_substrate = cv2.GaussianBlur(clean_substrate, (5, 5), sigmaX=1.2)
            elif blur in ["medium", "heavy"]:
                rgb_image = cv2.GaussianBlur(rgb_image, (9, 9), sigmaX=2.5)
                clean_substrate = cv2.GaussianBlur(clean_substrate, (9, 9), sigmaX=2.5)
            elif blur == "motion":
                size = 7
                kernel_motion = np.zeros((size, size))
                kernel_motion[int((size - 1) / 2), :] = np.ones(size) / size
                rgb_image = cv2.filter2D(rgb_image, -1, kernel_motion)
                clean_substrate = cv2.filter2D(clean_substrate, -1, kernel_motion)

        # 4. Binary mask: uint8 with 255 for defect pixels, 0 for background
        binary_mask = np.where(instance_mask > 0, 255, 0).astype(np.uint8)

        return DefectScene(
            image_id=image_id,
            rgb_image=rgb_image,
            clean_substrate=clean_substrate,
            binary_mask=binary_mask,
            instance_mask=instance_mask,
            instances=instances,
            surface_type=str(surface_type),
            seed=self.seed,
            render_conditions={
                "surface": str(surface_type),
                "lighting": lighting,
                "blur": blur,
                "noise_level": noise_level,
                "target_instances": target_count,
            },
        )
