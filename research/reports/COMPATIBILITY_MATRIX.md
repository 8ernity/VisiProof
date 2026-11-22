# Cross-Repository Compatibility Matrix

**Target Application Architecture:** Visual Task Factory  
**Target Application Stack:**
- **Backend:** Python 3.11+, FastAPI, Pydantic v2
- **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS, Lucide
- **Storage:** SQLite (jobs/metadata), local filesystem (images/manifests)
- **Data Export:** JSONL (`tasks.jsonl`, `answer_key.jsonl`, `validation.jsonl`), Parquet/ZIP optional
- **Testing:** pytest (Python), Vitest (Next.js)

**Evaluated Repositories:**
- **Repo A — TRACE:** `5657d0dd154f385ddc4053a89fc89b103af1a097` (Apache-2.0)
- **Repo B — GRIP:** `0681023279aec945228b44077ce20332d38fdded` (MIT)
- **Repo C — Code-based Synthetic:** `174f180175f0063ed0f81cb1690746c437a29fae` (MIT)

---

## 1. Master Compatibility Matrix

| Dimension | Target Stack Requirement | Repo A (TRACE) | Repo B (GRIP) | Repo C (Synthetic) | Integrated Status | Resolution / Adapter Strategy |
|---|---|---|---|---|---|---|
| **Python Runtime** | Python 3.11+ | `>=3.10` (tested on 3.11.9) | `>=3.10` (tested on 3.11.9) | `>=3.10` (tested on 3.11.9) | **COMPATIBLE** | All three run natively on Python 3.11. |
| **Pydantic Compatibility** | Pydantic v2 (`model_dump`, `BaseModel`) | No Pydantic dependency internally; compatible with v2 | Depends on `pydantic!=2.0.*...<3` (v2 installed: 2.14.3) | Depends on `pydantic>=1.9.2` (v2 installed: 2.14.3) | **COMPATIBLE** | Pydantic 2.14.3 runs seamlessly across all three. |
| **Numerical & Data Stack** | `numpy>=1.26`, `pandas>=2.0` | `numpy>=1.24`, `scipy>=1.10` (no pandas dependency) | `numpy>=1.26`, `pandas>=2.0` | `numpy>=1.26,<3`, `pandas>=2.0,<3` | **COMPATIBLE** | Mutual resolution to `numpy 2.4.6` and `pandas 2.3+` confirmed. |
| **Image Rendering Backend** | Headless Raster (PNG, RGB, standard DPI) | `Pillow>=9.0`, `cairosvg>=2.7` | `Pillow>=10.0` | `matplotlib>=3.8` (Agg), `seaborn` | **ADAPTER REQUIRED** | Matplotlib and Pillow are compatible. `cairosvg` requires native C libraries (`libcairo-2.dll`), so SVG icon tasks must be isolated or rendered via Docker. |
| **Package Namespaces** | Clean modular imports | `trace_tasks.*` | Flat scripts + `grip_eval.*` | Flat scripts + `src.*` | **ADAPTER REQUIRED** | Repo C uses generic `src.*` namespace which conflicts if imported directly. Must isolate under `integrations/codebased/`. |
| **Data Contract Schemas** | Public task vs Private answer key split | Emits unified `TaskOutput` (`prompt`, `answer_gt`, `annotation_gt`, `trace_payload`) | Emits JSON dictionary with `questions[]` (`question_text`, `ground_truth`) | Emits `[{"question", "answer", "meta"}]` | **ADAPTER REQUIRED** | Adapter maps each upstream schema into canonical `TaskRecord`, `AnswerKeyRecord`, and `ValidationReportRecord`. |
| **Difficulty Stratification** | Standardized 1–5 integer difficulty | Multi-parameter continuous reasoning load (0.0–1.0) | Strict 5-level categorical hierarchy (L1 to L5) | Template-based meta tags (`op`: `argmax`, `argmin`, `compare`, etc.) | **ADAPTER REQUIRED** | Adopt GRIP's 5-level taxonomy as the benchmark standard. Map TRACE continuous load and Synthetic ops to levels 1–5. |
| **Coordinate Systems** | Standardized pixel / normalized bounds | Pixel coordinates `[x, y]` or `[x1, y1, x2, y2]` | Pixel coordinates `(x, y)` & radial angles (degrees) | Pixel-relative chart elements | **COMPATIBLE** | Standardize canonical coordinates as pixel-absolute `[x, y]` with mandatory canvas size declaration. |
| **Independent Validation** | Independent visual and mathematical check | Built-in strict reproducibility hash check + witness symbolic | Independent pixel color/angle checks + exact Fraction recomputation | Pre-computed mathematical aggregation from data slice | **COMPATIBLE** | Combine GRIP's pixel-inspection and Fraction recomputation with TRACE's witness check. |
| **Model Evaluation Harness** | Async API client, metrics, cost tracking | None (benchmark generation only) | `grip_eval/openrouter.py` (AsyncOpenAI, tokens, latency, cost) | `src/evaluation.py` (Cohere VLM client) | **ADAPTER REQUIRED** | Standardize on `grip_eval`'s OpenAI-compatible async client. It works with OpenRouter, OpenAI, vLLM, and LiteLLM. |
| **Web UI Architecture** | Next.js 15, React 19, TypeScript | No UI (Python only) | Jupyter notebooks only (`GRIP_Model_Evaluation.ipynb`) | Next.js 15.3.1, React 19, Tailwind v4, Pyodide WASM | **COMPATIBLE** | Directly adopt Repo C's Next.js application shell, component design system, and Pyodide sandbox. |
| **Licensing** | Commercial/Permissive open source | Apache-2.0 + OFL/CC/MIT assets | MIT | MIT | **COMPATIBLE** | Apache-2.0 and MIT are mutually compatible. Bundle upstream NOTICE and LICENSE attribution. |
| **Security: Code Execution** | Strictly controlled renderers; no host exec | Pure controlled generation functions | Pure controlled generation functions | Contains unsandboxed `subprocess.run` in `pipeline.py` | **CONFLICT** | `pipeline.py:run_generated_code()` is marked **BLOCKED**. Replaced entirely by controlled `render.py`. |

