# Coding Agent Instructions — VisiProof AI Migration

**Read this entire file before code edits.** Scope: update the user's existing `Visual_Task_Factory(2).zip` application to match the 12-page `VisiProof_AI_Project_Guide.pdf`, using the documented best features of IndustrialDefectLib, AutoDefect-CV and MMAD **only where appropriate and legally allowed**.

## Priority order

1. Read `PRD.md`, `MIGRATION_PLAN.md`, `IMPLEMENTATION_PLAN.md`, `REPOSITORY_EVIDENCE.md`, `SECURITY.md`.
2. Inspect the **actual source**, record baseline tests, inspect current source/security behavior; never assume earlier audit claims still pass.
3. Verify external repos' pinned commit hashes, licenses, dependency/asset terms and safe example commands.
4. Implement canonical `DefectScene` schema + one image/mask generator + five deterministic question categories + independent checks **before the frontend**.
5. Integrate with existing orchestrator/storage/exporter/evaluator and API routes.
6. Rebrand/refactor frontend to **VisiProof AI** with the user's colorful claymorphic direction; preserve functional controls and avoid upstream project names in branding.
7. Run tests and clean-environment end-to-end demo; update `FINAL_VERIFICATION_REPORT.md` with exact evidence.

## Non-negotiable scope restrictions

- **Do not rebuild** the app or change FastAPI/Next.js/SQLite architecture unnecessarily.
- **Do not** merge whole external codebases, download full MMAD datasets, or introduce unrelated AI agents/RAG/training pipelines.
- **Do not** copy MMAD/AutoDefect code or textures until their exact reuse rights are established. MIT README claim alone may not be sufficient proof of file-level rights; follow the source license file.
- **Do not** treat IndustrialDefectLib `nsa`/`cutpaste` synthesis modes as verified semantic `scratch/crack/dent/pitting/stain` labels.
- **Do not** claim dents work without implementing/testing them; disable unsupported options.
- **Do not** trust generator metadata alone for correctness or rely on a model's answer to verify ground truth.
- **Do not** expose masks/answer keys/validator private details to model calls or public exports.
- **Do not** use embedded default reviewer secrets, query-parameter credentials or unprotected paid model endpoints.
- **Do not** turn visually attractive mockups into functional claims; all charts require real data.
- **Do not** claim successful execution when unrun; mark BLOCKED/NOT TESTED.

## Required source code map

Existing target files: `packages/benchmark/schemas.py`, `orchestrator.py`, `storage.py`, `exporter.py`, `evaluator.py`; `services/api/routers/{families,runs,evaluations}.py`; `services/api/{config,dependencies,main}.py`; `apps/web/components/{GeneratorView,ExplorerView,ReviewerDrawer,EvaluationView,ResultsView}.tsx`; `apps/web/lib/api.ts`.

New proposed files: `packages/benchmark/defects/{surfaces,generation,annotations,questions,difficulty,validation}.py`; `packages/benchmark/adapters/{autodefect_adapter,industrialdefect_adapter,mmad_eval_adapter}.py`. Create only modules needed by real working pipeline; adapt names to actual source where justified, documenting changes.

## Acceptance requirements

A real run must produce at least one synthetic manufacturing RGB image, separate mask, per-instance annotations, five image-answerable questions, independently validated keys, secure exports, and evaluation contracts. Two real models are the final target, subject to configured API credentials. Must include negative tests for mask/answer tampering, scoring ambiguity and answer leakage.

## Delivery format

Return a **working source tree**, updated Markdown docs, dependency lock, environment template, tests, actual generated sample and `FINAL_VERIFICATION_REPORT.md` with table of PASS/FAIL/BLOCKED/NOT TESTED. Never submit documentation alone as completed application. Do not push or spend API credits without explicit permission.
