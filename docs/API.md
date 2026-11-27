# API Contract — existing endpoints, VisiProof extensions

The following routes are implemented in the existing FastAPI application. Current verified behavior is recorded in `post_integration_audit.md`; earlier migration proposals below are not promises of additional endpoints. Storage uses configured `DB_PATH` and `DATA_DIR`, including across process restart.

| Method | Existing route | VisiProof behavior |
|---|---|---|
| GET | `/api/v1/health` | Health/feature readiness, no fake provider online claims |
| GET | `/api/v1/families` | Manufacturing plus preserved gauges, charts, synthetic charts and combined families; legacy families need their pinned source checkouts |
| POST | `/api/v1/runs` | Validate `GenerationSpec` plus `defect_options`; bounded generation job |
| GET | `/api/v1/runs` | List run summary with counts/status |
| GET | `/api/v1/runs/{run_id}` | Run manifest, neutral config/provenance |
| GET | `/api/v1/runs/{run_id}/tasks` | Public-safe paginated tasks; no keys/masks |
| GET | `/api/v1/runs/{run_id}/tasks/{task_id}/public` | Public task image/question metadata only |
| GET | `/api/v1/runs/{run_id}/tasks/{task_id}` | Reviewer-only oracle/annotations/validation; auth required |
| GET | `/api/v1/runs/{run_id}/images/{task_id}` | **Challenge image only**, path confined |
| GET | `/api/v1/runs/{run_id}/export` | Sanitized public ZIP by default; private ZIP authorized and protected |
| POST | `/api/v1/runs/{run_id}/evaluations` | Mock, OpenRouter or direct OpenAI; bounded batch; server-funded credentials require reviewer authorization; no oracle in outbound payload |
| GET | `/api/v1/evaluations/{evaluation_id}` | Aggregated results; redact private content unless authorized |
| GET | `/api/v1/runs/{run_id}/evaluations` | List associated evaluations |

## Verified additive metadata and export policy (2026-11-24)

Public run list/detail responses retain neutral configuration and artifact links but omit `defect_options`, defect-class distributions and private artifact paths. Each includes actual persisted task counts:

```json
{"difficulty_distribution":{"1":{"generated":3,"accepted":2,"rejected":1},"2":{"generated":0,"accepted":0,"rejected":0}}}
```

All five string keys `1`–`5` are returned, including zero buckets. These are SQL counts of task rows, not estimates from configured difficulty levels. Accepted tasks are distinct from generated tasks and scored model responses.

The export endpoint accepts `format=jsonl|parquet` and `include_answer_key=false|true`. Explicit public exports contain accepted tasks only, their matching images, sanitized validation and a public manifest; an authenticated reviewer session does not change this meaning. The frontend's existing public actions always send `false` and no reviewer credential. Separate **Reviewer JSONL / Reviewer Parquet** actions display a privileged-content confirmation before requesting `true` with an `X-Reviewer-Key` header. Wrong/missing authorization is denied, never downgraded into another export. Reviewer ZIPs retain rejected tasks and private audit evidence.

Evaluation creation, detail and list responses preserve `is_mock`, `provider_id`, `evaluation_mode` and safe `provenance`. A recognized simulator is `simulated`; a recorded real provider with successful responses can be `live`; historical rows lacking proof are `unverified`, with nullable `is_mock`. Unknown history is never inferred to be live from its model name or score. Predicted requests retain provider identity, status, latency, scoring version and error category. Failed requests have `correct=null` and do not enter accuracy denominators.

`accuracy = correct_count / successful_requests`; zero successful requests yields null/N/A. A difficulty/category bucket's scored count is `total - failed`, not its generated or rejected count. UI comparisons exclude simulated/unverified evaluations. Model scores from offline tests do not describe real model performance.

### Incremental workflow contracts

- Public task lists add optional `validation_summary={accepted,checks_passed,checks_total,rejection_codes}` from one joined query. Historical tasks with no report return null. Rejection codes and check names are restricted to known neutral identifiers; unknown text becomes `other_validation_failure`. Public detail and ZIP validation use the same projection, including cached legacy artifacts. Reviewer endpoints retain original diagnostics.
- New runs persist `dataset_version`, `dataset_sha256`, `dataset_hash_scope=all_generated_tasks` and generator versions. Public ZIP manifests separately report `exported_task_set_sha256` with `exported_task_hash_scope=accepted_tasks`. Canonical hashing sorts by task ID and excludes filesystem location and schema-label normalization; it includes question/options and encoded image hash. The whole-run hash is not the accepted export's hash.
- Evaluation request `retry_failed_from` explicitly creates a new evaluation for only failed tasks from a persisted source evaluation. Omit `sample_size`; use the original run/provider/model. Changed public content, image bytes, acceptance or unverifiable legacy provenance yields409 before transport. An empty failed set yields400. Source results remain unchanged.
- Each request has one transport attempt and a bounded timeout. Valid terminal results are persisted with batch status `completed`, `partial` or `failed`; failed requests have null correctness. A failed batch with no scored responses has N/A accuracy, not0%. No automatic paid retry or application-level provider fallback occurs.
- New submissions use durable task checkpoints. The historical terminal-only recovery limit is superseded by the contract below; older evaluations without a checkpoint plan remain readable but cannot be resumed.

