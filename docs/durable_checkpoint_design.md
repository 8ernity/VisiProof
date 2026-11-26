# Durable evaluation checkpoint design

Date: 2026-11-24. Branch: Talukdar. Starting revision: 51ae24d. Supervisor authorized implementation after reviewing the architecture. No commit, push or paid call is authorized.

## Gate A: schema and state transitions

Keep FastAPI, SQLite, the existing sequential evaluator and provider transports. Reuse the current scoring and summary computation. Generation, reference validation and original CV assertions are outside the change scope.

Add columns to `evaluations` only when absent: nullable `client_request_id` with a unique partial index, `request_fingerprint`, `checkpoint_version` (legacy default0), `lease_token`, `lease_epoch` (default0), and `lease_expires_at`. Existing rows retain their IDs, predictions, provenance and counts. Legacy evaluations are readable but cannot be guessed to have resumable pending tasks.

Add `evaluation_task_checkpoints`, primary key `(evaluation_id,task_id)`: ordinal, state, frozen public task JSON, image/prompt hashes, server-only scoring fingerprint, prediction reference, timestamps, and nullable `retry_evaluation_id`. The latter permanently reserves a parent task for its explicitly created retry child. Reserve tasks and create the child in the same transaction. Different request IDs cannot concurrently create duplicate retry children for reserved tasks.

| From | To | Required condition |
|---|---|---|
| none | pending | New evaluation and its complete frozen plan committed before dispatch |
| pending | in_flight | Current unexpired lease token/epoch; atomic claim committed before provider call |
| in_flight | completed | Prediction, checkpoint and aggregate update committed atomically under current fence |
| in_flight | uncertain | Cancellation/abort or recovery after execution lease expires |
| pending | in_flight | Explicit confirmed resume; current authorization and unchanged inputs/scoring |
| uncertain | uncertain | Resume never replays it; acknowledged retry creates a separate linked child |
| completed | completed | Immutable result, including valid wrong answers and recorded failures |

Never hold a database transaction across provider HTTP. SQLite short write transactions serialize claims and result commits. Lease acquisition increments the epoch; every dispatch/result write checks ownership and expiry. Lease lifetime exceeds the capped120-second provider deadline (initial target150seconds), renewed per task; an expired worker is fenced and cannot claim further tasks. Restart performs no provider calls. Recovery is explicit and may wait for the previous lease to expire.

The request fingerprint normalizes semantic arguments (run/provider/model/sample/retry source/type), excluding credentials and the client request ID itself. Identical IDs and matching payloads return the already-created evaluation without dispatch; mismatches return409. The frontend persists credential-free request ID/payload before sending and offers explicit recovery after a lost response. A deliberately new evaluation gets a new ID. API callers omitting the ID retain compatibility; the server returns a generated ID, but cross-submission deduplication requires callers to reuse their ID.

Retry consent captures optional `expected_retry_count`, a strict integer from 1 to 100. When present it participates in the fingerprint. The API rejects a changed count before provider initialization; the child-reservation transaction rechecks the full eligible task set and count before writing. The UI always supplies its captured count and never changes it during lost-response recovery. This prevents a parent resumed elsewhere from increasing the paid work behind an already-open confirmation.

The resume endpoint accepts explicit confirmation and fresh provider-specific credentials/authorization. It checks frozen task membership, acceptance, image bytes, prompt/options and scoring fingerprint, then executes pending tasks only. Failed-task retries remain separate linked evaluations. Uncertain retries additionally require acknowledgment that a provider may already have processed/billed the original request. Child evaluations receive fresh checkpoints and idempotency IDs. No API credential is stored in either table, provenance or browser recovery payload.

Expose checkpoint counts, resumability, retryable counts and safe lease/bookkeeping fields through list/detail. Pending/in-flight/uncertain tasks are unscored and excluded from correctness denominators. Keep simulation mode and provider/model identities explicit. Recovery must not infer live evidence from a model name.

## Ownership and gates

- Agent2: additive schema/persistence (B), durable initial dispatch (C), lease/fencing primitives and endpoint guards (E), backend unit tests.
- Agent1: explicit resume and separate uncertain-retry UI plus stable client request IDs (D), after backend contract review.
- Agent3: independent crash/cancellation/concurrency/persistence tests (F), using local simulated providers and real subprocess termination.
- Supervisor: architecture, source/test review, independent execution, docs, gate decisions and final regression/build (G).

Storage primitives include fencing from their first implementation; gate E independently verifies the integrated concurrency behavior. No dependent UI code begins before the persistence/dispatch contract passes review.

## Required evidence

Test additive migration against historical rows; duplicate completion and payload mismatch; crash before dispatch, during a simulated provider side effect and before result commit; interrupted transactions and persistence failures; cancellation; stale lease owners and concurrent resumes; retention of successful correct/incorrect and failed predictions; separate linked retries; input/scoring tamper rejection; credentials absent from stored data. Critical recovery tests must use actual process kill/restart and observable local request counters, not only thrown exceptions.

Run the complete existing backend regression, original CV acceptance, focused shared integration, all frontend tests and production build. Use no external provider calls. Historical results of502backend/79frontend tests describe the starting revision, not new verification.

## Known boundary

A remote provider and SQLite do not share a transaction. A crash after remote processing but before local commit leaves an uncertain outcome. Preserve that uncertainty rather than promise exactly-once remote billing or silently repeat a request. A separately confirmed retry may incur another charge.
