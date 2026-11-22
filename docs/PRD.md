# Product Requirements Document — VisiProof AI

## 1. Problem statement alignment

The Track 2 submission must choose a meaningful image family and visual-understanding problem, programmatically generate synthetic images/questions/verifiable answers, ensure tasks have sufficient visible evidence, validate answers independently from the evaluated model, and analyze multimodal AI strengths and weaknesses.

**Chosen family/application:** industrial/manufacturing **metal-surface quality-inspection reasoning**. Incorrect defect interpretation can falsely reject good parts or miss defects, making error analysis meaningful. VisiProof AI **benchmarks** models, not controls manufacturing systems.

## 2. Personas and workflows

- **Benchmark builder:** picks image parameters, question types, levels and seeds, generates a reproducible dataset, inspects rejections.
- **Authorized reviewer:** sees masks, bounding boxes, oracle derivations and validator details, audits ambiguous samples, exports restricted keys.
- **Evaluator:** selects generated accepted tasks and 2+ configured vision models, runs identical inputs and compares scores and failures.

## 3. P0 features (must work)

| ID | Feature / expected behavior | Acceptance evidence |
|---|---|---|
| P0-1 | Generate synthetic clean metal surfaces and overlay visible defects | Saved PNG, same-size PNG mask, instance metadata |
| P0-2 | Support **scratch, crack, pitting, stain/discoloration**; **dent** after implementation and validation | Per-class fixture and mask test; unsupported class must not be selectable |
| P0-3 | Record count, class, area, normalized/absolute location, per-instance bounding box, segmentation mask | Machine-validated annotation JSON and visual overlay |
| P0-4 | Produce identification, counting, spatial, comparison and region questions | At least one valid test for each; only when sufficient evidence exists |
| P0-5 | Derive answers deterministically from source scene; verify independently | Tampered metadata/image rejected; human audit sample |
| P0-6 | Difficulty levels 1–5 with measured distinctions | Task type vs difficulty documented; distribution and sanity tests |
| P0-7 | Run 2 configured multimodal models against same tasks | Captured requests excluding answers; real provider results labeled by model |
| P0-8 | Score predictions and display exact errors by type/difficulty/condition | Regression tests, inspectable prediction records, correct denominators |
| P0-9 | Explore images/tasks, show protected overlays and verification status | All controls connected to real backend, permission tests |
| P0-10 | Export accepted public tasks and separate restricted answer/mask records | Public ZIP content audit, JSONL round-trip, no private data leakage |

**Credentials caveat:** If paid provider credentials are unavailable, provider contract tests should pass with stub transport and real evaluation remains marked **BLOCKED**, not falsely complete.

## 4. Image/defect scope

The guide defines five intended classes: scratches, cracks, dents, pitting and surface stains. Distinguish **semantic defect classes** from upstream IndustrialDefectLib algorithm modes (`nsa`, `cutpaste`, etc.); those are not one-to-one labels. A generator is not permitted to assign `dent` or `crack` merely because it created an arbitrary anomaly patch.

The primary P0 source is AutoDefect-CV's procedural metal-surface generator. IndustrialDefectLib may be used for mask-generating variations **only when image/mask labels remain truthful**. A small validated dent-rendering extension is explicitly required if the existing repos cannot generate dents; otherwise it remains an honest scoped gap and is disabled in the UI.

Use rights-cleared defect-free surface textures where needed. Keep at least one code-only, no-download generation path for reliable demos.

## 5. Benchmark design

**Question categories (different from difficulty):**

- Identification: which visible defect type(s) appear?
- Counting: how many separate defects are visible?
- Spatial: where is a referenced defect?
- Comparison: which defect is largest by a declared measure?
- Region: how many/which defects occur within a visible highlighted region?

**Difficulty dimensions:** number of instances, size, contrast, clutter, overlap, multi-step reasoning, noise/blur/lighting. Avoid ambiguous boundary cases; labels/regions must be visible without hidden annotations.

**Primary scoring:** exact/normalized multiple-choice, integers, canonical class labels and location bins, with explicit numeric tolerance. **Optional conditional scoring:** bounding-box IoU when model outputs a box; segmentation IoU only if a model returns a mask. Do not show F1/IoU just because ground-truth masks exist.

## 6. Essential analytics

Task acceptance/rejection rate; accuracy by question category, difficulty, defect class and visual condition; request failures separated from incorrect answers; model latency; actual representative prediction failures with reference answer and evidence (authorized view). Present synthetic-domain limitations prominently.

## 7. Non-goals for the hackathon

- Training a new detector from scratch; production quality-control decisions.
- Multi-industry benchmarking, live cameras, hardware automation.
- Arbitrary LLM-generated Python execution, RAG/agents/vector DBs.
- Full MMAD dataset mirror or claiming standardized MMAD leaderboards.
- Unsupported real-world accuracy claims, guaranteed photorealism, 100% success promises.
- Complex multi-tenant collaboration, team assignments, notifications or paid billing features.

## 8. Definition of done

A complete browser demonstration from configuration to new image/mask/QA creation, independent validation and model comparison, plus a clean-install test log, screenshots from actual runs, license record, security negative tests and a reproducible source commit. An attractive UI alone does not satisfy this PRD.
