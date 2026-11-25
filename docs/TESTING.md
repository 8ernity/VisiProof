# Testing and Verification Plan — VisiProof AI
**Current MVP verification: 2026-11-24**

Latest Groq integration verification: **593 backend tests,112 frontend tests and the production build pass**. One owner-authorized Free-plan image request completed through Groq, with its real incorrect result retained. See [the test report](groq_free_test_report.md). The checkpoint-only counts below describe the preceding revision.

The durable-checkpoint working tree passes570backend tests (270.98s),105frontend tests (11.78s) and the production build. The full backend run includes20original CV-file tests and26TRACE/shared integration tests, with zero failures or skips. See [current recovery evidence](durable_checkpoint_report.md). The earlier502backend/79frontend results in [the MVP report](mvp_verification_report.md) and359-test Member2 result below are historical.

Current regression files: `test_post_integration_backend.py` (63), `test_post_integration_exports.py` (19), `test_mvp_integration.py` (13), `test_provider_readiness.py` (48). Together they add143Python cases without changing the original CV acceptance assertions. Frontend `npm test` executes actual TSX render/handler/effect fixtures using the installed TypeScript/React and Node's test runner; critical production flows are separately verified in a real browser. No new test framework dependency was added.

From the repository root:

```powershell
.venv\Scripts\python.exe -m pytest tests/ -q --tb=short
.venv\Scripts\python.exe -m pytest tests/test_defect_benchmark.py -v
.venv\Scripts\python.exe -m pytest tests/test_trace_adapter.py tests/test_member2_integration.py -v
.venv\Scripts\python.exe -m pip check
cd apps/web
npm ci
npm test
npm run build
npm audit
```

On this Windows host run socket-using API tests with local socket permission; a restricted event-loop socket-pair failure is not a passing test. Use isolated absolute `DB_PATH`/`DATA_DIR` for browser testing and strong random reviewer credentials, with both provider keys empty until live execution is authorized. Actual provider contract tests mock HTTP and make zero paid calls. HTTP status alone is insufficient for exports: inspect ZIP records, private-file exclusion, accepted-task membership, matching image hashes and manifest hashes in both formats.

Do not change tests to manufacture a passing baseline. All seven reported defects were reproduced before source fixes. Overlay verification uses known mask pixels and measured DOM rectangles, not screenshots alone. `scripts/verify_mvp_browser_geometry.py` validates captured evidence at1280×720,768×1024 and390×844 plus four header widths. Existing schema/export history is tested with private-text canaries and additive migrations.

The sections below retain the earlier broad testing plan; unexecuted deployment, quota and industrial-validation ideas are not current pass claims. Durable checkpointing now has independent hard-crash/cancellation/concurrency tests; see [the current gate report](durable_checkpoint_report.md). A global spend budget remains outside this change. Live20×2testing is BLOCKED pending credentials/approval; see [the exact plan](live_evaluation_plan.md).

Checkpoint tests are `test_evaluation_checkpoints.py` (49storage/API guards) and `test_checkpoint_recovery.py` (19real disposable server-process cases, fsynced local provider counters, hard exits and restart). They replace live provider methods before importing the application and use fake credentials. Test controls advance lease expiry only in isolated fixtures; production leases remain150seconds. Crash tests require local socket/process permission and a fresh, unique pytest basetemp. Do not reuse an active test directory or interpret setup errors as product passes. No provider HTTP request leaves these test workers.

Member 2 is implemented. Current results supersede the original starter's skipped-CV status. See [final evidence](../FINAL_VERIFICATION_REPORT.md) and [approval history](member2_agent_progress.md).

### Test Suite Status Summary
- **Full Python Suite:** **359 passed, zero failures/skips in 63.21s**.
- **Original Member 2 CV:** **17 acceptance tests enabled and passing**, original assertions retained. The acceptance file has 20 tests total.
- **Pristine Starting Revision:** 60 passed, 17 skipped, 2 inherited TRACE failures. The adapter compatibility fix resolves both failures.
- **Frontend Build Status (Member 3):** Clean production build (`npm run build`) completed with 0 errors.

---

## 1. Clean environment checks

```bash
python -m pip install -r requirements.lock.txt
python -m pytest tests/ -q
python scripts/verify_member2.py --output-dir data/runs/member2_verification
# In apps/web:
npm ci
npm run build
```

For legacy source-only checkout requirements, see [setup](SETUP.md). The verification script produced a 25-task / 5-scene run (22 accepted, 3 rejected), public JSONL/Parquet bundles, a complete reviewer bundle and a SIMULATED offline evaluation. No live paid model evaluations or interactive browser walkthrough were run. On this Windows host the API tests require local socket access because the restricted sandbox blocks asyncio's internal socket pair.

