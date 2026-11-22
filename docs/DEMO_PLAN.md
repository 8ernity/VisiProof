# Judging Demo — VisiProof AI (Innodata Track 2)

This mirrors the Project Guide's pages 10–11. All figures/screens must come from **real completed VisiProof runs**, not illustrative mockups.

## 1. One-sentence pitch

**VisiProof AI generates synthetic manufacturing defect images with independently verified answers and tests whether multimodal AI can reliably identify, count, locate, and reason about visible defects.**

## 2. Demo sequence

1. Open the actual VisiProof AI dashboard: state the practical application and why wrong defect interpretation matters.
2. Choose `Manufacturing Surface Quality Inspection` and configured defect classes (only supported/tested ones).
3. Generate a small reproducible batch of images; show seed, surfaces and controlled variations.
4. Open one generated image with a scratch/crack/pitting/stain. Explain image, question and ground truth are distinct artifacts.
5. In protected reviewer mode, show reference masks, bounding boxes, defect count/class/area/region and separate Python validation checks.
6. Open five questions across identification/counting/spatial/comparison/region categories; verify all are visually answerable.
7. Show at least one deliberately corrupted example that **validator rejects**. This is the strongest proof that generation alone isn't treated as truth.
8. Run two configured multimodal models on **the same accepted image/questions**; show request status and latency.
9. Compare measured accuracy by category/difficulty/condition, inspect one incorrect response and the evidence that contradicts it.
10. Export accepted public tasks and show that answer keys/private masks are separated.
11. Explain that results measure synthetic visual reasoning, **not industrial production safety certification**.

## 3. First milestone (minimum vertical slice)

Before polishing the complete dashboard: **one generated image, real defect metadata/mask, five questions, five correct answers, independent validation, and a two-model comparison** (or clearly marked blocked live credentials and demonstrated provider contract tests). The Project Guide explicitly recommends this sequence.

## 4. Evidence bundle to prepare

- Generated `image.png`, `mask.png`, `annotation.json` from same seed.
- Five public `TaskRecord` items and matching restricted answers.
- `validation_report.json` with at least one negative test rejection.
- Public `tasks.jsonl`/images ZIP and private answer-key ZIP inventory.
- Evaluation predictions for two models with exact model IDs/config/dates.
- Metrics table with denominator and per-category breakdown.
- Screenshots from actual application, Git commit, clean install/test log, license provenance and limitations.

## 5. Judges' likely questions

**How is truth known?** Deterministic scene geometry and saved masks, then independent image and answer checks plus human sampled review.

**How is this different from a defect detector?** It doesn't claim to inspect real production lines; it builds examinations and grades existing multimodal models.

**How is it different from MMAD?** It creates controlled, reproducible new synthetic images/tasks and performs image-grounded verification; it does not claim official MMAD dataset parity or scores.

**What if synthetic images look unrealistic?** Show texture provenance, controlled variations, independent visibility tests and synthetic-to-real limitation.

**Why trust the scores?** Typed scorer, negation/ambiguity regression tests, failed requests excluded from wrong-answer counts, public/private split.

**Can you reproduce results?** Same code revision/environment/seed → replay images/questions/keys, with hashes; cross-platform bitwise identity is not promised unless tested.
