# Integration Feasibility & Architecture Guide

**Project:** Visual Task Factory (Innodata Hackathon Track 2)  
**Document Purpose:** Practical blueprint detailing reusable modules, necessary adapters, resolved blockers, and the recommended integration sequence.  
**Author:** AI/ML Systems Architect & Integration Specialist  
**Date:** 2026-11-17  

---

## 1. Executive Summary

All three repositories—**TRACE**, **GRIP**, and **Code-based Synthetic Multimodal Data Generation**—possess high-value, complementary capabilities that directly satisfy the requirements of Track 2 (Visual Task Factory). None of the three should be imported or merged wholesale. Instead, their strongest individual components can be cleanly extracted and integrated behind our unified application contracts (`SceneGenerator`, `Renderer`, `QuestionOracle`, `Validator`, `Exporter`, `ModelAdapter`).

---

## 2. Exact Modules to Reuse

### From Repository A — TRACE
1. **`trace_tasks.tasks.charts.single_series.*`:**
   - Deterministic bar, line, and dot-plot generation.
   - Provides exact label ordering, interval value counting, turning points, and order statistics.
2. **`trace_tasks.tasks.base.TaskOutput`:**
   - Gold-standard contract separating prompt, `answer_gt`, `annotation_gt`, `image`, and `trace_payload`.
3. **`trace_tasks.tasks.shared.font_assets` & `marker_legibility`:**
   - Bundled SIL Open Font License fonts (Roboto, Open Sans) for reproducible text rendering across platforms.
4. **`trace_tasks.core.strict_repro`:**
   - Cryptographic payload hashing (`rfc8785` canonical JSON + `blake3` / `sha256`) for bitwise verification.

### From Repository B — GRIP
1. **`UNIFIED_5_LEVEL_GENERATION_TEMPLATE.md`:**
   - The 5-level difficulty progression (L1: Description, L2: Relational, L3: Comparative, L4: Compound, L5: Counterfactual).
2. **`Dataset/gauge_reading_dataset_3000/validate_gauge_dataset.py`:**
   - True independent validation: raster needle tip and color detection via Pillow (`ImageChops`), angle delta tolerance (`<= 2.0°`), and exact `Fraction` recomputation.
3. **`grip_eval/parsing.py`:**
   - Response cleaning, code fence stripping, markdown table extraction, and semantic alias normalization.
4. **`grip_eval/metrics.py`:**
   - 10,000-iteration bootstrap confidence intervals and majority-class baseline scoring (`(acc - baseline) / (1 - baseline)`).
5. **`grip_eval/openrouter.py`:**
   - Asynchronous OpenAI-compatible multimodal client with base64 data-URI image support, per-call latency tracking, and cost calculation in USD.

### From Repository C — Code-based Synthetic
1. **`src/qa_templates.py` (`generate_grounded_qa`):**
   - Pure programmatic QA generation computed from pandas slices (count, sum, min, max, argmin, argmax, compare). Correct-by-construction.
2. **`src/render.py` (`render_bar`, `render_pie`, `render_line`, `render_scatter`):**
   - Controlled Matplotlib headless renderers with clean styling and high DPI.
3. **`apps/web/` (derived from Next.js implementation):**
   - Modern Next.js 15.3 + React 19 UI shell, Tailwind CSS v4 design tokens, Radix UI dialogs, and Lucide icons.
4. **`app/components/PythonExecutor.tsx`:**
   - Client-side Pyodide WebAssembly executor for safe browser-side execution without server host risk.

---

## 3. Adapters Required

```
+------------------------------------------------------------------------------------+
|                                VISUAL TASK FACTORY                                 |
+------------------------------------------------------------------------------------+
|                               Next.js 15 Web Client                                |
+-----------------------------------------+------------------------------------------+
                                          | HTTP REST
+-----------------------------------------v------------------------------------------+
|                               FastAPI Application                                  |
+------------------------------------------------------------------------------------+
|                              Canonical Pydantic Core                               |
|        TaskRecord  |  AnswerKeyRecord  |  ValidationReportRecord  |  RunManifest   |
+-----------------------------------+------------------------------------------------+
                                    |
            +-----------------------+-----------------------+
            |                       |                       |
+-----------v-----------+ +---------v-----------+ +---------v-----------+
|     TRACE Adapter     | |     GRIP Adapter    | |   Synthetic Adapter |
+-----------------------+ +---------------------+ +---------------------+
| - Lazy task loader    | | - Gauge scene gen   | | - Data slice sampler|
| - Scoped charts/geom  | | - 5-level generator | | - Controlled render |
| - Point/BBox extract  | | - Pixel validator   | | - Grounded QA logic |
| - Bitwise seed engine | | - Math recomputation| | - Exporter wrapper  |
+-----------------------+ +---------------------+ +---------------------+
```

