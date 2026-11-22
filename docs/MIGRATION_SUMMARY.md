# VisiProof AI Documentation Migration — Delivery Notes

This package updates the prior Visual Task Factory Markdown specifications for the new **manufacturing surface-defect benchmark** described in `VisiProof_AI_Project_Guide.pdf`.

## Updated from the earlier docs

`README.md`, `PRD.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `INTEGRATION_PLAN.md`, `TECH_STACK.md`, `DATA_SCHEMA.md`, `API.md`, `FEATURES.md`, `UI_SPEC.md`, `TESTING.md`, `SECURITY.md`, `SECURITY_ARCHITECTURE.md`, `THIRD_PARTY.md`, `SETUP.md`, `DEPLOYMENT.md`, `AGENTS.md`, `AUDIT_BASELINE.md`.

## Newly created for the VisiProof migration

`MIGRATION_PLAN.md`, `DEFECT_GENERATION_SPEC.md`, `BENCHMARK_VALIDATION_SPEC.md`, `REPOSITORY_EVIDENCE.md`, `DEMO_PLAN.md`, `FINAL_VERIFICATION_REPORT_TEMPLATE.md`.

## Source grounding

- User's current code archive: `Visual_Task_Factory(2).zip` (code structure/selected interfaces reviewed; not executed for this documentation update).
- User's 12-page `VisiProof_AI_Project_Guide.pdf`: manufacturing quality inspection, five defect types, synthetic image/masks, five question categories, independent checks, two or three models, three team roles, and demo flow.
- Public GitHub READMEs for IndustrialDefectLib, AutoDefect-CV and MMAD. Commit-specific source audit, actual dependency compatibility and license clearance remain tasks for the implementation agent.

## How to apply

1. Back up your existing app's `docs/` directory and `README.md`.
2. Copy the package's `docs/` into your app's `docs/` directory.
3. Supply the app source ZIP, Project Guide PDF and this docs folder to your coding agent.
4. Direct the agent to begin with `docs/AGENTS.md` and `docs/MIGRATION_PLAN.md`, then implement `docs/IMPLEMENTATION_PLAN.md` phase by phase.
5. Keep the old `FINAL_VERIFICATION_REPORT.md` as **historical** evidence, not the new product readiness report; use the template for fresh runs.

**No application source code has been changed by this documentation package.** It is an implementation-ready specification and migration blueprint, not a completed VisiProof AI release.
