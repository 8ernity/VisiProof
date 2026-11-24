# Data Schema v2 — VisiProof AI

This documents the existing `packages/benchmark/schemas.py` Pydantic v2 contracts. Member 2 generation and the additive post-integration statistics/provenance fields are implemented; current verification and remaining limits are in `post_integration_audit.md`. Historical migration examples below should be read alongside the current source.

## Current persistence and dataset boundaries

- Stable `task_id`, `run_id`, `image_id`, seed and encoded PNG SHA-256 identify persisted examples. A new run has a new run ID; replaying a seed reproduces scene pixels within the tested dependency environment, not necessarily across platforms/library versions.
- `pipeline_version` identifies the dataset pipeline. The run/export manifest carries `generator_sources`, including native procedural, question-factory and independent-validator versions. These generated examples are controlled synthetic data, not a claim about real industrial distributions.
- Public API task lists may include rejected tasks so people can inspect them. Public ZIPs exclude them, along with answer keys, masks, instance geometry and private validation details. Their manifest declares `export_scope=accepted_tasks` and `exported_tasks`; neutral whole-run totals are retained separately.
- Reviewer exports retain all tasks and private annotations, source/substrate PNGs, binary/instance masks, validation and answers. Treat those bundles as privileged material. Binary/instance masks share the source image pixel coordinate system; displayed overlays must map to the displayed image rectangle.
- Public task fields keep `evidence_refs=[]`. Private oracle inputs never enter provider prompts. Reviewer credentials are request headers, not dataset fields or URL parameters.
- API run metadata adds actual `difficulty_distribution` buckets for levels `1`–`5`, each `{generated, accepted, rejected}`. The list implementation uses one grouped task query rather than a query per run.
- Evaluation summaries and predictions persist nullable `is_mock`, `provider_id` and safe provenance. Summaries expose computed `evaluation_mode` (`simulated`, `live`, `unverified`). The additive SQLite migration preserves old rows and scores; only the exact historical built-in mock ID is backfilled as simulated. Other old provenance remains unknown.
- An inference transport failure is `status=failed`, `correct=null`, with an error category. It is not an incorrect visual answer. Successful-response accuracy is N/A when no responses succeeded; empty category/difficulty buckets are also N/A. Simulated/unverified records do not enter live leaderboards.
- New dataset metadata includes version2.0, a canonical whole-generated-public-task hash and its explicit scope, plus existing pipeline/generator versions and generation seed. Public packages add a separate hash for their accepted records. Hashing sorts by task ID, excludes `image_path`/`schema_version`, and includes IDs, public question/options, acceptance and encoded image hashes. Hashes do not promise identical run IDs across same-seed generation jobs.
- Public list `validation_summary` contains counts and neutral rejection identifiers, or null for missing historical reports. Arbitrary diagnostic text is removed from names/codes as well as details. Public packaging reprojects cached legacy task, validation and manifest artifacts; original reviewer records remain intact.
- Evaluation provenance records selected public-task-set, actual image-byte and complete public-prompt hashes, one-attempt request policy, dataset/generator identity, seed and optional `retry_failed_from`. A retry is a new immutable evaluation, not an overwrite or silent replacement of failed predictions.
- Durable evaluations add a unique nullable client request ID, normalized request fingerprint, checkpoint version and lease owner/epoch/expiry to the existing evaluation table. Legacy rows retain version0 and all historical values. New task checkpoints are keyed by evaluation/task, with frozen public input, image/prompt hashes, server-only scoring hash, ordinal, state, prediction reference, timestamps and optional retry-child reservation. See [the design](durable_checkpoint_design.md).
- `pending` means no dispatch has been claimed. `in_flight` is durably committed before provider dispatch; interruption/expired-owner recovery makes it `uncertain`, never automatically pending again. `completed` means a committed terminal result, including incorrect answers or request failures. Prediction/checkpoint/aggregate updates are one transaction. Pending/in-flight/uncertain rows do not enter accuracy denominators.
- Resume keeps the evaluation ID and completed predictions. Failed and acknowledged uncertain retries create separately linked children with fresh plans; parent results stay intact. No provider API key, reviewer key or credential-bearing request body is included in persisted request intent or recovery records. Private scoring fingerprints and lease tokens are excluded from API/export projections.

## 1. Generation request

```json
{
  "family": "manufacturing_defects",
  "task_types": ["identification", "counting", "spatial", "comparison", "region"],
  "difficulty_levels": [1, 2, 3],
  "count": 25,
  "seed": 42,
  "output_format": "jsonl",
  "defect_options": {
    "surface": "brushed_steel",
    "classes": ["scratch", "crack", "pitting", "stain"],
    "min_instances": 1,
    "max_instances": 3,
    "resolution": [512, 512],
    "lighting": "normal",
    "blur": "none",
    "noise": "low"
  }
}
```

