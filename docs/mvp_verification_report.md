# MVP verification report

**Later checkpointing addendum:** The historical terminal-only crash-recovery limitation below is superseded by [durable evaluation checkpointing](durable_checkpoint_report.md). Earlier MVP scores and counts remain historical evidence; the addendum contains the current gate results and explicit recovery/billing limits.

Date: **2026-11-24, Asia/Calcutta**. Branch: **Talukdar**. Starting and final HEAD: `8173277652d5242694a409421ba1663f60797a9b`. Changes remain uncommitted; no push or paid provider call was made. Repository: `C:\Users\sampa\Documents\Codex\2026-11-23\pu\VisiProof`.

**Supervisor decision: APPROVED for a local MVP demonstration, 98/100.** All seven original defects and the incremental workflow improvements are FIXED AND VERIFIED. Two-provider integration passes contract tests. Actual live evaluation is BLOCKED pending credentials and project-owner authorization. This is not production certification.

## Original findings

All seven findings reproduced before source fixes. None was already fixed at the start. Root causes, initial failing regressions and phase decisions are in [the audit](post_integration_audit.md).

| Finding | Owner | Root cause and correction | Status / score |
|---|---|---|---|
| F1: incorrect statistics | Agent 1; Agent 2 SQL foundation | Guessed difficulty rates and evenly estimated counts replaced with persisted breakdowns and SQL task counts; empty samples show N/A | FIXED AND VERIFIED, 97 |
| F2: public/private export confusion | Agent 3 | Reviewer-key presence changed a public action's privilege. Public actions now always request public data; separate reviewer actions require explicit modal confirmation | FIXED AND VERIFIED, corrected 98 |
| F3: overlay alignment | Agent 1 | Overlay covered a padded parent. Image, mask and SVG now share an unpadded coordinate container | FIXED AND VERIFIED, 98 |
| F4: configured paths ignored | Agent 2 | Routers constructed default storage. Both now pass actual DB_PATH and DATA_DIR | FIXED AND VERIFIED, 98 |
| F5: simulation status lost | Agent 2; Agent 1 consumers | SQLite writes/reads omitted provenance. Additive migration preserves simulation/provider identity through restart; mock and unknown history cannot lead live comparisons | FIXED AND VERIFIED, 98 |
| F6: selected run mismatch | Agent 1 | Dashboard owned an independent index. Header/dashboard/explorer/results share a selected run ID with refresh/reload preservation | FIXED AND VERIFIED, 98 |
| F7: mobile clipping | Agent 1 | Fixed single-row sizing exceeded the viewport. Responsive rows retain all controls and practical targets | FIXED AND VERIFIED, 98 |

F2 initially failed the supervisor's browser confirmation gate despite passing code/API tests: REJECTED, 89/100. The owner replaced the unreliable browser-native confirmation with an in-app HTML modal. Actual Cancel sent zero requests; explicit confirmation downloaded the private bundle. The correction passed before further phases proceeded.

## Additional improvements

- Generation shows genuine indeterminate progress and elapsed time, explicit class/surface/lighting/clean-control/seed configuration, and actual generated/accepted/rejected counts. Fabricated offline capability fallback was removed. Combined-family metadata now advertises task types the existing orchestrator accepts.
- Explorer adds accessible search, category, difficulty and acceptance filters, neutral validation summaries, empty/error/retry states, and download feedback. Rejected public questions remain inspectable; private diagnostics, answers and geometry require authorization.
- Results display persisted correct/scored denominators, category/difficulty breakdowns, failures and latency. Guessed explanations inferred from response text were removed. Old asynchronous responses cannot populate another selected run.
- Provider requests use one attempt, a hard timeout and explicit failure categories. Failed requests have null correctness and do not become wrong visual answers. Neighboring successes survive per-request exceptions and malformed responses.
- Explicit failed-task retry creates a new evaluation with parent provenance. It preserves the original and rejects changed image bytes, questions/options, acceptance, provider/model or unverifiable historical inputs before transport.
- Dataset manifests persist versions, generator identity, seeds and canonical task-set hashes. Whole-run and accepted-export hashes declare different scopes. Cached public artifacts are reprojected through safe task/validation/manifest schemas; unknown diagnostic names/codes cannot expose arbitrary private text.
- Direct OpenAI and OpenRouter use separate fixed HTTPS endpoints and credentials. Identical public images/questions/options, actual outbound hashes, requested/returned model identity, request status, errors, latency and scoring provenance persist. OpenRouter fallback is explicitly disabled. Health reports configuration and actual environment, not online status.
- Initial live requests and retries require a captured run/model/provider/count modal. Cancel/Escape send no request; immediate duplicate confirmations send one. The browser's OpenRouter override is never sent to direct OpenAI.

