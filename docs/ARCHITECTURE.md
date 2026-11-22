# Architecture — VisiProof AI
**Modular Team Development Split — Innodata Hackathon Track 2**

## Team Architectural Boundaries

To enable 3-member concurrent development, the VisiProof AI architecture is partitioned as follows:
- **Member 1 (Core Platform & Evaluation):** Preserves `services/api/`, SQLite persistence, orchestrator (`packages/benchmark/orchestrator.py`), exporter (`packages/benchmark/exporter.py`), and model evaluator (`packages/benchmark/evaluator.py`).
- **Member 2 (Computer Vision & Benchmark Engineering):** Implements `packages/benchmark/defects/` (generation, surfaces, questions, validation) and adapters (`autodefect_adapter.py`, `industrialdefect_adapter.py`).
- **Member 3 (Frontend & Data Visualization):** Implements `apps/web/` Next.js 15 UI, dashboards, data visualizations, and reviewer drawers.

For full contract details, see [docs/team/TEAM_OWNERSHIP.md](file:///D:/Projects/PROBE/docs/team/TEAM_OWNERSHIP.md) and [docs/team/INTEGRATION_CONTRACTS.md](file:///D:/Projects/PROBE/docs/team/INTEGRATION_CONTRACTS.md).

## Pipeline

```mermaid
flowchart TD
    UI[Next.js VisiProof UI] --> API[FastAPI + Pydantic]
    API --> JOB[Bounded generation orchestrator]
    JOB --> SURFACE[Controlled clean-surface renderer]
    SURFACE --> DEFECT[Defect generator adapter]
    DEFECT --> ART[RGB image + instance/binary masks]
    DEFECT --> SCENE[Structured scene + defect annotations]
    ART --> VALID[Independent pixel/mask validator]
    SCENE --> QA[Deterministic question + oracle]
    QA --> VALID
    VALID -->|accept| STORE[SQLite + file artifacts]
    VALID -->|reject| REJ[Private validation diagnostic]
    STORE --> EVAL[2+ VLM providers + typed scorer]
    EVAL --> METRICS[Accuracy + error analysis]
    STORE --> EXPORT[Public tasks / restricted answer key]
    METRICS --> UI
    EXPORT --> UI
```

## Preserve existing layers

- `apps/web/` is the Next.js 15 / React 19 / TypeScript / Tailwind presentation layer.
- `services/api/` is FastAPI with Pydantic validation and server-only credential handling.
- `packages/benchmark/` remains the generation/oracle/validation/evaluation boundary.
- SQLite stores run indices/metrics; immutable relative-path PNG/JSONL/Parquet files contain reproducible images and annotations.
- Existing evaluation abstractions (`BaseVisionProvider`, OpenRouter adapter, `MultimodalEvaluator`) are reused after regression testing.

## Upstream integration and constraints

**AutoDefect-CV:** procedural surface textures and defect annotations/masks; optionally adapt its OpenCV preprocessing, morphology, geometric features, inspection overlays. Its `generate-data` CLI output must be parsed/validated; do not equate classifier predictions with synthetic ground truth.

**IndustrialDefectLib:** optional synthesis methods. `DefectGenerator(...).genDefect(image, defectType=[...])` expects PIL input and returns **PyTorch tensors** for image and mask. Convert with shape/range checks, align the mask, and **do not** label generated anomalies with semantic classes unless verified.

**MMAD:** evaluation/task design reference. Its industrial benchmark uses 7 subtasks and model-specific scripts; it is not an interchangeable image generator or a guaranteed drop-in Python package. Use its methodology, question templates and evaluation ideas; copy code or dataset assets only after license/permissions verification.

## Proposed core interfaces

```python
@dataclass
class DefectScene:
    image_path: str
    semantic_instances: list[DefectInstance]
    mask_path: str                  # restricted image-level oracle
    width: int
    height: int
    seed: int
    render_conditions: dict
    provenance: dict

class DefectGenerator(Protocol):
    def generate(self, spec: DefectGenerationSpec, index: int) -> DefectScene: ...

class QuestionOracle(Protocol):
    def create(self, scene: DefectScene, task_type: str, difficulty: int) -> tuple[TaskRecord, AnswerKeyRecord]: ...

class ImageValidator(Protocol):
    def validate(self, scene: DefectScene, task: TaskRecord, key: AnswerKeyRecord) -> ValidationReportRecord: ...
```

These are **proposed application contracts**, not actual upstream APIs. Pydantic equivalents are specified in `DATA_SCHEMA.md`.

## Trust and data boundaries

| Data | Public model-facing? | Authorized reviewer? |
|---|---|---|
| Rendered challenge image | Yes | Yes |
| Visible question, explicit visible region marker | Yes | Yes |
| Seed and neutral task metadata | If not answer-revealing | Yes |
| Instance masks, boxes, hidden generator scene, answer derivation | **No** | Yes |
| Reference answers and oracle inputs | **No** | Yes |
| Public validator pass/fail flag | Only if it reveals no answer | Yes |

Model prompts must be assembled from an allowlisted **public** task projection, not by serializing a scene object and deleting fields. Reviewer endpoints enforce server authorization; client-side hidden tabs do not count.

## Reproducibility and integrity

Every run records seed, per-sample seed, code commit, upstream source revisions, renderer and library versions, input texture provenance, exact config, image/mask hashes, task-generator version, oracle/validator version, and scoring policy. Byte-identical reproduction is a **test goal within a pinned environment**, not a promise across GPU/OS/library changes.

## Validating rendered evidence

A scene may have correct metadata but an unanswerable image. Separate **scene truth** from **independent rendered evidence checks**: visible area/contrast/occlusion, mask-to-image alignment, class distinguishability, question operand visibility, label/region clarity. Sample manual reviewer decisions are required before declaring benchmark-ready.

## Job behavior

`queued → running → completed / failed / cancelled`. Persist generated, accepted, rejected, skipped and error counts independently. Use bounded workers; do not run huge datasets or long API calls synchronously on the request thread. No arbitrary generated Python executor in this design.
