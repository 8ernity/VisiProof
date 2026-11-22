# Upstream Repository Evidence and Adoption Decisions

**Checked against published GitHub README/repository pages on 2026-11-21.** This is **source-level desk research**, not an execution audit of these new upstream projects. Record exact commit SHA at integration time. Sources and original licenses must be inspected and cited in the implementation PR.

## Repository 1 — IndustrialDefectLib

URL: https://github.com/SimonThomine/IndustrialDefectLib  
Published layout: `source/`, `samples/`, `images/`, `app.py`, README, `LICENSE.txt`.  
README says MIT and documents:

```python
image = Image.open('path/to/image').convert('RGB')
defGen = DefectGenerator(image.size)
defect, mask = defGen.genDefect(image, defectType=['nsa'])
```

Method names: `nsa`, `structural`, `textural`, `blurred`, `cutpaste`, `cutpasteScar`; documented output type is `torch.Tensor` image and mask (or lists when `return_list=True`). Its implementations are inspired by NSA, DRAEM, MemSeg, CSE and CutPaste.

**Important:** these labels describe **synthesis approaches**, not verified `scratch/crack/dent/pitting/stain` categories. It cannot be used as a semantic class oracle without additional justified labeling and review. Its external texture/data dependencies need to be inventoried. Use as an **optional variation source**, behind an adapter, after a minimal smoke test.

## Repository 2 — AutoDefect-CV

URL: https://github.com/IshankMittal/AutoDefect-CV  
README documents `autodefect/` Python modules for `preprocessor.py`, `segmentor.py`, `feature_extractor.py`, `classifier.py`, `visualizer.py` and a headless CLI:

```bash
python main.py generate-data --count 5 --output-dir sample_data
python main.py evaluate --dataset-dir sample_data --output-dir results
python -m unittest discover tests
```

Published image classes: **Crack, Scratch, Pitting/Porosity, Discoloration, Defect-Free**; surfaces include brushed steel, milled aluminum, ceramic; outputs include `ground_truth.json`, annotated PNGs and diagnostic visualizations. Technology is Python/NumPy/OpenCV-style image processing, with classical morphology, CLAHE, Sobel, geometric features and rule-based classification.

**Important:** Its README mentions MIT, but a dedicated license file was not established in this review. **Verify actual grant/terms before copying source code.** Its README's performance measurements are upstream claims, not new VisiProof results. It does **not** establish a validated `dent` generator. Treat `stain` as a *proposed mapping* from discoloration only after image-label review.

**Recommendation:** first procedural clean surface and explicitly labeled defect examples; maintain its detection outputs as *secondary diagnostics*, not independent reference truth by default.

## Repository 3 — MMAD

URL: https://github.com/jam-cc/MMAD  
ICLR 2025 benchmark; published 8,366 industrial images, 39,672 multiple-choice questions and seven subtasks. Repository includes `evaluation/`, `dataset/MMAD/`, results and README with model-specific scripts, separate provider keys, example model paths, few-shot protocol, and a leaderboard. GitHub README mentions **MMAD-BBox** localization annotations and BBox-mask IoU work.

**Important:** An explicit reusable code license and separate dataset/third-party redistribution permissions were **not established** here. Data can derive from multiple industrial datasets with different terms. Do not copy MMAD evaluation code, image corpus, prompts, or derived labels until authorization is clear. Cite its research methodology; design original synthetic questions and keep benchmarks conceptually separate from official MMAD scores.

**Recommendation:** use its *task taxonomy, controlled model-comparison protocol, and failure-analysis principles* as references; reuse our existing evaluator and adapters rather than importing all its model implementations.

## Source-to-feature matrix

| Feature | Primary source | Secondary reference | Proposed integration status |
|---|---|---|---|
| Procedural metal surface and semantic classes | AutoDefect-CV | team guide | **P0, code rights check pending** |
| Additional synthetic anomaly variations + masks | IndustrialDefectLib | guide | Optional; labels need validation |
| Five defect classes | Team guide | AutoDefect-CV (4 + clean) | Dent missing; implement/validate or disable |
| Per-instance bbox/area/position/mask | Our canonical validator using OpenCV/NumPy | AutoDefect-CV outputs | Required; not assumed to be upstream-provided per-instance |
| Five QA categories, typed ground truth | Team guide | MMAD taxonomy | Our deterministic implementation |
| Multimodal evaluation protocol | Existing app evaluator | MMAD | Reuse/harden existing API integration |
| Results and failure explanations | Existing app + guide | MMAD | Original outputs; no borrowed benchmark score claims |

## Adoption gate for each upstream component

1. Record exact commit, required Python version, dependencies and optional datasets.
2. Inspect installation scripts/network access and all asset licenses.
3. Run an isolated minimal example without privileged shell/network permissions.
4. Verify image/mask size, data types, semantic labels and deterministic behavior where promised.
5. Build a thin adapter with golden fixtures and negative tests.
6. Keep attribution/copyright notices in `THIRD_PARTY.md` and code headers where required.
7. If any gate fails: mark **BLOCKED**; keep a safe internal fallback or narrow the advertised scope; never fake integration.