`count` should mean **question tasks** (preserve existing API semantics), while manifest separately reports **unique image count**. If multiple questions share one image, do not pretend `count` equals images. Explicitly validate availability of each class/category/difficulty combination. Include `dent` only after verified capability is enabled.

## 2. Restricted defect scene record

```json
{
  "schema_version": "2.0",
  "image_id": "img_00001",
  "image_path": "images/img_00001.png",
  "image_sha256": "<sha256>",
  "width": 512,
  "height": 512,
  "mask_path": "private/masks/img_00001.png",
  "instance_mask_path": "private/instances/img_00001.png",
  "mask_sha256": "<sha256>",
  "seed": 42,
  "surface": "brushed_steel",
  "render_conditions": {"lighting": "normal", "blur": 0, "noise": 0.01},
  "source": {"generator": "autodefect_adapter", "commit": "PIN_AT_INTEGRATION"},
  "instances": [
    {
      "instance_id": "def_1",
      "class": "scratch",
      "bbox_xywh": [72, 90, 145, 8],
      "centroid_xy": [144.5, 94.0],
      "area_px": 570,
      "mask_value": 1,
      "visible": true
    }
  ]
}
```

Actual pixel area and bbox values must be **calculated**, not accepted from this illustrative example. Hidden source `mask_path`, `instance_mask_path`, `instances` and conditions that reveal answers belong in reviewer-only storage.

## 3. Public task record

```json
{
  "schema_version": "2.0",
  "task_id": "run_001_q_00001",
  "run_id": "run_001",
  "image_id": "img_00001",
  "image_path": "images/img_00001.png",
  "image_sha256": "<sha256>",
  "family": "manufacturing_defects",
  "task_type": "counting",
  "difficulty": 2,
  "seed": 42,
  "question": "How many distinct defects are visible?",
  "answer_type": "number",
  "validation_status": "accepted"
}
```

Keep compatibility with existing `TaskRecord` fields (`evidence_refs`, etc.) but do not put hidden instance IDs, private coordinates or expected answer in the model-facing task unless intentionally visible on the challenge itself.

## 4. Restricted answer key

```json
{
  "task_id": "run_001_q_00001",
  "reference_answer": "1",
  "answer_type": "number",
  "scoring_rule": {"kind": "integer_exact_match", "version": "v2"},
  "oracle_inputs": {"instance_ids": ["def_1"], "count_rule": "separate_visible_components"},
  "reference_method": "independent_instance_mask_count_v2"
}
```

Do not send this record to the VLM or embed its fields in publicly visible image filenames/metadata. For region questions store a **public visible** region indicator in rendered image and a **private** precise geometry in the answer key.

## 5. Validation record

`ValidationReportRecord` from the existing app may be retained. Extend check names to `mask_alignment`, `bbox_consistency`, `visual_visibility`, `answer_recomputation`, `semantic_label_audit`, `export_isolation`. `to_public_safe()` must suppress numbers or strings that reveal an answer, not merely replace obvious `reference_answer` keys.

## 6. Run manifest and evaluation record

Use existing `RunManifest` and `ModelPrediction` / `EvaluationSummary` with additional versioned fields:

- `images_generated`, `questions_generated`, `tasks_accepted`, `tasks_rejected`, `class_distribution`, `question_category_distribution`, `difficulty_distribution`, `render_condition_distribution`.
- `source_revisions`, `dependencies_fingerprint`, `generation_seed`, `validator_version`, `oracle_version`.
- `evaluation_mode = live|mock`, `model_id`, `provider_id`, request failures, per-category accuracy, scoring version.

Never compare `accuracy` across model runs with different image/question/config subsets without showing those differences.

## 7. Filesystem layout

```text
data/runs/<run_id>/
  public/
    images/<image_id>.png
    tasks.jsonl
    manifest_public.json
  private/
    masks/<image_id>.png
    instances/<image_id>.png
    annotations/<image_id>.json
    answer_key.jsonl
    validation_diagnostics.jsonl
  exports/
    public_dataset.zip
    reviewer_dataset.zip            # authorized only, not public static
```

Keep private artifacts **outside** publicly served static routes. The existing app's storage layout may differ; add a mapping layer instead of silently changing existing run paths.

## 8. Schema versioning and migration

- New domain uses `schema_version="2.0"` with explicit validation.
- Existing chart/gauge records remain readable as v1 where feasible; otherwise return a migration notice.
- Add round-trip tests for JSONL, Parquet (if supported), relative paths, instance masks and bbox arrays.
- Include a `data_dictionary` for all enums and units; no implicit numeric tolerances or unlabelled coordinate systems.
