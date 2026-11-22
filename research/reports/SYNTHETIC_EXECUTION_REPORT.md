# Code-Based Synthetic Multimodal Data Generation Report

**Repository:** Code-based Synthetic Multimodal Data Generation (`cohere-expedition-chartgen`)  
**Upstream URL:** https://github.com/dantelok/Code-based-Synthetic-Multimodal-Data-Generation  
**Evaluated Commit SHA:** `174f180175f0063ed0f81cb1690746c437a29fae`  
**License:** MIT License (Copyright 2025 Avneet Kaur, Dante Lok, Reuben Chagas Fernandes)  
**Evaluation Date:** 2026-11-17  
**Platform:** Windows 11 AMD64, Python 3.11.9, Node.js v26.12.1  

---

## 1. Repository Overview & Stack

This repository provides an automated data factory for generating synthetic chart images and ground-truth question-answer pairs from tabular datasets, paired with a Next.js interactive web interface.

### Tech Stack & Dependencies
- **Python Backend:**
  - `pandas>=2.0,<3`, `numpy>=1.26,<3`
  - `matplotlib>=3.8,<4`, `seaborn>=0.13,<0.14`
  - `cohere>=5.13,<6`, `python-dotenv>=1.0,<2`, `tabulate>=0.9`
  - `pytest>=8,<9`, `ruff>=0.6`
- **Frontend Application:**
  - Next.js 15.3.1 (App Router, Turbopack)
  - React 19.0.0, TypeScript 5, Tailwind CSS v4
  - Radix UI primitives, Lucide React, JSZip, PapaParse
  - **Pyodide (`pyodide: ^0.27.5`)** for client-side Python execution in browser WebAssembly.

---

## 2. Test Execution Verification

All unit and integration tests were executed in `research/venv_synthetic`:
```powershell
research\venv_synthetic\Scripts\pytest.exe tests/ -v
```
- **Exit Code:** 0 (ALL PASSED)
- **Result:** **47 passed in 26.36s (100% pass rate)**.
- **Coverage Breakdown:**
  - `test_build.py` (3 tests): Aligned dataset export, column filtering, missing source handling.
  - `test_evaluation.py` (7 tests): VLM scoring logic, plot call syntax verification, question count validation.
  - `test_metrics.py` (7 tests): AST extraction of function calls, numeric tolerance parsing, chart correctness.
  - `test_pipeline.py` (11 tests): Canonical chart key resolution, slugification, timeout handling, Agg preamble injection.
  - `test_qa_templates.py` (6 tests): Ground-truth aggregation determinism, float formatting, operation exclusion.
  - `test_render.py` (4 tests): Headless rendering of bar, pie, line, and scatter charts.
  - `test_utils.py` (9 tests): Markdown code fence stripping, JSON extraction from prose.

---

## 3. Grounded QA & Rendering Execution

### A. Offline Grounded QA Generation
We executed the pipeline command on bundled tabular data without requiring any external LLM API keys:
```powershell
python main.py qa --csv data/covid-19-dataset/country_wise_latest.csv --qa-method grounded --output-size 4 --seed 42
```
- **Exit Status:** 0 (SUCCESS)
- **Output:** Generated 4 verifiable question-answer pairs saved to `generated/qa_pairs.json`:
  1. *Q:* "Does WHO Region 'Africa' have a higher total 1 week change than 'Americas'?" -> *A:* "No" (`meta: {"op": "compare"}`)
  2. *Q:* "Does WHO Region 'Africa' have a higher total New cases than 'Americas'?" -> *A:* "No" (`meta: {"op": "compare"}`)
  3. *Q:* "Which WHO Region has the highest total New recovered?" -> *A:* "Americas" (`meta: {"op": "argmax"}`)
  4. *Q:* "Which WHO Region has the lowest total Recovered?" -> *A:* "Western Pacific" (`meta: {"op": "argmin"}`)
- **Finding:** Questions and answers are strictly grounded in exact mathematical aggregations of the source data, ensuring truth-by-construction.

### B. Controlled Headless Chart Rendering (`src/render.py`)
We executed controlled chart rendering (`research/test_synthetic_render.py`):
- Rendered exact grouped COVID data into a clean bar chart using `render_bar`.
- **Output:** `research/synthetic_test_bar.png` (`25,509` bytes, 800x500 high-DPI raster).
- **Finding:** Clean, deterministic Matplotlib rendering that avoids arbitrary code execution entirely.

---

## 4. Security Audit & Host Code-Execution Finding

### Critical Security Vulnerability in `src/pipeline.py`
Inspection of `src/pipeline.py` revealed how LLM-written plotting scripts are handled:
```python
def run_generated_code(code: str, batch_size: int, timeout: int = 60) -> None:
    # ...
    proc = subprocess.run(
        [sys.executable, tmp_path],
        capture_output=True,
        text=True,
        timeout=timeout,
        preexec_fn=_cpu_limit(timeout + 5),
    )
```
1. **Windows Platform Incompatibility:** `_cpu_limit` relies on `import resource`, which is Unix-only. On Windows, `_cpu_limit` returns `None`.
2. **Unsandboxed Host Execution:** On Windows (and uncontained host environments), this executes arbitrary LLM-generated Python scripts directly with the privileges of the active host user, unrestricted filesystem access, and open network capabilities.
3. **Mandatory Security Rule:** As mandated by the Master Prompt and `SECURITY.md`, **this unsandboxed host subprocess execution path is marked BLOCKED**.
4. **Sanctioned Controlled Route:**
   - In the backend: Use `src/render.py` (`render_bar`, `render_pie`, `render_line`, `render_scatter`), which executes pre-defined parameter-driven plotting functions rather than dynamic code strings.
   - In the frontend: Use `components/PythonExecutor.tsx`, which executes Python code in a **client-side WebAssembly sandbox (Pyodide)** inside the browser, isolated from host OS primitives.

---

## 5. Next.js Implementation Evaluation

The Next.js 15.3.1 frontend (`app/`, `components/`) was evaluated:
- **Design System:** Uses Tailwind CSS v4, Radix UI dialogs/selects/sliders, Lucide icons.
- **Client-Side WASM Execution:** `PythonExecutor.tsx` dynamically loads Pyodide v0.24.1, loads packages (`matplotlib`, `numpy`, `pandas`), injects tabular data into the WASM runtime, executes plotting code, and returns base64 PNG data without hitting backend server endpoints.
- **Dataset Export:** `build_hf_dataset.py` formats datasets into standard Hugging Face datasets with image and text features.

---

## 6. Status Classification

**Classification:** **READY WITH FIXES**

- **Why:** The grounded QA generation (`src/qa_templates.py`), headless rendering (`src/render.py`), full test suite (47/47 passing), and Next.js / Pyodide frontend components are high quality and directly reusable.
- **Fixes Required:**
  1. Completely disable or remove `pipeline.py:run_generated_code()` on the server to prevent unsandboxed code execution.
  2. Standardize on the controlled `render.py` path for all server-side chart generation.
