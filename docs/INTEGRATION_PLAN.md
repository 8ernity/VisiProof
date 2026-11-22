# External Integration Plan — Manufacturing Benchmark

The current product is a **new manufacturing benchmark domain on the existing full-stack app**, not a merged clone of three repositories.

## 1. Adapter boundaries

### `autodefect_adapter.py` — initial generation candidate

- Invoke the verified procedural surface generator via a Python import or safe subprocess with **fixed, allowlisted commands** (no user-supplied shell fragments).
- Parse its generation output (`ground_truth.json` or actual API data) and reject unknown labels, missing masks and unsupported configurations.
- Normalize class names: `crack`, `scratch`, `pitting`, `discoloration` (possibly `stain` as validated alias), `none`.
- Require `dent` only once a class-specific method and evidence validator exist.
- Convert external bounding boxes/masks to the canonical coordinate convention (absolute pixel `[x,y,w,h]`, origin top-left); independently recompute and cross-check them.
- **Do not** trust its predicted inspection class as the sole independent validation of synthetic truth.

### `industrialdefect_adapter.py` — controlled variation candidate

- Pass a rights-cleared clean RGB PIL image to `DefectGenerator` using a documented method name.
- Convert `torch.Tensor` image and mask to uint8 RGB and mask arrays with explicit device/dtype/range handling.
- Reject empty masks, wrong shape, invalid pixel ranges, or image/mask misalignment.
- A method such as `cutpasteScar` may resemble a scar-like anomaly but is not automatically a human-validated scratch; **semantic labeling requires a separate classifier or review**.
- Make PyTorch optional (`extras` or isolated worker); do not force CPU demos to download models or gigabyte datasets.

### `mmad_eval_adapter.py` — evaluation conventions only (initially)

- **No MMAD source/data import by default** because license/redistribution permissions are unresolved.
- Define a self-contained question/category and model-evaluation configuration inspired by benchmark best practices; cite MMAD separately.
- Reuse `BaseVisionProvider`, `OpenRouterVisionProvider`, `MultimodalEvaluator` and typed scoring already in `packages/benchmark/evaluator.py`.
- If later approved, map MMAD task records into separate benchmark namespace (`source=mmad`) rather than claiming VisiProof images are MMAD official data.

## 2. Canonical adapter API (our types)

```python
class DefectSource(Protocol):
    def generate(self, request: DefectGenerationSpec, sample_seed: int) -> DefectScene: ...

class QuestionFactory(Protocol):
    def generate(self, scene: DefectScene, category: str, level: int) -> tuple[TaskRecord, AnswerKeyRecord]: ...

class IndependentValidator(Protocol):
    def validate(self, scene: DefectScene, task: TaskRecord, key: AnswerKeyRecord) -> ValidationReportRecord: ...
```

Translate Torch/PIL/NumPy records **at the adapter boundary**. Other parts of FastAPI, SQLite, and exports must not import upstream package internals.

## 3. Dependency and compatibility matrix

| Concern | Existing application | New component | Resolution |
|---|---|---|---|
| Python | 3.11 baseline, FastAPI/Pydantic v2 | Python CV repos | Verify import/packaging on clean 3.11 environment |
| Image | Pillow, Matplotlib | AutoDefect OpenCV/NumPy; IndustrialDefectLib PIL/Torch | Use uint8 RGB H×W×3, uint8 masks H×W |
| Model inference | OpenRouter via existing evaluator | MMAD has model-specific examples | Keep one secure server abstraction, add models only if runnable |
| Canonical labels | String task families/answers | Defect class enums | Version schemas, explicit alias mapping |
| Coordinates | Evidence references / points | boxes, masks, regions | 0-indexed pixel coordinates, top-left origin, half-open regions |
| Storage | SQLite + JSONL/Parquet + PNG | Additional mask/annotations | Restricted mask/keys and public images stored separately |
| Dataset size | Bounded current runs | Upstream corpora can be large | Only small code/assets needed for MVP; no full dataset downloads |
| Licenses | Current old upstream notices | New MIT/unclear terms | See `THIRD_PARTY.md`; do not copy unlicensed material |

## 4. Integration procedure

1. Build a stable fixture `DefectScene` containing RGB image, binary mask, one `scratch` instance, class-verified annotations and seed.
2. Adapt AutoDefect-CV generation; compare fixture output to real generated artifact and preserve original metadata.
3. Add independent pixel/mask and question-oracle tests; ensure a deliberately blanked mask or inverted answer fails.
4. Add controlled variation (IndustrialDefectLib) only if its outputs can be labelled honestly and pass checks.
5. Add five question categories and L1–L5 difficulty mapping, with strict disabled combinations.
6. Integrate with orchestrator/storage/exporter; inspect public ZIP byte-by-byte for private leakage.
7. Reuse model evaluator with response parsing and provenance; optionally map to MMAD-like evaluation categories.
8. Replace frontend domain options with metadata returned from `/api/v1/families` after tests pass.

## 5. Contract tests that must pass

- Generate image/mask/annotations for each supported class; preserve exact dimensions and orientation.
- Mask pixels correspond to changed/defective regions within validated tolerance; reject arbitrary ungrounded labels.
- Non-overlapping and overlapping instances have explicit counting convention.
- Bounding box encloses its mask, recomputed area matches metadata, position bins match centroid.
- A question cannot be emitted when its answer is not reliably recoverable from visible pixels.
- Same seed and pinned environment produce replayable samples; changes in upstream revision invalidate old hashes explicitly.
- Evaluation prompt excludes `reference_answer`, `oracle_inputs`, private `mask_path`, boxes and validation details.

## 6. Integration fallback decisions

- AutoDefect-CV copyright unclear → implement minimal original procedural metal renderer following published concepts, no source copying; retain provenance.
- IndustrialDefectLib too heavy or semantically ambiguous → optional disabled; baseline generator still works.
- MMAD source/data permission unclear → cite paper/methodology, continue with existing typed evaluator.
- Dents unproven → label UI capability as **not supported** until implemented/validated; don't silently replace with pitting.