- `POST /api/v1/runs` executes CPU synthesis in a bounded worker thread (`asyncio.to_thread`), enforcing `MAX_CONCURRENT_GENERATION_JOBS` (HTTP `429`), `GENERATION_TIMEOUT_SECONDS` (HTTP `504`), storage/disk quotas (`507`), and `REQUIRE_AUTH_FOR_GENERATION` (default `true` in production, returning `401`/`403`).
- `GET /api/v1/runs` and `GET /api/v1/runs/{run_id}/evaluations` support SQL pagination (`limit`, `offset`).
- `GET /api/v1/runs/{run_id}/export` builds a temporary disk-backed ZIP (`create_export_zip_file`), streams via `FileResponse`, cleans up after response, and enforces `MAX_CONCURRENT_EXPORTS` (`429`) and `MAX_EXPORT_ARCHIVE_BYTES` (`413`).
- `POST /api/v1/runs/{run_id}/evaluations` uses reproducible stratified task sampling (`select_evaluation_tasks`) prioritizing distinct images and balanced categories/difficulties, recording sampling metadata under `provenance.sampling`, and enforces `MAX_CONCURRENT_LIVE_EVALUATIONS`, `MAX_LIVE_TASKS_PER_EVALUATION`, `MAX_LIVE_REQUESTS_PER_WINDOW`, `MAX_LIVE_TOKENS_BUDGET`, `MAX_EVALUATION_DURATION_SECONDS`, and `REQUIRE_AUTH_FOR_EVALUATIONS` (default `true` in production).

### Durable submission and explicit recovery

- `POST /api/v1/runs/{run_id}/evaluations` accepts `client_request_id` (1–128 characters, letters/digits/period/underscore/colon/hyphen). Clients should generate and persist this credential-free identifier before POST. Omitted IDs receive a returned server UUID for backward compatibility; resubmitting without reusing an ID represents a new evaluation.
- The ID binds normalized run/provider/model/sample/retry intent, excluding credentials. Same ID and matching intent returns the existing record with `replayed=true` and **zero dispatch**; a mismatch returns409. Replay works even if source data subsequently changed. It does not resume an interrupted job.
- `GET /api/v1/evaluation-requests/{client_request_id}` is read-only reconciliation after a lost response. Unknown IDs return404. Startup and reads never initiate model requests.
- A new evaluation and its complete frozen plan commit before dispatch. Task transitions are `pending → in_flight → completed`; interrupted in-flight outcomes become `uncertain`. Each result/checkpoint/aggregate commits atomically. Completed wrong answers and recorded failed requests are retained and never automatically replayed.
- `POST /api/v1/evaluations/{evaluation_id}/resume` accepts only `{confirmed:true,api_key?:...}`. Provider/model come from the stored evaluation. Existing provider-specific authorization and separate credentials apply. Active lease returns409; legacy planless evaluation returns409; missing confirmation returns400. Revalidate acceptance, public inputs, actual image bytes and server-only scoring fingerprints. Only pending tasks dispatch.
- An expired last in-flight claim may be explicitly recovered to uncertain with zero new requests. Likewise, an expired running job whose last prediction already committed may be finalized with zero requests. Uncertain tasks are never reset to pending.
- `retry_failed_from` creates a separate linked child for eligible failed requests. `retry_uncertain_from` is a separate operation and additionally requires `confirmed=true`, `acknowledge_duplicate_charge=true`, and a new `client_request_id`. Omit sample_size for either retry. Same-ID replay returns its existing child; parent reservations prevent competing children from retrying the same checkpoint. If another interruption creates new eligible tasks, only the unreserved tasks are selected. Original predictions remain intact.
- Public metadata adds `checkpoint_version`, `checkpoint_counts={pending,in_flight,completed,uncertain}`, `resume_available`, `retryable_failed`, `retryable_uncertain`, `retry_children`, `client_request_id`, and safe `execution={lease_active,lease_epoch,lease_expires_at}`. Lease tokens, frozen private scoring fingerprints and API credentials are never public or stored as recovery credentials.
- Retry clients may supply `expected_retry_count` (strict integer1–100). The UI always captures this count in its confirmation and credential-free recovery intent. A changed eligible count returns409 before provider initialization, and is rechecked atomically before child creation/reservation. The value participates in idempotency when present; omission retains backward compatibility. Lost-response recovery never silently replaces the captured count.
- The execution lease is150seconds, longer than the capped120-second provider deadline, renewed per task. Short SQLite write transactions check token, epoch and expiry after obtaining the lock. HTTP awaits hold no transaction. Expired owners are fenced; recovery may wait for lease expiry. No force-replay control bypasses this fence.
- Accuracy uses only persisted successful scored results. Pending, in-flight and uncertain tasks are unscored. A batch can be `pending`, `running`, `interrupted`, `completed`, `partial` or `failed`; terminal partial means all attempted tasks have recorded outcomes, including failures.