The larger browser export exposed a further performance defect after the first Phase E approval. Streaming a prebuilt ZIP through BytesIO iterated binary content by newline: 159,999 chunks for 21,347,554 bytes. A measured frontend-proxy transfer took **45.198 seconds**. The supervisor changed only the response/import to return the existing bytes directly. Agent 3 independently added ASGI tests for exact bytes, bounded body events and Content-Length; the supervisor reran both successfully. Transfer fell to **2.728 seconds**. Actual browser JSONL/Parquet downloads completed in 5.594/6.108 seconds including UI/tool overhead. The gate was reopened and re-approved after this correction.

## Exact final commands and results

Commands ran from the repository root unless noted. Evidence logs also record isolated `--basetemp` and `--junitxml` paths under the session work/output directories.

| Command | Actual result |
|---|---|
| `.venv\Scripts\python.exe -m pytest tests/ -q --tb=short` | **502 passed**, zero failed/skipped, 94.91s |
| `.venv\Scripts\python.exe -m pytest tests/test_defect_benchmark.py -v` | **20 passed**, 3.73s; original 17 CV acceptance cases retained |
| `.venv\Scripts\python.exe -m pytest tests/test_trace_adapter.py tests/test_member2_integration.py -v` | **26 passed**, 26.15s |
| `.venv\Scripts\python.exe -m pytest tests/test_post_integration_backend.py tests/test_provider_readiness.py -q --tb=short` | **111 passed**, 32.60s; mock HTTP/local APIs only |
| `.venv\Scripts\python.exe -m pytest tests/test_post_integration_exports.py -q -k binary_zip --tb=short` | 2 passed, 17 deselected, 2.89s; both included again in full suite |
| `.venv\Scripts\python.exe -m pip check` | No broken requirements |
| `npm ci --no-fund` in `apps/web` | PASS; 141 packages installed, 142 audited, 47s |
| `npm test` in `apps/web` | **79 passed**, zero failed/skipped, 2.903s |
| `npm run build` in `apps/web` | PASS; compiled 10.4s, types/static generation/traces completed |
| `npm ls postcss`; `npm audit --json` | All PostCSS 8.5.33; **zero vulnerabilities** |
| `git diff --check` | PASS |
| `git diff --exit-code HEAD -- tests/test_defect_benchmark.py packages/benchmark/defects packages/benchmark/adapters` | PASS; original CV implementation/assertions unchanged |

One inherited Starlette/httpx deprecation warning occurs in Python runs. No test was skipped to suppress it. The final 502 comprise the previous 359 plus 143 new cases: 63 backend, 19 export/security/performance, 13 integration and 48 provider-contract tests. Frontend fixtures contain 48 correctness/workflow/provider cases and 31 export/explorer cases. No new test framework or provider SDK was added.

Environment: Python 3.12.6, Windows 11, Node 24.8.0, npm 11.6.0, Next 15.5.29. Full details are in `environment.json`.

## Production browser, downloads and database

The production Next build and real FastAPI API ran on localhost with isolated absolute test database/artifact paths. The supervisor executed generation → explorer → retained rejection → authorized reviewer → offline evaluation → saved results → refresh/restart → public downloads → unauthorized inspection → mobile filters/navigation/results.

Browser run: `run_20261124_011517_36415c`, seed 42, **50 generated / 46 accepted / 4 rejected**, ten source scenes, five question categories and L1–L5. This walkthrough selected crack; all five classes and clean controls are covered by original CV tests, not claimed as a new blinded human study. Rejected tasks were retained without silent replacement.

Offline evaluation `eval_ca7f28f7`: **5 correct / 46 scored**, 41 incorrect, zero failed requests. These are SIMULATED workflow results, not real model performance. Category denominators match persisted records; mode and all 46 predictions survive page refresh and API restart. Final database verification preserved all **70 original rows and original column values across six tables**. Current isolated totals are 69 generated, 61 accepted, 8 rejected. Real separate-environment startup tests prove isolation.

Both actual browser ZIPs contain **46 accepted records each**, zero rejected/private files, matching images and safe validation. All **92 image hashes** were checked; JSONL/Parquet task-set hashes agree and their accepted-export manifest hashes are recomputable. Reviewer ZIP evidence remains privileged and is not labelled as public.

The known overlay fixture was independently verified from mask pixels. Image/mask/SVG rectangles agree at 1280×720, 768×1024 and 390×844; maximum projected-box error is **0.000031px**. Header widths 320/360/390/768 have no overflow/overlap; mobile targets are 44px. Three actual run selections agree across surfaces and survive API refresh/page reload; missing-run fallback has a component regression.

Final mobile search + comparison + L1 + rejected filters select exactly task `t0039`. Document width is 390px, all five header controls fit, and navigation/results work. The viewport override was reset afterward.

Actual live-confirmation Cancel kept the API POST count at 4, proving zero requests. A subsequent local missing-key test returned 400 without calling a provider or creating an evaluation. An incorrect reviewer key returned 403 with PUBLIC MODE, no oracle, no mask and no box nodes. The test key was cleared afterward.