---

## 2. Detailed Dependency Conflict & Resolution Analysis

### Python Dependencies
1. **`numpy` & `pandas`:**
   - TRACE requires `numpy>=1.24.0` (does not use pandas).
   - GRIP requires `numpy>=1.26`, `pandas>=2.0`.
   - Synthetic requires `numpy>=1.26,<3`, `pandas>=2.0,<3`.
   - **Resolution:** `numpy==2.4.6` and `pandas==2.3.3` cleanly satisfy all three repositories simultaneously.
2. **`Pillow` & `matplotlib`:**
   - TRACE requires `Pillow>=9.0.0`.
   - GRIP requires `Pillow>=10.0`, `matplotlib>=3.8`.
   - Synthetic requires `matplotlib>=3.8,<4`, `seaborn>=0.13`.
   - **Resolution:** `Pillow==13.0.0` and `matplotlib==3.11.2` install and function across all test suites without version pin conflicts.
3. **`pydantic`:**
   - Both GRIP and Synthetic depend on Pydantic. We confirmed `pydantic==2.14.3` installed cleanly and powers our canonical contracts across all environments.
4. **`cairosvg` (TRACE specific):**
   - TRACE lists `cairosvg>=2.7.0`. On Windows, `cairocffi` fails if `libcairo-2.dll` is missing.
   - **Resolution:** Scoped loading allows running TRACE `charts` and `geometry` tasks without importing `cairosvg`. If SVG icon tasks are needed, deploy in a Linux Docker container with `libcairo2`.

### Package Namespace Collision Risk
- Repository C contains top-level folders named `src/` (`src/render.py`, `src/utils.py`, `src/pipeline.py`) and root scripts (`main.py`).
- If pasted directly into a single root directory, `src` collides with any other `src/` directory.
- **Resolution:** Isolate each integration into dedicated namespaces under `integrations/`:
  - `integrations/trace/`
  - `integrations/grip/`
  - `integrations/codebased/`

---

## 3. Data Schema Translation Feasibility

### Input Generation Spec -> Canonical Generation Spec
```json
{
  "family": "charts",
  "task_types": ["order_statistic_label", "gauge_reading"],
  "difficulty_levels": [1, 2, 3, 4, 5],
  "count": 10,
  "seed": 42,
  "output_format": "jsonl"
}
```

### Upstream to Canonical Mapping
```
TRACE TaskOutput:
  output.prompt           --> TaskRecord.question
  output.answer_gt.value  --> AnswerKeyRecord.reference_answer
  output.annotation_gt    --> TaskRecord.evidence_refs
  output.image            --> TaskRecord.image_path (saved as PNG)

GRIP Scene & Questions:
  scene.questions[i].text --> TaskRecord.question
  scene.questions[i].gt   --> AnswerKeyRecord.reference_answer
  scene.questions[i].lvl  --> TaskRecord.difficulty (1 to 5)
  render(scene)           --> TaskRecord.image_path (saved as PNG)
  validate(scene, img)    --> ValidationReportRecord.checks

Code-based Synthetic QA:
  qa_pair["question"]     --> TaskRecord.question
  qa_pair["answer"]       --> AnswerKeyRecord.reference_answer
  qa_pair["meta"]["op"]   --> TaskRecord.task_type
  render_bar/pie/line     --> TaskRecord.image_path (saved as PNG)
```

---

## 4. Summary Classification

| Repository | Status | Key Justification |
|---|---|---|
| **Repository A — TRACE** | **READY WITH FIXES** | Bitwise deterministic chart/geometry generator with rich evidence contracts; requires scoped module loading to avoid Windows Cairo C-library dependency. |
| **Repository B — GRIP** | **READY WITH FIXES** | Superior 5-level difficulty hierarchy, independent pixel/math validation, and battle-tested evaluation harness; requires Git LFS smudge bypass to avoid 100k image overhead. |
| **Repository C — Code-based Synthetic** | **READY WITH FIXES** | 100% test pass rate, ground-truth QA from tabular data, controlled headless rendering, and modern Next.js 15 UI; requires blocking unsandboxed server code execution. |
