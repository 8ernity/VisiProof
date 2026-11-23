# Member 2 — Computer Vision & Benchmark Engineering Task Guide
**VisiProof AI • Innodata Hackathon Track 2: Visual Task Factory**

**Implemented and independently verified on 2026-11-23.** All 17 original CV acceptance tests are enabled. See [current evidence](../../FINAL_VERIFICATION_REPORT.md) and [agent approval history](../member2_agent_progress.md). The AutoDefect and IndustrialDefect adapters use original CPU implementations; no external code or assets were copied.

Welcome, Member 2! You own the **Computer Vision Defect Generation, Surface Synthesis, Question Construction, and Independent Scientific Validation Engine**.

This document defines your complete technical scope, canonical interfaces, function signatures, input/output specifications, and acceptance tests.

---

## 1. Scope of Responsibility

You are responsible for implementing the following files in `packages/benchmark/`:

```text
packages/benchmark/defects/
├── surfaces.py       # Metallic/ceramic substrate texture generator
├── generation.py     # Procedural defect generation engine
├── questions.py      # 5 question categories across L1-L5 difficulty
└── validation.py     # Independent ground-truth scientific validation pipeline

packages/benchmark/adapters/
├── autodefect_adapter.py        # Adapter for AutoDefect-CV algorithms
└── industrialdefect_adapter.py  # CutPaste anomaly synthesis adapter
```

---

## 2. Technical Requirements

### 1. Five Manufacturing Defect Classes (`DefectType`)
In `packages/benchmark/defects/generation.py`, implement realistic synthesis for:
- `scratch`: Linear high-aspect-ratio abrasion groove with bright specular highlight rim and dark central core.
- `crack`: Irregular multi-point branching fracture line using a 2D random walk.
- `dent`: 3D physical surface depression with directional lighting highlight and shadowed depression gradient.
- `pitting`: Multi-pore localized corrosion clusters with localized micro-cavities.
- `stain`: Non-topographical surface discoloration / oxidation patch.
- `none`: Clean defect-free control surface (0 defects, blank mask).

### 2. Defect-Free Substrates & Render Controls
In `packages/benchmark/defects/surfaces.py`, implement `generate_surface_texture(...)`:
- **Substrates:** `brushed_steel`, `milled_aluminum` (CNC concentric tool-marks), `ceramic_tile` (low-frequency glaze), `galvanized_steel` (crystalline spangle zinc bloom).
- **Lighting profiles:** `normal`, `dim` (0.75x attenuation), `harsh` (gradient wash across diagonal), `specular` (Gaussian glancing hotspot).
- **Noise & Blur:** Gaussian and motion blur injection.

### 3. Instance Segmentation Masks & Geometry
- **Binary Mask:** Single `uint8` 2D array `(H, W)` where pixels are strictly `{0, 255}`.
- **Instance Mask:** `uint8` 2D array `(H, W)` where each defect instance is labeled with its integer index (`1, 2, ...`).
- **Spatial Separation:** Enforce spatial dilation (`cv2.dilate` with 45–75px separation kernel) so two defect instances never overlap or merge into one connected component!
- **Bounding Boxes:** Compute exact tight bbox `[x_min, y_min, w, h]` directly from mask coordinates.
- **Centroids & Areas:** Compute centroid `[cx, cy]` and exact non-zero pixel count `area_px`.

### 4. Canonical Data Contract: `DefectScene`
Your generator must return a fully initialized `DefectScene` defined in `packages/benchmark/defects/annotations.py`:
```python
class DefectScene:
    image_id: str
    rgb_image: np.ndarray          # Shape (H, W, 3), uint8
    clean_substrate: np.ndarray    # Base texture before defect injection
    binary_mask: np.ndarray        # Shape (H, W), uint8 in {0, 255}
    instance_mask: np.ndarray      # Shape (H, W), uint8 with integer labels
    instances: List[DefectInstance]
    surface_type: str
    seed: int
    render_conditions: Dict[str, Any]
```

