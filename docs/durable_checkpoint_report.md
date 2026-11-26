# Durable evaluation checkpoint verification

Date: 2026-11-24 (Asia/Calcutta). Branch: Talukdar. Starting HEAD: 51ae24d. Supervisor authorized implementation only; commits, pushes and paid provider calls remain unauthorized.

Final independent verification passed 570 Python tests and 105 frontend tests. Starting-revision counts (502 Python and 79 frontend) remain historical. No commit, push or paid provider call was made.

## Gate evidence

| Gate | Scope | Actual independent evidence | Decision |
|---|---|---|---|
| A | Additive schema/state transitions, idempotency, explicit recovery and fencing | Existing API/evaluator/storage/UI/callers inspected; design submitted before implementation; user supervisor approved architecture | Design submitted; implementation authorized |
| B | Migrations and task persistence | Supervisor: 22 checkpoint tests passed in 4.22s; earlier 33 storage/schema cases passed in 35.52s. A real 268-row, six-table copy migrated twice with every original value preserved | APPROVED |
| C | Durable initial dispatch and per-task saving | Supervisor: 88 checkpoint/provider cases passed in 20.19s after source review. Plan/claim persisted before HTTP; hashes, cancellation, write failure and payload mismatch covered | APPROVED |
| D | Explicit resume and separate uncertain-retry confirmations | Supervisor: 105 frontend tests passed in 11.78s, plus production-browser cancellation, resume, separate uncertain acknowledgment, child links and reload checks | APPROVED |
| E | Execution leases, fencing and duplicate protection | Storage races, fencing and lock-wait cases passed in the 88-case gate; independent process tests covered concurrent IDs/resumes, stale owners and migration | APPROVED |
| F | Real crashes, cancellations, concurrency, storage failure and recovery | Supervisor: 19 process cases passed in 122.86s, zero failures/skips; independent Agent 3 run: 19 passed in 120.15s | APPROVED |
| G | Full regression/frontend/build and final review | Supervisor: 570 backend tests passed in 270.98s; 105 frontend passed in 11.78s; production build and pip check passed; all 268 historical rows preserved after browser recovery | APPROVED |

The supervisor owns design/docs and independent verification. Agent2 owns backend implementation and its unit tests; Agent1 owns recovery UI/client and frontend tests after backend approval; Agent3 independently tests real process termination/restart and local simulated provider side effects. Files are assigned without overlapping concurrent edits.

## Safety contracts

- Task state is committed before dispatch. Each terminal prediction/checkpoint/aggregate commits together afterward. HTTP awaits occur outside database transactions.
- Resume executes pending tasks only. Valid wrong answers and recorded request failures are completed results; neither is automatically replayed.
- Interrupted in-flight outcomes become uncertain. A separate acknowledged retry may create a linked child; it cannot silently reset/replay the original.
- Same client request ID and normalized semantic payload returns the existing evaluation without execution. Mismatch409. Recovery records contain no credentials.
- Leases use owner token, expiry and increasing epoch. A stale owner cannot claim or save against the new fence. Process startup/list/detail do not dispatch calls.
- Verified generation/validation algorithms and original CV assertions are outside scope. All transport testing is local/mocked; no actual paid provider calls are authorized.

## Evidence location

Session evidence is under `outputs/durable-checkpoints`. Raw historical-row snapshots/backups stay in the private session work directory; the deliverable migration evidence contains counts/hashes and preservation results only. The supervisor's first inline snapshot command had a shell-quoting syntax error and did not run; the corrected standalone script produced the verified268-row snapshot. No source or data was changed by that failed command.

GateB independent review also required prediction/job provider/model/simulation identity and actual image/prompt hashes to agree, valid correctness values, and protection against the old batch saver overwriting a durable job. SQLite lock-wait tests ensure lease time is checked after acquiring the write lock. Agent2 added those protections before the frozen22-case supervisor run. Duplicate completion leaves exactly one prediction; checkpoint/summary failures roll back prediction insertion. Competing initial requests and retry children admit one owner/child, while expired in-flight tasks become uncertain and stale epochs cannot dispatch or commit. Aggregate results match the existing mixed correct/incorrect/failed scoring contract. No runner/API transport changes were included in this gate.

