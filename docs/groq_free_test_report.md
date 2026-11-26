# Groq Free-plan vision smoke test

Date: 2026-11-24, Asia/Calcutta. Branch: `Talukdar`. Starting HEAD for these tests: `10e340d`. Tests were performed before committing or pushing the integration.

The owner supplied a Groq credential, requested free API testing and explicitly confirmed: **Free plan; no paid billing enabled**. One real image inference was authorized and executed. No OpenRouter or direct OpenAI inference was made. Billing status was confirmed by the owner, not independently audited through Groq's billing console.

## Actual live result

| Field | Observed value |
|---|---|
| Provider / requested and returned model | Groq / `qwen/qwen3.8-27b` |
| Read-only model discovery | HTTP 200; documented vision model available to supplied key |
| Evaluation | `eval_eb61c506f918` |
| Run | `run_20261124_011517_36415c` |
| Task | `run_20261124_011517_36415c_t0001`, first accepted task in stable ID order |
| Provider response | HTTP 200; one transport attempt, no retry or fallback |
| Request limit | One image request, at most 300 completion tokens; reasoning disabled |
| Reported total tokens / latency | 1,555 / 2,571.18 ms |
| Scoring | 0 correct / 1 scored; 0 failed requests; existing strict scorer marked the answer incorrect |
| Final checkpoints | 1 completed, 0 pending, 0 in flight, 0 uncertain |
| Recovery check | Re-read the same saved request ID without another POST or inference |

This is a successful integration smoke test, not a model-quality estimate. One sample cannot establish general accuracy. The incorrect score was preserved; no mock result or corrected answer replaced it.

## Implementation

Added a small direct Groq provider using the existing shared HTTP transport, isolated `GROQ_API_KEY`, current Qwen vision default, health configuration reporting, API provider selection and the existing durable runner. Added the Groq option to the UI and its credential-free recovery journal. Initial live submission, failed retries, pending resume and uncertain retries retain their existing separate consent and fencing controls. Completed Groq results retain provider/model identities and can appear as LIVE; incomplete jobs remain excluded from comparisons.

The UI uses reviewer-authorized server credentials for Groq. Its OpenRouter key override is never sent to Groq. API callers may supply their own Groq key using the existing request field; the application does not persist it. Provider errors and rate limits make one failed, unscored result without automatic replay. No SDK or other dependency was added.

Free access depends on the account plan, not the model ID alone. The UI states this explicitly. The local test server holds only the Groq credential in process memory; OpenRouter/OpenAI keys are empty. No credential was written into source, recovery intent, result records or the database. A server restart requires supplying the key again.

## Verification

| Check | Actual result |
|---|---|
| Provider and checkpoint contracts, offline HTTP stubs | 120 passed in 15.96s |
| Complete backend regression, including real process crash recovery | 593 passed, 0 failures/errors/skips in 220.89s; one inherited Starlette/httpx deprecation warning |
| Complete frontend tests | 112 passed, 0 failed/cancelled/skipped in 14.38s |
| Production build | PASS: compilation, type/lint checks, static pages and traces |
| Real production browser | PASS: Groq option, LIVE history, persisted result, counts and 0/1 score visible; no new inference from browser inspection |
| Historical database values | All 268 original row values across six tables preserved; exactly one Groq evaluation/prediction/completed checkpoint |
| Protected algorithms | All original evaluator functions and `MultimodalEvaluator` have identical Python ASTs; generation/validation adapters, defects, orchestrator, storage, runner and original CV tests have no diff |
| Credential persistence check | No supplied-key patterns in database dump |

Evidence delivered under `outputs/groq-free-test`: `model-discovery.json`, `real-image-result.json`, `real-image-test.log`, `read-only-recovery.log`, `provider-contracts.log/xml`, `full-regression.log/xml`, `frontend-tests.log`, `production-build.log`, `preservation-evidence.json`, `live-result.jpg`. The result JSON's operation field describes the final read-only recovery verification of the same evaluation. The real-request log records the original response. No second inference was sent.

## Provider documentation checked at execution

- [Groq vision](https://console.groq.com/docs/vision): Qwen 3.8 27B supports image input.
- [Free plan limits](https://console.groq.com/docs/rate-limits): model listed under Free plan limits; limits depend on the organization.
- [Model documentation](https://console.groq.com/docs/model/qwen/qwen3.8-27b): model identity, image capability and instruct mode.
- [API reference](https://console.groq.com/docs/api-reference): chat-completions endpoint and output/reasoning parameters.
- [Billing FAQ](https://console.groq.com/docs/billing-faqs): Developer-plan usage can be billed. Free-plan confirmation is required for a free-only test.

The preview model and plan limits may change. No larger evaluation, account upgrade, paid-provider fallback, commit or push was performed during the original one-image test.

## Subsequent owner-authorized five-image evaluation

The owner separately requested five images with no commit or push. Evaluation `eval_groq_five_distinct_20261124_01` used the same Groq model and five distinct source images from run `run_20261124_011517_36415c`, covering identification, counting, spatial, comparison and region questions. All five requests completed with one transport attempt each: no automatic retries, fallback or request failures. The original strict scorer recorded **1 correct / 5 scored (20%)**; incorrect responses were retained.

Mean latency was 3,613.32 ms and provider-reported token usage was 7,314. Final checkpoints were five completed and zero pending, in flight or uncertain. Input hashes were verified and saved scores independently recomputed. Evidence remains in local `outputs/groq-five-images/checked-results.json`; runtime records and credentials are not source artifacts. This small sample does not establish general model quality.

## Illustrated manual

The [nontechnical user manual](VisiProof_AI_Illustrated_User_Manual.pdf), edition 26 November 2026, includes real application screenshots and separately labeled historical simulated recovery examples. Its 15 pages were rendered and visually checked; headings, page numbers, nine contents links, bookmarks, text bounds and credential scans passed. Authoring used an offline mock evaluation and existing Groq results, with no new live inference.
