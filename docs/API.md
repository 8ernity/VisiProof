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
- Recovery applies to persisted terminal evaluations. A server crash/cancellation before the synchronous batch saves is not durably checkpointed.

### Provider selection and readiness

`provider` accepts `mock`, `openrouter`, `openai`. Omitted `model_id` defaults respectively to `mock_vision_v1`, `google/gemini-2.5-flash`, `gpt-6-luna`; the UI sends the explicit ID. Request `api_key` is used only for the selected provider, never persisted. Otherwise the matching `OPENROUTER_API_KEY` or `OPENAI_API_KEY` environment value is used after reviewer authorization; missing authorization returns403, authorized but absent credentials returns400 before transport. The UI uses server credentials for direct OpenAI and keeps its browser OpenRouter override isolated.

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