GateC and backendE reviewed before frontend authorization. Supervisor88tests passed20.19s (one inheritedStarlette/httpxwarning); Agent2separately151compatibilitycases passed45.98s. Initial requests bind normalized intent before re-reading mutable source; matchingIDs return existing records without even initializing a provider, mismatches409. Accepted image bytes must match the declared image hash. Resume verifies acceptance, public task/prompt/image and private scoring fingerprints before claiming pending work. Normally recorded provider failures retain neighboring successes, matching the previous batch contract. Cancellation and checkpoint errors stop further dispatch, preserve committed prefixes and retain uncertainty. Last-claim and last-commit crash boundaries support explicit zero-request recovery. Retry selection excludes already-reserved tasks so a later interruption can create a child only for newly eligible tasks. The old immutable-parent regression was updated solely for retryable_failed/retry_children bookkeeping, with positive reservation assertions; all other fields/results/provenance/predictions still compare exactly.

Initialization now takes a short SQLite write lock before inspecting/adding columns; simultaneous legacy constructors are tested. No generation, validation or original CV assertion code changed.

GateF supervisor execution used real local uvicorn processes whose OpenAI/OpenRouter predict methods were replaced by file-counting stubs before application import. Hard exits occurred before task claim, after correct/incorrect result commits, after a simulated provider side effect, before result commit, and after the last checkpoint but before final status. Restart, GETs and same-ID POST replay added zero side effects. Explicit resume dispatched pending tasks only; uncertain tasks required a separately acknowledged linked child. Concurrent IDs/resumes and expired-owner takeover admitted no duplicate dispatch. SQLite trigger rollback kept prediction/checkpoint/aggregate atomic, injected disk-write errors stopped future dispatch, cancellation retained uncertainty, and an independent SQLite writer acquired BEGIN IMMEDIATE while the provider was paused both before and after its simulated effect. These are simulated billing effects, not live model evidence. Physical disk exhaustion was not performed.

Supervisor evidence: `gate-f-tests.xml` and `gate-f-tests.log`,19passed122.86s. A mistakenly duplicated supervisor invocation reused the running test's basetemp and produced19Windows file-lock setup errors; it ran no product tests. The original invocation completed successfully with the JUnit file showing19tests,0errors,0failures,0skips. Final complete regression used a new unique directory and passed. During frontend review a retry-count consent race was identified; the follow-up guard binds the confirmed count to intent and rejects growth before dispatch, covered again in gateG.

## Final independent decision

**IMPLEMENTATION VERIFIED for local MVP evaluation recovery. All gates A–G complete.** Branch remains `Talukdar`, HEAD remains `51ae24d00e4c68e0cc7bf6fb6bbfedfe8abca466`. Changes are uncommitted and unpushed. Separate owner authorization is still required for commit, push, or paid model execution.

The supervisor inspected the production runner, API dispatch/recovery paths, additive schema, storage transactions/fences and UI journal/confirmation handlers, then independently executed the tests and browser workflow. Agent reports were corroborated; they were not used as substitutes for supervisor execution.