### 5. Five Question Categories across L1–L5
In `packages/benchmark/defects/questions.py`, implement `DefectQuestionFactory.generate_task(...)`:
- **Categories:**
  1. `identification`: "What type of defect is visible on the inspected metal surface?" (with optional Target A marker for multi-defect scenes).
  2. `counting`: "How many distinct defects are visible on the metal surface?" (progressing to half-plane or class-conditioned counts at higher difficulty).
  3. `spatial`: "In which quadrant of the surface is the largest visible defect located?" (`top-left`, `top-right`, `bottom-left`, `bottom-right`).
  4. `comparison`: "Which marked defect has the larger surface area, Defect A or Defect B?" (Precondition: >= 2 defects required; area delta must be >= 5%).
  5. `region`: "Is there any visible defect located inside highlighted inspection Zone 1?"
- **Difficulty Levels (L1 to L5):**
  - **L1:** High-contrast single defect, whole-image category/count.
  - **L2:** Two defects, spatial quadrant localization or half-plane count.
  - **L3:** Comparative extremum (largest vs smallest area).
  - **L4:** Class-conditioned compound reasoning ("Count only scratches").
  - **L5:** Multi-attribute boundary reasoning ("Defect located within 50px of border").

### 6. Independent Ground-Truth Validation Pipeline
In `packages/benchmark/defects/validation.py`, implement `IndependentDefectValidator`:
- Must perform separate morphological closing (`(65, 65)` kernel for pitting) and OpenCV connected-component analysis (`cv2.connectedComponentsWithStats`).
- Must verify:
  1. `mask_shape_alignment` and binary value integrity `{0, 255}`.
  2. `component_count_match`: Connected components must exactly match `len(scene.instances)`.
  3. `contrast_delta_check`: Minimum contrast delta $>12.0$ against clean substrate.
  4. `bbox_tightness`: Bbox delta must not exceed 1 pixel.
  5. `answer_recomputation`: Recompute counting, spatial quadrant, and comparison answers directly from mask pixels to ensure reference answers are strictly correct!

---

## 3. Required Signatures to Implement

### `packages/benchmark/defects/surfaces.py`
```python
def generate_surface_texture(
    surface_type: SurfaceType | str = SurfaceType.BRUSHED_STEEL,
    width: int = 512,
    height: int = 512,
    seed: int = 42,
    lighting: str = "normal",
    noise_level: float = 0.02,
) -> np.ndarray: ...
```

### `packages/benchmark/defects/generation.py`
```python
class DefectGenerator:
    def __init__(self, width: int = 512, height: int = 512, seed: int = 42): ...
    def reseed(self, seed: int) -> None: ...
    def generate_scene(
        self,
        image_id: str,
        surface_type: SurfaceType | str = SurfaceType.BRUSHED_STEEL,
        defect_classes: Optional[List[str]] = None,
        min_instances: int = 1,
        max_instances: int = 4,
        lighting: str = "normal",
        noise_level: float = 0.02,
        blur: str = "none",
    ) -> DefectScene: ...
```

### `packages/benchmark/defects/questions.py`
```python
class DefectQuestionFactory:
    def __init__(self, seed: int = 42): ...
    def reseed(self, seed: int) -> None: ...
    def generate_task(
        self,
        scene: DefectScene,
        category: QuestionCategory | str,
        difficulty: int = 1,
        task_id: str = "task_001",
        run_id: str = "run_001",
    ) -> Tuple[Dict[str, Any], Dict[str, Any], np.ndarray]:
        # Returns (task_dict, answer_key_dict, challenge_rgb_image)
        ...
```

### `packages/benchmark/defects/validation.py`
```python
class IndependentDefectValidator:
    def __init__(self, min_contrast_delta: float = 12.0, min_area_px: int = 15): ...
    def validate_scene(self, scene: DefectScene) -> Tuple[bool, Dict[str, Any]]: ...
    def validate_task_and_answer(
        self, scene: DefectScene, task: Dict[str, Any], key: Dict[str, Any]
    ) -> Tuple[bool, Dict[str, Any]]: ...
```

---

## 4. Verification & Testing

Your acceptance tests are ready in `tests/test_defect_benchmark.py`.
The implementation removes all 17 pending-CV skip decorators while preserving the original assertions.

Run your tests using:
```bash
.venv\Scripts\python.exe -m pytest tests/test_defect_benchmark.py -v
```
All 17 acceptance tests should pass green upon completion.
