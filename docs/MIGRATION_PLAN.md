# Migration Plan — Existing Visual Task Factory → VisiProof AI

**Source reviewed:** `Visual_Task_Factory(2).zip`, not a newly cloned project. Existing chart/gauge functionality is a legacy baseline; manufacturing functionality is not yet established. Changes below are **targets**, not completed code edits.

## 1. Preserve first; do not rewrite unnecessarily

| Existing file/area | Action | Reason |
|---|---|---|
| `services/api/main.py` | KEEP, adapt app identity/CORS/settings | Working FastAPI shell |
| `services/api/routers/runs.py` | EXTEND, keep compatible routes | Run creation/review/export contract |
| `services/api/routers/evaluations.py` | HARDEN, extend supported task parsing | Model execution and responses |
| `services/api/routers/health.py` | KEEP + real checks | Operational status |
| `services/api/routers/families.py` | REPLACE advertised families with supported manufacturing capabilities | Remove chart/gauge-first UX claims |
| `services/api/config.py` and `dependencies.py` | HARDEN | No hardcoded reviewer defaults; protect paid jobs |
| `packages/benchmark/schemas.py` | VERSIONED EXTENSION | Defect instances, masks, regions, canonical answers |
| `packages/benchmark/orchestrator.py` | ADAPT generator dispatch and independent validator | Batch workflow survives |
| `packages/benchmark/storage.py` | EXTEND | Image/mask/annotation paths, SQLite run metadata |
| `packages/benchmark/exporter.py` | EXTEND and re-audit | Split public/oracle export; avoid mask leakage |
| `packages/benchmark/evaluator.py` | KEEP/HARDEN | Provider integrations, typed scoring |
| `apps/web/app/page.tsx`, `layout.tsx`, `globals.css` | REBRAND + UI refactor | Retain current Next.js architecture |
| `apps/web/components/GeneratorView.tsx` | REWORK controls to domain-specific options | Manufacturing generator UX |
| `ExplorerView.tsx` | EXTEND image/mask/metadata browser | Dataset inspection |
| `ReviewerDrawer.tsx` | EXTEND protected overlays and derivations | Ground-truth audit |
| `EvaluationView.tsx`, `ResultsView.tsx` | REUSE plus new breakdowns | Model comparison |
| `Navbar.tsx`, `Sidebar.tsx`, `Track2InfoModal.tsx` | REBRAND/remove outdated claims | Product coherence |
| `apps/web/lib/api.ts` | UPDATE typed requests/responses only after backend schema | Avoid frontend/backend drift |
| `tests/` | PRESERVE old regression tests + add manufacturing suite | Prevent unrelated breakage |

## 2. Legacy adapters

Keep `packages/benchmark/adapters/trace_adapter.py`, `grip_adapter.py`, `grip_validator.py` and `synthetic_adapter.py` as **legacy/optional internal modules**, not the primary VisiProof AI generator. Disable them in the manufacturing UI and stop requiring their heavy research assets for normal startup. Only delete after a tested migration with explicit approval. The app must remain attributable to reused code in internal docs.

## 3. New proposed modules (create only as needed)

```text
packages/benchmark/
  defects/
    surfaces.py            # procedural clean-surface substrates
    generation.py          # orchestrate image + mask + classes
    annotations.py         # connected components, boxes, instance IDs
    questions.py           # deterministic QA templates
    difficulty.py          # difficulty mapping and rejection criteria
    validation.py          # independent rendered/mask/oracle checks
  adapters/
    autodefect_adapter.py  # AutoDefect-CV generator invocation
    industrialdefect_adapter.py  # optional IndustrialDefectLib torch → PIL/NumPy
    mmad_eval_adapter.py  # evaluation methodology adapter; optional
```

The `mmad_eval_adapter.py` is optional and should adapt evaluation conventions only; treat MMAD as a methodology reference until code/data licensing is resolved and do not import MMAD source by default.

Adapter responsibilities: convert external output into **one canonical `DefectScene` / `TaskRecord` / `AnswerKeyRecord`**; never store a raw upstream proprietary dataset as an application dependency.

## 4. Compatibility rules

- Reuse the current `GenerationSpec` shape where possible; use `family="manufacturing_defects"` and add an optional validated `defect_options` object instead of renaming all existing API fields.
- Preserve existing public routes (`/api/v1/families`, `/api/v1/runs`, `/api/v1/runs/{id}/tasks`, `/api/v1/runs/{id}/export`, evaluation routes). Add endpoints only when necessary for private annotation/mask retrieval.
- Version schemas (`schema_version="2.0"` for new manufacturing records); keep old data readable if practical. Never silently reinterpret chart tasks as defect tasks.
- Do not leak masks, boxes, hidden annotations or answers to model-facing payloads unless a question intentionally displays a **public** region marker rendered into the image.
- Gate production startup and privileged access on real environment secrets; remove predictable development secrets from distributable builds.

## 5. Migration mechanics

1. Branch or backup original project; capture baseline Git commit, test log and example dataset.
2. Add schemas and adapters with tests before changing UI.
3. Build the **one image → five questions → answers → validation** vertical slice.
4. Swap primary family list and UI controls only after `/families` reflects tested capabilities.
5. Reuse evaluator/scorer for 2 models; inspect outbound payload to ensure no oracle leakage.
6. Add mask/box overlays to protected reviewer; create new UI sections only when required by existing workflows.
7. Make a fresh dataset; never claim old chart/gauge mock results are VisiProof evidence.
8. Remove/flag legacy content from root README, footer, screenshots and demo artifacts.
9. Complete end-to-end tests; update docs to reflect tested code, not intended features.

## 6. Specific risks inherited from earlier audits

- Previous revisions contained permissive scoring (contradictory answers accepted), predictable reviewer key in development, and possible API-funded evaluation misuse. Re-test **current ZIP** rather than assume fixes persisted.
- Preserve answers in server-only `answer_key.jsonl`; eliminate hints in `validation.jsonl`, image filenames, logs and public exports.
- Export Parquet only when real Parquet serialization works; otherwise return clear unsupported status.
- Use bounded generation, task caps, storage quotas and model request budgets.

**Change control:** No mass rename of all files, no fresh framework, no replacement of real backends with demo fixtures.
