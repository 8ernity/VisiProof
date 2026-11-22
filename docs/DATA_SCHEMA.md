# Data Schema v2 — VisiProof AI

This extends the existing `packages/benchmark/schemas.py` Pydantic v2 records rather than replacing the entire API. All structures below are **proposed migrations** and must be implemented/tested.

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
