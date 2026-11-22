# VisiProof AI — Web UI Specification

## Visual direction

Use the **colorful, soft 3D claymorphism** previously selected by the team: sky-blue backgrounds, warm cream surfaces, coral-orange primary actions, teal/mint indicators, yellow highlights, rounded 20–28px cards and realistic soft shadows. Do **not** force purple-only branding. Keep contrast, spacing and performance suitable for dense task tables. Upstream repository names appear in attribution/technical pages only, never as user-facing product tabs.

## Navigation and pages

1. **Overview:** real number of images, tasks, accepted/rejected records, actual evaluation runs, run status and recent error summaries. No fictitious activity.
2. **Generate Dataset:** material (brushed steel/aluminum), supported defect classes, image/QA count distinction, question categories, L1–L5 levels, controlled variations, seed, Generate, and real preview.
3. **My Datasets:** actual generated image gallery, filter by defect/difficulty/question family, validation status, run config, downloadable public export.
4. **Review & Verify:** protected authorization; original image, bbox/mask overlay toggle, instance list, reference answer and independent checks, explicit reject reasons, no private caching.
5. **Model Evaluation:** choose accepted dataset, two or more configured VLMs, start evaluation, show status/errors/cost caution and actual predictions.
6. **Results & Analysis:** overall and per-category/per-class/per-difficulty/per-condition metrics, latency, correct/incorrect count, evidence-backed failure examples, exportable reports.
7. **Settings:** API/service availability, server-side provider configuration status, view preferences, safe job caps and reviewer access; no exposed secrets.

**Playground:** only if the existing app already has a usable single-task evaluator; otherwise do not add a standalone page.

## Dashboard structure

Top: metrics based on persisted run data. Middle: `New Defect Benchmark` configuration and actual example image preview; review status / model-evaluation summary. Bottom: actual recent runs, export/review shortcuts. Preserve existing app navigation if lower-risk and more functional than a full redesign.

## Generator controls

- Defect class chips must be generated from `/families` or capabilities API; unsupported `dent` is disabled with explanation.
- Distinguish `images` vs `questions` (e.g., one image can have five questions).
- Difficulty/options not backed by generator must be disabled, never silently substituted.
- Preview has no visible oracle answer in ordinary user/model view.
- Generation summary reports accepted vs rejected, rejects with short reason and independent validation coverage.

## Reviewer and evaluation security

Protected overlay/masks/answer key **only after server-authenticated reviewer request**; do not put secrets in URL or local client-bundle defaults. In evaluation, label mock and live results clearly, handle empty/error states, and never show unsourced charts as measurements.

## Accessibility and mobile

Keyboard-operable controls, semantic buttons, visible focus, sufficient text contrast, loading states, alt text for synthetic images, tables accessible on mobile, and non-color-only status. Clay shadows may not obscure small labels or numeric evidence.

## Design source status

Previous generated UI images are **visual references only**, not proof of supported functionality. Remove their hypothetical Team Workspace, Natural Scenes, model success numbers or other unsupported claims from the product implementation.
