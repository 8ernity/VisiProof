# MVP improvement plan

Date: 2026-11-24. Branch `Talukdar`; preserve existing work. No commits, pushes or paid provider calls without explicit owner authorization.

## Owners and file boundaries

- Supervisor: phase decisions, independent review/tests/browser checks, this plan, audit/final reports, API/dataset/testing documentation, dependency audit and package script/lock changes when needed.
- Agent 1 (frontend): `ResultsView`, `DashboardView`, `ReviewerDrawer`, `Navbar`, `GeneratorView`, `EvaluationView`, `SettingsView`, page shared state, `lib/api.ts`, and dedicated frontend correctness tests/helpers. No Explorer edits.
- Agent 2 (backend): `storage.py`, `schemas.py`, `evaluator.py`, API config and runs/evaluations routers, dedicated backend/startup/provider tests. No frontend edits.
- Agent 3 (security and QA): `ExplorerView`, dedicated export/security frontend/backend tests and later independent integration QA. Other agents' production files stay read-only.

Exactly three implementation agents are used. Dependent tasks wait for supervisor approval; independent files may proceed in parallel. Shared contracts are recorded in the audit. Native surfaces/defect/question/validator algorithms remain unchanged unless a newly demonstrated regression requires a separately recorded exception.

## Phase sequence

1. **A — reproduce before fixing.** Fresh current-tree regression, current-source review, actual live reproduction of seven findings, failing behavior tests, root cause and evidence per issue. Deliver `post_integration_audit.md`.
2. **B — P1 correctness/security first.** Agent 2 supplies the narrowly required SQL count foundation; then Agent 1 fixes persisted statistics and Agent 3 separates public and reviewer export actions. Independently inspect actual ZIP contents, rendered percentages and missing-sample handling. Later-phase known red fixtures are not counted as failures of unrelated Phase B work.
3. **C — backend integrity.** Configure both storage paths consistently. Test actual server startup, create, stop/restart, persistence and second-environment isolation. Add safe additive simulation/provenance migration and verify old records remain. Frontend labels proven modes and excludes mock/unknown from live leaderboards.
4. **D — visualization and selection.** Unpadded specimen positioning with exact image/mask/SVG scaling; known-coordinate fixture at three viewports. Shared selected run ID across header/dashboard/explorer/results, three-run switching and refresh fallback. Fully visible practical header touch controls at mobile widths.
5. **E — incremental workflows.** Make configuration/seed/counts and generation stages clear without invented progress; expose accepted/rejected status and sanitized rejection reasons; useful loading/empty/error/success feedback. Render persisted numerator/denominator, category/difficulty, model/provider, failed-request and latency metrics. Preserve stable dataset IDs/versions/seeds and public/private schema clarity. Make provider timeouts/invalid responses/partial results actionable with no silent paid retries.
6. **F — real-provider readiness.** Inspect the existing abstraction, support two independently selectable real transports, preserve identical public images/questions, normalize/score answers locally, persist per-request provenance and failures. Prepare an explicit plan for20accepted tasks on each selected model. Contract tests may mock HTTP transport; actual provider results remain BLOCKED until credentials and owner authorization are supplied. No pricing claims without reliable current primary sources.
7. **Final gate.** Full backend regression, original CV acceptance, focused legacy/shared integration, frontend Node behavior tests, `npm ci`/production build, pip consistency, npm audit investigation and production browser walkthrough. Validate persisted API responses, downloads, unauthorized paths and geometry with saved evidence.

PhasesA–D passed supervisor gates before PhaseE source work was authorized. The scoped PhaseE additions include public validation summaries from a single joined query, immutable failed-task retry, canonical dataset hashes in metadata, and correction of combined-family task-type metadata. Generation algorithms and scene/question validation stay unchanged. The scoped dependency repair retains Next15.5.29 and applies PostCSS8.5.33 through a nested override.

## Approval requirements

Every assigned task records owner, root cause, files, meaningful regression, actual independent execution, browser/API evidence and score. Minimum95/100 using the brief's weights; a public answer/mask leak or other mandatory integrity failure forces REJECTED regardless of score. Corrections return to the owning agent and are re-reviewed.

The final report will distinguish FIXED AND VERIFIED, ALREADY FIXED AND VERIFIED, NOT FIXED, BLOCKED and NOT TESTED. No production certification, industrial distribution claim or fabricated live-model score.

## Required deliverables

- `docs/post_integration_audit.md`, this plan, `docs/mvp_verification_report.md`.
- Updated testing/API/dataset documentation and final verification report.
- New regression tests and current dependency locks.
- Browser screenshots, measured overlay/control geometry, actual response captures, export ZIP inspection and startup/persistence/isolation evidence under the session output directory.
- A specific remaining-limitations and paid-evaluation authorization plan.

## Final execution status

A–F integration and the final local-MVP gate passed independent supervisor review at97–98/100. One export-confirmation candidate was rejected and corrected before proceeding. A larger-export performance issue reopened PhaseE; the minimal response fix, independent ASGI regressions and actual browser transfers passed before final approval. Required current-tree results:502backend,20originalCV,26focusedintegration,79frontend; productionbuild/pipcheck/lockedinstall/audit pass. No paid request, commit or push occurred. The exact20×2live execution remains BLOCKED pending credentials and owner authorization. See mvp_verification_report.md for evidence and limits, including synchronous crash recovery and untested internet/concurrency/billing controls.