## 2. Generation tests

- Generate procedural clean brushed-steel image with fixed seed and valid RGB/width/height.
- Generate scratch, crack, dent, pitting and stain/discoloration; all five implementations passed their gates.
- Include clean no-defect control.
- Verify binary/instance masks correspond to changed areas, sizes and shapes.
- Check bounding boxes, pixel area and centroid independently from mask PNG.
- Verify masks remain aligned after resizing and cropping; reject wrong interpolation or pixel offset.
- Check material textures and rights/attribution metadata.
- Verify same-seed replay under pinned dependency environment; record changed revision hashes.
- Verify large batch count/response limits and generator fail-safe under invalid configuration.

## 3. Questions and validators

- One positive and one negative fixture per five question categories.
- L1–L5 maps to distinct challenges, not just labels; no silent level fallback.
- Corrupt mask, bbox, class, count, region, reference answer; ensure rejection.
- Hide/blur target defect below legibility threshold; ensure rejection or unsupported warning.
- Largest-area ties and region boundary hits use explicit reject/tie policy.
- Check question is solvable by **image alone**; reviewer should not need hidden metadata.
- Run manual image-only review of a randomized sample; report sample size and rejection counts.

## 4. Scorer regression

These must **fail** appropriately:

| Model output | Reference | Outcome |
|---|---|---|
| `not scratch` | `scratch` | Incorrect |
| `2 or 3` | `3` | Ambiguous; not correct |
| `11` | `1` | Incorrect |
| `upper left or lower left` | `upper left` | Ambiguous; not correct |
| `crack, scratch` | `crack` (single-choice) | Incorrect or ambiguous |

Numeric answers require exact integer match for counts. Explicit tolerance only for measured length/area tasks (if added). Missing API responses are `failed`/unevaluated, not wrong answers.

## 5. Export and authorization security

- Unauthenticated reviewer answer-key requests reject with 401/403.
- Reviewer secret is not in browser bundle, URL, exports or logs; no predictable default password.
- Public ZIP contains no oracle inputs, private mask pixels, hidden box coordinates or reference answers, even inside validation messages, PNG metadata or Parquet columns.
- Reviewer-only export is authenticated with headers/session; never with query-string secret.
- Zip-slip traversal, symlinks, directory escape, decompression bombs and oversized image payloads are rejected.
- Unauthorized paid model evaluation is rejected; provider call quota works.

## 6. Evaluation tests

- Fixed stub transport verifies payload contains **only** image/question + public options.
- Two model configurations receive identical task IDs and images.
- Live API tests run only with legitimate credential and explicit consent for billed calls.
- 429, timeout, malformed answer, invalid provider ID, transient 500 and user cancellation handled.
- Mock results explicitly marked and omitted from live comparison statistics.
- Accuracy denominator = successful scored responses; failed requests separate; no responses → N/A.
- Category/class/size/lighting/difficulty error breakdowns match hand-calculated fixtures.
- BBox IoU only when predicted bbox is returned; segmentation IoU only for returned mask.

## 7. Frontend/browser checks

- Every visible navigation tab works, all controls invoke real backend features.
- Generate → Explorer → Review → Evaluation → Results → Export works end-to-end.
- No unsupported defect class selectable; disabled UI explains why.
- Mobile/tablet layout, keyboard operation, visible focus, error/empty/loading states.
- No fictitious generated datasets, model leaderboard scores, or success toasts.

## 8. Required integrated acceptance run

1. Clean startup.
2. Generate a 25-question run from supported manufacturing defect classes, with at least 5 real images.
3. Inspect saved PNGs, masks, JSON and hashes; count accepted/rejected.
4. Generate one task per question category, pass independent validator, corrupt one fixture and see rejection.
5. Export public ZIP; verify no oracle leakage.
6. Authenticate reviewer; inspect mask overlay and reference answer.
7. Evaluate same accepted tasks with 2 configured models where credentials available; inspect raw requests.
8. Compare actual accuracy/latency and at least one true failure example.
9. Restart and confirm persisted data and exports work.
10. Record exact environment, commands, test logs, images and final readiness in `FINAL_VERIFICATION_REPORT.md`.

**Readiness labels:** `NOT STARTED`, `IMPLEMENTED/UNVERIFIED`, `TESTED/READY`, `BLOCKED`. No claim that all tasks or models are 100% accurate without supporting evidence.