### 1. `TraceTaskAdapter`
- **Purpose:** Connects `create_task(task_id)` to the canonical `SceneGenerator` and `QuestionOracle` interfaces.
- **Key Responsibilities:**
  - Invokes `ensure_task_registered(task_id)` directly, completely avoiding global `trace-list` auto-loading.
  - Converts `output.prompt` into `TaskRecord.question`.
  - Converts `output.annotation_gt.value` into `TaskRecord.evidence_refs` with validated bounds.
  - Converts `output.answer_gt.value` into `AnswerKeyRecord.reference_answer`.

### 2. `GripGaugeAdapter`
- **Purpose:** Wraps `make_scene()` and `validate_gauge_dataset.py` behind canonical contracts.
- **Key Responsibilities:**
  - Maps 5 generated questions per image to ordered difficulty levels 1 through 5.
  - Runs `rendered_needle_issues()` and `expected_answer()` to generate atomic `ValidationCheck` entries.
  - Emits `validation_status="accepted"` only when both pixel checks and mathematical recomputations succeed.

### 3. `SyntheticChartAdapter`
- **Purpose:** Bridges tabular data slices and Matplotlib chart rendering with `generate_grounded_qa()`.
- **Key Responsibilities:**
  - Takes a tabular dataset (e.g. COVID, Retail, Energy), aggregates a deterministic slice.
  - Calls `render_bar()` / `render_line()` to output PNG.
  - Calls `generate_grounded_qa()` to compute reference answers with exact formulas.

### 4. `EvaluationAdapter`
- **Purpose:** Bridges `grip_eval/openrouter.py` and `grip_eval/parsing.py` into our evaluation runner.
- **Key Responsibilities:**
  - Strictly adheres to the **Independence Invariant**: Passes ONLY `image_path` and `question` to the evaluated model.
  - Records latency, token count, and cost.
  - Parses model response and compares against `AnswerKeyRecord.reference_answer` using typed equivalence rules.

---

## 4. Key Blockers & Proven Workarounds

| Identified Blocker | Impact | Validated Workaround |
|---|---|---|
| **TRACE Cairo C-Library Missing on Windows** | Importing `trace_tasks.tasks.icons...` raises `OSError: no library called "cairo-2" was found`. | Use **scoped task loading** (`create_task()`). The `charts` and `geometry` domains do not require Cairo. For icon tasks, package inside a Linux Docker container. |
| **TRACE Autoload RAM Exhaustion** | Calling `trace-list` eagerly loads 1,003 modules and precomputes case pools, consuming >500 MB RAM and causing `MemoryError` under Windows commit limits. | Do NOT call `ensure_all_tasks_registered()`. Discover tasks via filesystem directory parsing and instantiate on demand via `register_task_module()`. |
| **GRIP 100k File LFS Overhead** | Unconstrained clone downloads 100,000+ benchmark images, causing disk exhaustion (`[Errno 28]`) and NTFS locking. | Clone with `$env:GIT_LFS_SKIP_SMUDGE="1"` and configure sparse-checkout excluding `**/images/*`. Generators and validators run 100% independently of pre-existing images. |
| **Repo C Unsandboxed Host Execution** | `pipeline.py:run_generated_code()` uses `subprocess.run` with no resource limits on Windows, executing untrusted code on the host. | **Marked BLOCKED**. Replace server execution with static `src/render.py` functions. For dynamic rendering, use browser-side Pyodide WASM. |
| **Ground-Truth Data Leakage** | Multimodal model seeing reference answers or scene parameters invalidates evaluation credibility. | Physically separate `tasks.jsonl` (public) and `answer_key.jsonl` (restricted). The evaluation adapter reads only from `tasks.jsonl` and images. |

---

## 5. Safest & Simplest Integration Sequence

1. **Step 1: Core Contracts & Storage (Done in POC)**
   - Lock Pydantic v2 schemas (`TaskRecord`, `AnswerKeyRecord`, `ValidationReportRecord`, `RunManifest`).
   - Standardize run-based filesystem storage (`runs/{run_id}/images/*.png`, `tasks.jsonl`, `answer_key.jsonl`, `validation.jsonl`).
2. **Step 2: Generator & Validator Adapters (Validated in POC)**
   - Integrate `TraceTaskAdapter` for single-series charts (ranking, order statistics, intervals).
   - Integrate `GripGaugeAdapter` for 5-level analog gauge instruments.
   - Integrate `SyntheticChartAdapter` for tabular aggregation charts.
3. **Step 3: Independent Validation Engine**
   - Standardize multi-stage validation: resolution check -> element visibility -> pixel/geometry check -> independent arithmetic recomputation.
4. **Step 4: Exporter Service**
   - Exporter emits standard split datasets (tasks + separated answer key + validation audit report + images).
5. **Step 5: Model Evaluation Service**
   - Wire `grip_eval/openrouter.py` and `parsing.py` into a background worker.
   - Run mock-model evaluations before connecting live API keys.
6. **Step 6: FastAPI Endpoints & Next.js UI**
   - Expose generation, inspection, validation report, and evaluation endpoints.
   - Wire into the Next.js frontend UI shell.