## Ownership, changed files and approval

Exactly three implementation agents and one supervisor were used, with disjoint file ownership. The audit records original root causes, red tests, corrections and independent gate evidence.

| Work | Owner | Principal changed files | Decision |
|---|---|---|---|
| Statistics, run selection, layout | Agent 1 | page, DashboardView, ResultsView, Navbar, metrics, API types; frontend tests | APPROVED 97–98 |
| Reviewer alignment and credential binding | Agent 1 | ReviewerDrawer; geometry verifier and frontend tests | APPROVED 98 |
| Public/reviewer actions, explorer | Agent 3 | ExplorerView, export-security tests; independent HTTP/ZIP tests | Corrected APPROVED 98 |
| Storage configuration/provenance | Agent 2 | storage, schemas, evaluator, runs/evaluations routers; backend/startup tests | APPROVED 98 |
| Generation/results/retry experience | Agent 1 | GeneratorView, EvaluationView, ResultsView, ReviewerDrawer, API client | APPROVED 98 |
| Reliability, datasets, public projections | Agent 2 | evaluator/storage/schemas/exporter; metadata-only orchestrator; evaluation/family/run routers | APPROVED 98 |
| Export response performance | Supervisor; Agent 3 independent tests | runs response/import; two ASGI regressions | APPROVED 98 |
| Two-provider integration | Agent 2 backend; Agent 1 UI; Agent 3 independent QA | evaluator/config/health/evaluations/schemas/storage, EvaluationView/SettingsView; provider/UI tests | APPROVED 98 integration; live BLOCKED |
| Dependencies and documentation | Supervisor | package scripts/override/lock, environment template, README, API/schema/setup/testing and audit/plan/report | APPROVED 98 |

Weights: correctness 25, tests 20, security/data integrity 20, integration 15, maintainability 10, reproducibility/performance 10. **Final score: 25+20+20+15+9+9=98.** The deductions reflect the custom frontend fixture and synchronous local-MVP constraints. A mandatory security failure overrides the score; the blocked live test is not counted as executed.

## Dependency investigation

The fresh npm baseline found one high and one moderate issue, zero critical. Both traced to Next 15.5.29's nested PostCSS 8.4.31; the application already used 8.5.33 elsewhere. A scoped Next→PostCSS 8.5.33 override removed the vulnerable duplicate while retaining Next. A stale nested lock record initially prevented application; regenerating that record resolved it while preserving platform metadata. Clean install, version inspection, audit and final production build pass.

The primary [source-map advisory](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) and [XSS advisory](https://github.com/advisories/GHSA-qx2v-qp2m-jg93) describe the affected package. No user-supplied CSS flow was found; the build dependency was still patched. No forced framework upgrade was used.

## Status and remaining limits

- **FIXED AND VERIFIED:** F1–F7, incremental workflows, provider integration contracts, export privacy/performance and dependency repair.
- **ALREADY FIXED AND VERIFIED:** existing native five-class/clean synthesis, five question categories, independent reference validation and original acceptance behavior were preserved and rerun. None of F1–F7 belonged to this category.
- **BLOCKED:** actual 20-task × 2-provider evaluation. Credentials and owner authorization are absent. [The exact plan](live_evaluation_plan.md) identifies models, 40 initial requests, public data and published token rates. `live-evaluation-input-manifest.json` names all 20 tasks and verified image/prompt hashes. No live result is fabricated.
- **NOT FIXED:** durable checkpointing for a process crash/cancellation before synchronous batch persistence. Explicit recovery works for failures in saved evaluations. No async queue or architectural rewrite was introduced.
- **NOT TESTED:** internet deployment, sustained concurrent load, account-level quotas/spend enforcement, real provider reachability/charges and real industrial accuracy. Batch size/timeouts are bounded; they are not a global billing budget.

Synthetic examples do not establish real factory defect prevalence. Frontend tests execute actual TSX with a declaration-order hook fixture; production-browser checks separately cover critical flows. Historical evaluations without provable provider identity remain UNVERIFIED. Same-seed reproducibility was verified in the pinned environment, not promised across platforms/library versions.

## Evidence index

The session output directory includes all three requested reports, the live plan and updated API/schema/testing/setup documentation. Key evidence: `final-backend-tests.xml/log`, `final-original-cv.xml/log`, `final-focused-integration.xml/log`, `final-frontend-tests.log`, `final-frontend-build.log`, `phase-e-npm-ci-fixed.log`, `phase-e-npm-audit-fixed.json`, `final-pip-check.log`, `phase-f-provider-tests.xml/log`, `final-public-export-inspection.json`, both `final-public-*-browser.zip`, `final-database-preservation.json`, `phase-c-startup-isolation.json`, `phase-d-geometry.json`, `phase-d-headers.json`, `phase-d-run-selection.json`, `final-provider-readiness-api.json`, `final-live-consent-cancel.json`, and desktop/mobile/reviewer screenshots.
