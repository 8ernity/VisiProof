# API Contract — existing endpoints, VisiProof extensions

The source ZIP already has these FastAPI routes; **prefer extending them** rather than inventing a second API. All shapes below are proposed for implementation after `DATA_SCHEMA.md` is accepted.

| Method | Existing route | VisiProof behavior |
|---|---|---|
| GET | `/api/v1/health` | Health/feature readiness, no fake provider online claims |
| GET | `/api/v1/families` | Return only validated `manufacturing_defects` capability/options by default |
| POST | `/api/v1/runs` | Validate `GenerationSpec` plus `defect_options`; bounded generation job |
| GET | `/api/v1/runs` | List run summary with counts/status |
| GET | `/api/v1/runs/{run_id}` | Run manifest, neutral config/provenance |
| GET | `/api/v1/runs/{run_id}/tasks` | Public-safe paginated tasks; no keys/masks |
| GET | `/api/v1/runs/{run_id}/tasks/{task_id}/public` | Public task image/question metadata only |
| GET | `/api/v1/runs/{run_id}/tasks/{task_id}` | Reviewer-only oracle/annotations/validation; auth required |
| GET | `/api/v1/runs/{run_id}/images/{task_id}` | **Challenge image only**, path confined |
| GET | `/api/v1/runs/{run_id}/export` | Sanitized public ZIP by default; private ZIP authorized and protected |
| POST | `/api/v1/runs/{run_id}/evaluations` | Authorized rate-limited model evaluation, no oracle in outbound payload |
| GET | `/api/v1/evaluations/{evaluation_id}` | Aggregated results; redact private content unless authorized |
| GET | `/api/v1/runs/{run_id}/evaluations` | List associated evaluations |

## Additional routes only if required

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
