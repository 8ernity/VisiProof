# Audit Baseline — Historical App vs New VisiProof Migration

## Evidence available

- The user's `Visual_Task_Factory(2).zip` was inspected for source filenames, selected class/interface definitions, server routes, and frontend dependencies.
- It contains `apps/web/`, `services/api/`, `packages/benchmark/`, tests, research code and existing Markdown docs.
- Existing engine classes include `GenerationSpec`, `TaskRecord`, `AnswerKeyRecord`, `ValidationReportRecord`, `RunManifest`, `ModelPrediction`, `EvaluationSummary`; `BenchmarkOrchestrator`, `DatasetExporter`, `MultimodalEvaluator`, `OpenRouterVisionProvider`.
- Existing FastAPI routes cover family metadata, run generation/tasks/review/image/export, evaluations and health. Existing Next.js components include Generator, Explorer, Evaluation, Results, Reviewer and navigation.
- Previous audits (2026-11-17/19) described **chart/gauge** PoCs and tests. They are **historical evidence only** and must not be reused as VisiProof manufacturing validation results.

## What has NOT been established by this documentation update

- New manufacturing code is not yet integrated into the app.
- IndustrialDefectLib, AutoDefect-CV and MMAD have not been executed by this documentation workflow.
- Missing `dent` support is not solved merely by specifying an adapter.
- No VisiProof real-model evaluation, new frontend build or complete production security run was performed.

## Inherited issues to re-test

- Earlier versions showed scoring false positives for negated/multiple-choice answers.
- A prior version had a predictable reviewer secret for development mode; this must never ship in a public deployment.
- Privileged API operations/public exports historically required anti-leakage hardening.
- New upstream dependencies can reintroduce Python/Node version conflicts or oversized download requirements.

## Required evidence artifacts after migration

`FINAL_VERIFICATION_REPORT.md` should provide the exact source commit, upstream commits, Python/Node/platform versions, clean install commands, tests and outcomes, sample generated RGB/mask/annotation/question/answer, negative validation tests, public export contents, provider contract/live evaluation evidence, frontend build/browser demo and remaining risk list.

**Status:** VisiProof AI migration specified; implementation and integration execution **PENDING**.
