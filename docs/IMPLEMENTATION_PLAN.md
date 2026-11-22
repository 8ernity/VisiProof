# Implementation Plan — VisiProof AI (three-person hackathon team)

This supersedes the old chart/gauge-first `IMPLEMENTATION_PLAN.md`. The order is dependency-driven; no arbitrary time estimates or claims that work has already been completed.

## Phase 0 — Audit, licensing and contracts (blocking)

- [ ] Save baseline code/test results from `Visual_Task_Factory(2).zip`.
- [ ] Read the Project Guide, PRD, source evidence and security notes.
- [ ] Clone/inspect/pin exact commits of IndustrialDefectLib, AutoDefect-CV, MMAD in isolated environments.
- [ ] Check each package's source, dependency files, assets, license grants and model/data redistribution terms.
- [ ] Run tiny safe upstream examples, note exact commands/results.
- [ ] Freeze canonical image/mask/annotation/task/answer schemas; lock team interfaces.

**Gate 0:** a reproducible source/dependency manifest, license decisions, baseline tests and agreed schemas. If MMAD reuse rights remain unclear, **use methodology only**.

## Phase 1 — First verified synthetic sample (P0)

- [ ] Use AutoDefect-CV-inspired procedural **metal** surface generator for an image with one or more visible defects.
- [ ] Save RGB PNG, same-resolution binary/instance mask PNG, annotation JSON, config and seed.
- [ ] Use connected components/polygon masks to independently recompute areas, boxes, positions and counts.
- [ ] Generate five deterministic questions (one per guide category) and typed reference answers.
- [ ] Render image evidence; reject invisible/ambiguous instances.
- [ ] Human-review at least one example with image and overlay.

**Gate 1:** one complete reproducible `image → masks → annotations → five QAs → independent validation` record; negative tests reject corrupted answers/masks.

## Phase 2 — Five classes, variation, difficulty and batch (P0)

- [ ] Validate semantic class support for crack/scratch/pitting/discoloration from AutoDefect-CV.
- [ ] Implement **dent** only with validated geometry/visual cues and matching masks; otherwise mark unsupported rather than fabricate it.
- [ ] Add IndustrialDefectLib variation when the assigned semantic label can be defended.
- [ ] Vary defect count, size, placement, texture, blur/noise and lighting with explicit bounds.
- [ ] Distinguish five question categories from five difficulty levels; reject underspecified questions.
- [ ] Generate a small benchmark batch (e.g. 25 images and multiple questions per image); record accepted/rejected and class coverage.
- [ ] Persist image+task counts separately and split model/public vs answer/private exports.

**Gate 2:** 25+ images where feasible, real masks, multi-question records, reproducible manifests, clean public ZIP.

## Phase 3 — Multimodal evaluation and analysis (P0)

- [ ] Reuse existing FastAPI evaluator and typed scorer; audit ambiguity, negation, number parsing and evidence leakage.
- [ ] Configure two real supported VLMs with user-provided server-side credentials; use same image/question set.
- [ ] Track success/error/skipped separately; calculate category/difficulty/defect/condition accuracy and latency.
- [ ] Inspect two or more incorrect model answers with ground-truth evidence and clear explanation.
- [ ] Run sensitivity/robustness comparisons only on paired conditions with the same underlying scene/answer.

**Gate 3:** actual two-model comparison if credentials permit; otherwise explicitly BLOCKED and demonstrate contract tests without fake accuracy.

## Phase 4 — VisiProof AI web interface (P0)

- [ ] Rebrand current Next.js shell and preserve chosen colorful claymorphism; remove unrelated upstream project branding.
- [ ] Update Generator to manufacturing controls and show generated preview.
- [ ] Update Explorer for real images/questions/conditions, and reviewer for protected masks/boxes/answer calculations.
- [ ] Update Evaluation and Results to real model/category analysis, not mock prefilled numbers.
- [ ] Verify all visible buttons, forms, exports, progress/error states and responsive layout against API.

**Gate 4:** browser walkthrough from generation to export and two-model result without manual scripts.

## Phase 5 — Security, clean install and judging demo (P0)

- [ ] Complete threat-model tests, licensing notices, reproducibility and performance checks.
- [ ] From a clean environment: install, run tests/build, generate one image, validate, export, evaluate.
- [ ] Run exact `DEMO_PLAN.md` script and capture real output screenshots.
- [ ] Update `FINAL_VERIFICATION_REPORT.md` with PASS / FAIL / BLOCKED / NOT TESTED and logs.

## Parallel work ownership, per Project Guide pp. 6–7

| Owner | Main responsibility | Concrete files/outputs | Integration handshake |
|---|---|---|---|
| Member 1 — Image/CV | Surfaces, defects, masks, annotations, rendering variations | `defects/surfaces.py`, `generation.py`, `annotations.py` + PNG/JSON fixtures | Delivers `DefectScene` + image/mask files, verified against schema |
| Member 2 — Benchmark | Five question categories, independent validation, difficulty, scoring tests | `defects/questions.py`, `difficulty.py`, `validation.py`, scorer tests | Consumes Member 1's stable scene contract, emits Task + Answer + Validation |
| Member 3 — Platform | FastAPI, model adapters, SQLite/export, dashboard, deployment | `services/api/`, `apps/web/`, evaluator/storage/exporter | Consumes canonical tasks; prohibits answer leakage; provides working UI |

**Integration cadence:** All members agree on JSON/PNG fixture in Phase 0, integrate the vertical slice in Phase 1, and avoid independent incompatible schema designs. Each member maintains tests for the shared contract.

## Stop/go rules

Stop scope expansion if ground truth cannot be checked independently, a defect cannot be seen from the image, licenses are unresolved, reviewer keys leak, model calls receive answer keys, or the demo cannot run end-to-end. Correctness beats image volume and visual polish.
