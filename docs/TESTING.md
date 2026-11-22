# Testing and Verification Plan — VisiProof AI
**Team Starter Split Test Taxonomy**

In the modular starter codebase, tests are clearly classified between **Member 1 (Core Platform)** and **Member 2 (Computer Vision)**:

### Test Suite Status Summary
- **Total Tests Collected:** 79 items
- **Active Passing Tests (Core Platform):** **62 passed (100% pass rate)**
- **Pending Implementation Tests (Member 2 CV):** **17 skipped** (`@pytest.mark.skip(reason="Pending Member 2 Computer Vision implementation")`)
- **Frontend Build Status (Member 3):** Clean production build (`npm run build`) completed with 0 errors.

---

## 1. Clean environment checks

```bash
python -m pip install -r requirements.txt
python -m pytest tests/ -q
# In apps/web:
npm ci
npm run build
```

Actual working commands may differ after migration; update this file from execution. Never fake a clean install if dependencies are unavailable.

## 2. Generation tests

- Generate procedural clean brushed-steel image with fixed seed and valid RGB/width/height.
- Generate scratch, crack, pitting, stain/discoloration; test dent **only when implemented and approved**.
- Include clean no-defect control.
- Verify binary/instance masks correspond to changed areas, sizes and shapes.
- Check bounding boxes, pixel area and centroid independently from mask PNG.
- Verify masks remain aligned after resizing and cropping; reject wrong interpolation or pixel offset.
- Check material textures and rights/attribution metadata.
- Verify same-seed replay under pinned dependency environment; record changed revision hashes.
- Verify large batch count/response limits and generator fail-safe under invalid configuration.

## 3. Questions and validators

- One positive and one negative fixture per five question categories.
- L1–L5 maps to distinct challenges, not just labels; no silent level fallback.
- Corrupt mask, bbox, class, count, region, reference answer; ensure rejection.
- Hide/blur target defect below legibility threshold; ensure rejection or unsupported warning.
- Largest-area ties and region boundary hits use explicit reject/tie policy.
- Check question is solvable by **image alone**; reviewer should not need hidden metadata.
- Run manual image-only review of a randomized sample; report sample size and rejection counts.

## 4. Scorer regression

These must **fail** appropriately:

| Model output | Reference | Outcome |
|---|---|---|
| `not scratch` | `scratch` | Incorrect |
| `2 or 3` | `3` | Ambiguous; not correct |
| `11` | `1` | Incorrect |
| `upper left or lower left` | `upper left` | Ambiguous; not correct |
| `crack, scratch` | `crack` (single-choice) | Incorrect or ambiguous |

Numeric answers require exact integer match for counts. Explicit tolerance only for measured length/area tasks (if added). Missing API responses are `failed`/unevaluated, not wrong answers.

## 5. Export and authorization security

- Unauthenticated reviewer answer-key requests reject with 401/403.
- Reviewer secret is not in browser bundle, URL, exports or logs; no predictable default password.
- Public ZIP contains no oracle inputs, private mask pixels, hidden box coordinates or reference answers, even inside validation messages, PNG metadata or Parquet columns.
- Reviewer-only export is authenticated with headers/session; never with query-string secret.
- Zip-slip traversal, symlinks, directory escape, decompression bombs and oversized image payloads are rejected.
- Unauthorized paid model evaluation is rejected; provider call quota works.

## 6. Evaluation tests

- Fixed stub transport verifies payload contains **only** image/question + public options.
- Two model configurations receive identical task IDs and images.
- Live API tests run only with legitimate credential and explicit consent for billed calls.
- 429, timeout, malformed answer, invalid provider ID, transient 500 and user cancellation handled.
- Mock results explicitly marked and omitted from live comparison statistics.
- Accuracy denominator = successful scored responses; failed requests separate; no responses → N/A.
- Category/class/size/lighting/difficulty error breakdowns match hand-calculated fixtures.
- BBox IoU only when predicted bbox is returned; segmentation IoU only for returned mask.

## 7. Frontend/browser checks

- Every visible navigation tab works, all controls invoke real backend features.
- Generate → Explorer → Review → Evaluation → Results → Export works end-to-end.
- No unsupported defect class selectable; disabled UI explains why.
- Mobile/tablet layout, keyboard operation, visible focus, error/empty/loading states.
- No fictitious generated datasets, model leaderboard scores, or success toasts.

## 8. Required integrated acceptance run

1. Clean startup.
2. Generate a 25-question run from supported manufacturing defect classes, with at least 5 real images.
3. Inspect saved PNGs, masks, JSON and hashes; count accepted/rejected.
4. Generate one task per question category, pass independent validator, corrupt one fixture and see rejection.
5. Export public ZIP; verify no oracle leakage.
6. Authenticate reviewer; inspect mask overlay and reference answer.
7. Evaluate same accepted tasks with 2 configured models where credentials available; inspect raw requests.
8. Compare actual accuracy/latency and at least one true failure example.
9. Restart and confirm persisted data and exports work.
10. Record exact environment, commands, test logs, images and final readiness in `FINAL_VERIFICATION_REPORT.md`.

**Readiness labels:** `NOT STARTED`, `IMPLEMENTED/UNVERIFIED`, `TESTED/READY`, `BLOCKED`. No claim that all tasks or models are 100% accurate without supporting evidence.
