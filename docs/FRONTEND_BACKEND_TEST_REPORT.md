# Frontend and backend testing report

Tested revision: `8173277652d5242694a409421ba1663f60797a9b`, branch `Talukdar`.
Session dates: 2026-11-23–24 (Asia/Calcutta).

**Automated regression and build passed. Live browser testing found unresolved product defects.** Successful test execution does not establish that the application is ready for production. This session tested the application and recorded findings; application source was not changed, and nothing was committed or pushed.

## Executed checks

| Area | Actual result |
|---|---|
| Backend regression | **359 passed, 0 failures/skips in 55.72s**; one Starlette/httpx deprecation warning |
| Frontend production build | **PASS**: Next.js 15.5.29, compilation, TypeScript checks, static generation |
| Running frontend/backend smoke checks | **46 assertions passed** through the Next.js API rewrite and direct backend health check |
| Browser generation | **PASS**: selected manufacturing, stain, ceramic tile, seed 42, 10 tasks; 6 accepted / 4 rejected |
| Image loading | All 10 explorer challenge images loaded at 512×512 |
| Explorer filtering | Accepted-only: 6 tasks; search `t0008`: 1 task; L1 filter: 3 tasks |
| Public and reviewer flows | Public answer locked; temporary reviewer key unlocked the canonical answer and validation checks; mask and box controls worked, with alignment defect below |
| Browser offline evaluation | Completed on the 6 accepted tasks; 6 successful simulated requests, 0 request failures; 1 correct / 5 incorrect |
| Live family generation | Gauges, charts, synthetic charts and combined each generated 2 tasks, all accepted |
| Public JSONL / Parquet | Each contained exactly 6 accepted tasks and matching images, with no answer-key/private files |
| API authorization | Missing reviewer key → 401; incorrect key → 403; private export without authorization → 403; authorized review/masks/export → 200 |
| Invalid requests | Oversized count/resolution and unsupported lighting → 422; unknown run → 404; unsupported provider → 400 |
| Paid-call protection | Unauthorized server-funded evaluation → 403; **zero paid calls** |
| Desktop and mobile browser | Exercised at 1280×720 and 390×844; navigation, task browsing, reviewer and theme controls worked; layout issue below |
| Browser console | No captured warnings/errors during the tested flow |

These browser checks were performed with actual UI actions against the built production frontend and running FastAPI server. API smoke assertions used real HTTP requests, not mocked transports. One browser selector timeout and a transient detached-target error were resolved by observing the current page; those tool timing errors are not counted as application failures.

## Findings requiring fixes

### F1 — P1: results and dashboard display invented difficulty statistics

The browser evaluation covered L1–L3 only. Backend persisted breakdowns correctly reported L1 0/2, L2 1/2 and L3 0/2. The results page instead placed every prediction into L1 because persisted predictions have no `difficulty`, then filled empty levels with `0.8 / level`.

| Level | Measured result | Displayed result |
|---|---|---|
| L1 | 0% (0/2) | 17% |
| L2 | 50% (1/2) | 40% |
| L3 | 0% (0/2) | 27% |
| L4 | No samples | 20% |
| L5 | No samples | 16% |

Source: `apps/web/components/ResultsView.tsx:174` and `:477`. The backend already returns usable `difficulty_breakdown`; the page should render that and show N/A for missing levels.

The dashboard independently estimates counts by evenly dividing accepted totals over configured levels (`DashboardView.tsx:151`). After all five test runs, its three displayed difficulty counts summed to 18 while only 14 tasks were accepted. Replace this estimate with actual persisted task counts.

Evidence: `results-desktop.jpg`, `live_mock_evaluation.json`, `live-api-checks.json`.

### F2 — P1: “Sanitized JSONL” silently downloads private answers for reviewers

With the temporary reviewer key active, clicking **tasks.jsonl — Sanitized JSONL** downloaded a ZIP containing `answer_key.jsonl`, private masks and all 10 tasks, including rejected tasks. The API correctly authenticated this request; this is an unsafe export choice/label, not an unauthenticated bypass.

Source: `apps/web/components/ExplorerView.tsx:140` and `:142` derive `include_answer_key` solely from whether any reviewer key is present. Public export buttons should always request public exports; privileged exports need an explicit, clearly labeled choice.

Evidence: `browser_export_with_answers.zip` (privileged test artifact). A copy also remains in the local Downloads folder as `run_20261123_234838_4afc1b_dataset_with_answers_jsonl.zip`. Do not distribute that bundle as a public dataset. Separate API tests verified that explicit public JSONL/Parquet exports exclude answers and rejected tasks.

### F3 — P2: reviewer masks and boxes do not align with the image