The checkpoint design and current execution evidence are in [the durable checkpoint report](durable_checkpoint_report.md). A provider may have processed/billed a request before a crash prevented local commit; uncertain retry requires explicit acknowledgment because remote exactly-once billing cannot be guaranteed.

### Provider selection and readiness

Groq vision is also available as `provider="groq"`, default model `qwen/qwen3.8-27b`, using only `GROQ_API_KEY` (or a caller's explicit matching `api_key`) and `https://api.groq.com/openai/v1/chat/completions`. Requests use a 300-completion-token cap, no reasoning, one attempt and the standard `on_demand` service tier. This service-tier parameter does not choose free billing; the account must be on the Free plan. Existing reviewer authorization, idempotency, leases, pending-only resume and linked retry contracts apply unchanged. The UI uses server credentials for Groq and never forwards its OpenRouter override. See [executed evidence](groq_free_test_report.md).

`provider` accepts `mock`, `openrouter`, `openai`, `groq`. Omitted `model_id` defaults respectively to `mock_vision_v1`, `google/gemini-2.5-flash`, `gpt-6-luna`, `qwen/qwen3.8-27b`; the UI sends the explicit ID. Request `api_key` is used only for the selected provider, never persisted. Otherwise the matching `OPENROUTER_API_KEY`, `OPENAI_API_KEY` or `GROQ_API_KEY` environment value is used after reviewer authorization; missing authorization returns403, authorized but absent credentials returns400 before transport. The UI uses server credentials for direct OpenAI and Groq and keeps its browser OpenRouter override isolated.

Both fixed HTTPS endpoints receive the same public prompt/options and encoded challenge image. OpenAI uses `max_completion_tokens=300`, `reasoning_effort=none`; OpenRouter uses `max_tokens=300`, `temperature=0`, `provider.allow_fallbacks=false`. No arbitrary base URL is accepted. The requested model remains `model_id`; safe provider-reported identity is recorded separately in `provenance.returned_model_id` and summary `returned_model_ids`. Actual outbound image/prompt hashes, provider, request status and latency persist. Successful direct OpenAI and OpenRouter responses can be LIVE; missing evidence remains UNVERIFIED.

Health adds `providers=[{provider_id,configured,configuration_source,default_model_id}]` and returns the actual `app_env`. Configuration indicates credential presence only, not validated credentials, model reachability or permission to spend. Live smoke execution remains BLOCKED until owner approval; see [the20-task plan](live_evaluation_plan.md).

### Other migration proposals (not all implemented)

- `GET /api/v1/runs/{run_id}/review/{task_id}/mask`: reviewer-only PNG mask with strict path validation, no public CDN caching.
- `GET /api/v1/runs/{run_id}/review/{task_id}/overlay`: reviewer-only overlay generated from protected mask and box data.
- `GET /api/v1/capabilities`: source/class/category/difficulty combinations that **actually passed tests**, including disabled options and reason. May be merged into `/families` instead of a new endpoint.

Do not add Team Workspace, Live Camera, model marketplace, general dataset upload or account-management endpoints to satisfy decorative mockups.

## POST /runs example

```json
{
  "family": "manufacturing_defects",
  "task_types": ["counting", "comparison"],
  "difficulty_levels": [1, 2],
  "count": 25,
  "seed": 42,
  "output_format": "jsonl",
  "defect_options": {
    "surface": "brushed_steel",
    "classes": ["scratch", "crack"],
    "resolution": [512, 512],
    "min_instances": 1,
    "max_instances": 3
  }
}
```

Response: `{ "run_id": "...", "status": "queued|running|completed|failed", "manifest": { ... } }`; if existing API is synchronous, preserve the response shape initially and add job lifecycle only after backend tests, rather than breaking clients.

## Error semantics

- `400/422` invalid class, impossible combination, oversized job, unanswerable request.
- `401/403` missing/invalid reviewer auth or privileged evaluation permission.
- `404` unknown run/task/artifact.
- `409` conflicting job state or unsupported transition.
- `429` quota exceeded / rate limiting.
- `503` configured provider unavailable / required dependency unavailable.
- `500` internal error with generic client text; detailed stack trace only in server logs (no secrets).

## Authentication and leakage invariants

- Never accept reviewer secrets in query parameters or public image URLs; use authenticated header/session mechanism with no key in URL.
- No predictable default reviewer key, especially in distributed demo builds.
- Protect paid evaluation creation from unauthorized callers.
- Public exports must be tested for leaked answer text in validation diagnostics, EXIF/PNG metadata and filenames.
- Do not expose the restricted mask/annotation path by adding a static mount to the private directory.
- Model evaluation payload must be assembled from a public task whitelist.
