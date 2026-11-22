# Benchmark Questions, Independent Validation and Scoring

This is the scientific correctness contract. Generating a plausible image and plausible answer is **not** enough. Each accepted question must be answerable from visible pixels and verified without consulting the evaluated model.

## 1. Five question categories from the Project Guide

| Category | Example | Answer type | Oracle |
|---|---|---|---|
| Identification | Which type of defect is indicated by the visible outline? | enum/class | Referenced instance class, after visual class verification |
| Counting | How many distinct defects are present? | integer | Instance count from independently validated mask components |
| Spatial | In which quadrant is the largest defect? | enum/location | Largest instance centroid and explicit tie policy |
| Comparison | Which marked defect has the greatest visible area? | label/ID | Independently recomputed pixel areas of distinct instances |
| Region | How many scratches lie entirely inside the highlighted area? | integer | Visible region geometry + instance masks; specify inside/overlap policy |

**Crucial:** For localized questions, identifiers such as `A`, `B` must be **visibly printed on the challenge image**, or the question must use an unambiguous visual descriptor. Do not ask about private mask colors or metadata that the model cannot see.

## 2. Five difficulty levels, not synonymous with categories

L1 clear single observation; L2 simple count/position; L3 multi-object comparison; L4 compound constraints under controlled nuisance; L5 verified multi-step or paired-condition reasoning. Every generated task should store an explicit `difficulty_reason` **privately**; no arbitrary level labels.

## 3. Independent verification stages

1. **Schema check:** correct dimensions, enums, seed, stable IDs, required files.
2. **Mask reconstruction:** independent code reopens PNG, finds connected components/instance labels, recomputes count/area/centroid/bbox; compares against annotations.
3. **Render evidence check:** mask overlaps a perceptible change relative to clean substrate; target not clipped; adequate contrast/size; declared class visually plausible.
4. **QA recomputation:** standalone validators recalculate answers from raw masks and published task question parameters rather than using the generator's answer string.
5. **Answerability rules:** region/labels visible, comparisons not ties unless tie semantics defined, small defects distinguishable.
6. **Public/private projection audit:** ensure only safe fields leave the scorer/reviewer storage boundary.
7. **Sampled human inspection:** reviewers inspect image alone first and answer independently, then compare with keys; track rejection reasons and inter-reviewer disagreement when relevant.

A model's own answer, a synthetic generator's `ground_truth.json`, or AutoDefect-CV's predicted classification must never be the **sole** independent validator.

## 4. Metamorphic and negative tests

- Tamper answer count by +1 → reject.
- Remove a defect pixel mask or substitute wrong mask file → reject.
- Shift bbox outside true component → reject.
- Blur/occlude referenced target below visibility criterion → reject.
- Position bin computed near a quadrant boundary → reject ambiguous case or use explicit boundary policy.
- Two defects tied for largest → reject singular largest question or change to explicit multi-answer wording.
- Fake a category that does not match visual appearance → reject via sampled label audit.
- Verify identical seed/config/revision replays within pinned environment; changing renderer version must alter provenance.

## 5. Evaluation contract

- Send `{image, question, allowed visible options}` to model provider, no oracle or hidden data.
- Record raw answer, parsed answer, provider/model ID, latency, token count, request success/failure and scoring policy.
- Multiple-choice answers: normalize explicit option ID; treat contradictory (`A or B`) as **ambiguous**, not correct.
- Numeric counts: exact integer match; zero vs unspecified is not equivalent.
- Class names: canonical alias map reviewed in advance; do not accept substring matching (`not scratch` vs `scratch`).
- Location bins: compare entire canonical enum; unknown or contradictory locations fail.
- Pixel/bbox outputs: score IoU only when the response includes a valid bbox in declared coordinates; never invent predicted boxes.
- Compute precision, recall, F1 only for metrics with meaningful class-level predictions and labels; do not derive detection F1 from question-answer accuracy.
- A failed API request is **unevaluated**, not an incorrect prediction. If no successful responses, accuracy is `null`/N/A, not 0%.
- Mock providers remain labeled **SIMULATED** and excluded from real-model claims.

## 6. Failure analysis rubric

For each failure record `error_category`: `perception`, `counting`, `localization`, `comparison`, `reasoning`, `format_or_parse`, `model_request_error`, or `uncertain`; show model answer, reference, task image, private overlay to an authorized reviewer, and one brief explanation grounded in the visible evidence. Do not fabricate chain-of-thought or assign psychological causes to a model.

## 7. Export isolation

Public `tasks.jsonl`/images contain only answerable input; private `answer_key.jsonl`, annotation JSON/masks, oracle checks and detailed validator messages are protected. `validation.jsonl` in public ZIP must be **sanitized** to avoid covert answer leakage. Review `parquet` schema separately; do not assume JSONL filtering automatically applies.

## 8. Minimum benchmark audit report

Include generation requests/accepted/rejected, class/size/difficulty distributions, human-review sample size and failure counts, model API success/error counts, category accuracies and meaningful failure examples. Clearly disclose that synthetic-image performance does **not** prove real factory quality-control performance.