At the desktop test viewport, the challenge image's rendered rectangle was 360×360 at approximately (764.4,145.8), but the mask rectangle was 376×376 at (756.4,137.8). The white padding around the image is included in the overlay's positioning context, producing both scale and offset errors. The saved masks and source images themselves are correct; this is a display defect.

Source: `apps/web/components/ReviewerDrawer.tsx:315`, `:335` and `:380`. The SVG and mask are absolutely positioned over the padded parent. Position them over an unpadded image wrapper instead, and verify alignment at desktop and mobile sizes.

Evidence: `reviewer-desktop.jpg`, `reviewer-mobile.jpg`, `browser-checks.json`.

### F4 — P2: configured database and data directories are ignored by live API storage

The API settings read `DATA_DIR` and `DB_PATH`, but both routers instantiate `BenchmarkStorage()` without passing those settings. Storage falls back to `data/benchmark.db` and `data/` under the process working directory.

The first backend launch therefore showed 24 older repository-local test runs despite the isolated environment variables. It was stopped before browser generation. The browser test server was restarted from a dedicated scratch working directory, which produced the expected empty dashboard and isolated subsequent runs.

Sources: `services/api/routers/runs.py:22`, `services/api/routers/evaluations.py:26`, `services/api/config.py:16`. Connect storage construction to the configured paths and add a real startup/isolation test.

### F5 — P2: persisted mock evaluation loses its explicit simulation flag

The immediate evaluation summary supports `is_mock`, but storage does not save or restore it in evaluation detail/list responses. The live GET response omitted the flag. The UI subsequently presented the mock score in its ordinary “Verified Match,” model comparison and leaderboard surfaces. Its `model_id` still identifies the mock, so identity is not wholly lost, but the explicit simulation contract does not survive persistence.

Sources: `packages/benchmark/storage.py:472` (save path), `:537` (detail response), `:554` (list path); `apps/web/components/DashboardView.tsx:110` (leaderboard aggregation). Persist simulation status, label it clearly, and exclude mock results from live-model comparisons.

Evidence: `live_mock_evaluation.json`, `dashboard-final.jpg`, `live-api-checks.json`.

### F6 — P2: dashboard “Active Run” disagrees with the header selection

After refreshing the five live test runs, the header still selected the manufacturing run while the dashboard's “Active Run Stats” showed the newest combined run. The dashboard uses its own index rather than the shared selected run ID.

Source: `apps/web/components/DashboardView.tsx:163`. Pass the shared selected run ID into the dashboard and derive the active run from it.

Evidence: `dashboard-final.jpg`.

### F7 — P3: mobile header clips controls

At 390×844, the run selector, refresh/theme controls and reviewer pill exceed the available header width; the reviewer control is partially clipped. The document itself has no horizontal overflow, which hides rather than resolves the overflow. Navigation and the reviewer drawer remain usable.

Source: `apps/web/components/Navbar.tsx` header layout. Use a compact mobile arrangement and verify each control is fully visible and reachable.

Evidence: `settings-mobile.jpg`, `explorer-mobile.jpg`.

## Commands and environment

Windows, Python 3.12.6, Node 24.8.0 and npm 11.6.0; existing Python and npm dependency locks. No dependencies were changed.

```powershell
# Repository root
.venv\Scripts\python.exe -m pytest tests/ -q --tb=short --basetemp=..\work\frontend-backend-testing\pytest --junitxml=..\outputs\frontend-backend-testing\backend-tests.xml

# apps/web
npm run build
npm run start -- --hostname 127.0.0.1

# Isolated scratch working directory, with repository on PYTHONPATH
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000
```

On this host, local socket access requires running API/async checks outside the restricted execution sandbox. The servers bind only to 127.0.0.1. Browser data is under `work/frontend-backend-testing/runtime/data`; a temporary random reviewer key was used and removed from the browser session after testing. No user provider credentials were used.

The initial full regression suite may write its existing default repository-local test database because of F4. No existing data was deleted. Subsequent browser and HTTP generation used the isolated scratch working directory.

Evidence files accompany the delivered copy of this report under `outputs/frontend-backend-testing`: backend JUnit/log, frontend build log, server logs, 46 live assertion results, public export bundles, the explicitly privileged browser export, mock evaluation details, browser observations and screenshots.

## Practical limits and next work

No application fixes were made in this testing session. Automated checks pass, but the findings above remain open; the existing backend suite and production build do not cover these UI/data-integrity behaviors. Fix F1 and F2 first, then add regression coverage for actual browser output and storage configuration.

Live paid model evaluation, external deployment, sustained load, a complete keyboard/screen-reader audit and browser-engine coverage beyond the provided in-app browser were not tested. Previously documented Next/PostCSS audit findings were not re-audited in this session. The test servers remain running for local inspection at `http://127.0.0.1:3000` (frontend) and `http://127.0.0.1:8000/docs` (backend).