| Final check | Observed result | Deliverable evidence |
|---|---|---|
| Complete backend suite |570passed,0failed/errors/skips in270.98s; one inherited Starlette/httpx deprecation warning | `full-regression.log`, `full-regression.xml` |
| Existing verified CV/integration coverage | Full suite includes20original CV tests and26TRACE/shared cases, all passing | JUnit class counts; unchanged original CV file |
| Checkpoint/recovery coverage |49checkpoint cases plus19real-process cases, all passing in full suite | Same JUnit, plus earlier independent gateF log/XML |
| Complete frontend suite |105passed,0failed/cancelled/skipped in11.78s, including26new cases | `gate-d-frontend-tests.log` |
| Production frontend | Next15.5.29 compile, type/lint validation, static generation and build traces completed, exit0 | `production-build.log` |
| Python dependency consistency | No broken requirements | `pip-check.log` |
| Historical preservation | All original268rows across6tables retain every original value after migration, browser resume, retry creation and reload | `gate-b-migration.json`, `browser-history-evidence.json` |
| Protected algorithms | Git diff against starting HEAD is empty for generation/validation adapters, defects, orchestrator, evaluator and original CV tests | `source-boundary-check.log` |

The complete regression used a fresh unique basetemp and passed with no setup errors. The earlier duplicated-invocation setup failure is not included as a passing test.

## Consent and browser evidence

The optional strict integer `expected_retry_count` is included in the normalized request fingerprint when supplied. The UI captures it for failed/uncertain retries and preserves it in its credential-free journal. Changed eligible counts return409 before provider initialization. The reservation transaction independently rechecks the full eligible task set/count before inserting a child or reserving parent tasks; this catches changes between the API precheck and the database lock. Nine backend cases cover both race timings for both retry kinds, matching-count execution/replay/mismatch and invalid count types. Existing callers omitting the field preserve their previous fingerprint shape.

For the real production-browser check, the supervisor prepared an explicitly SIMULATED fixture from existing accepted QA tasks: one committed result, one uncertain checkpoint and one pending checkpoint. This manual fixture is not the process-kill evidence, which is gateF. Both real-provider environment keys were empty throughout.

- Opening and cancelling resume left all states unchanged and sent0POSTs (`browser-cancel-evidence.json`).
- Confirmed resume saved exactly the one pending task:2completed,0pending,1uncertain. The original result stayed present (`browser-resume-evidence.json`).
- The uncertain retry had its own modal and initially disabled Confirm button until a duplicate-charge checkbox was checked. Cancel created no child and no extra POST (`browser-uncertain-cancel.json`).
- Separate explicit acknowledgment/confirmation created one completed one-task SIMULATED child. Parent predictions remained2, parent uncertain state remained1, its retry reservation became0available, and its child link survived reload (`browser-history-evidence.json`).
- Results displayed the interrupted status, all four checkpoint counts and the incomplete-comparison warning. Pending/in-flight/uncertain rows were unscored. Screenshots: `resume-confirmation.jpg`, `uncertain-retry-confirmation.jpg`, `recovered-history.jpg`, `recovery-results.jpg`.

The first immediate screenshot after opening a native dialog captured the previous compositor frame despite the correct accessibility tree. A subsequent screenshot verified the rendered dialog and replaced that capture. One browser enabled-state probe timed out; the actual accessibility tree and screenshot independently showed the disabled button, and checking the checkbox visibly enabled it. No action was repeated because of that read timeout.

## Reproduction

From the repository root, with real provider keys empty and a fresh writable pytest temporary directory:

```powershell
.venv\Scripts\python.exe -m pytest tests/ -q --tb=short --basetemp <fresh-temp-dir> --junitxml=<evidence-dir>/full-regression.xml
.venv\Scripts\python.exe -m pip check
cd apps/web
npm test
npm run build
```

On this Windows host socket-using tests need local socket permission for asyncio and disposable uvicorn workers. No new dependency was added. Tests substitute local provider stubs before app import; no external model call or paid request occurs.

## Boundaries

Legacy planless evaluations remain readable but cannot be resumed. Recovery is explicit and may wait up to the existing150-second lease expiry after a dead worker. This remains a synchronous single-host SQLite MVP without a global spend budget. Provider billing cannot be atomically committed with SQLite: a separately acknowledged uncertain retry can incur another charge. Physical power loss/disk destruction and real provider billing were not tested; injected SQLite faults and actual process exits were tested. Verified generation, validation and scoring code were not modified.
