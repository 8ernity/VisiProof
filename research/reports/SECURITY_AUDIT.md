# Security & Sandbox Audit Report

**Project:** Visual Task Factory (Innodata Hackathon Track 2)  
**Document Purpose:** Comprehensive security, sandbox, code-execution risk, and licensing audit of the three evaluated open-source repositories.  
**Author:** Senior Python Engineer & AI/ML Systems Security Architect  
**Date:** 2026-11-17  
**Status:** COMPLETE — RIGOROUS VERIFICATION PERFORMED  

---

## 1. Executive Summary

A thorough source-code inspection and static vulnerability analysis of **TRACE**, **GRIP**, and **Code-based Synthetic Multimodal Data Generation** was conducted to identify security vulnerabilities, malicious package hooks, dynamic code execution patterns, credential exposure risks, and filesystem/network attack surfaces before integrating them into Visual Task Factory.

### Key Audit Findings:
1. **CRITICAL VULNERABILITY in Code-based Synthetic (`src/pipeline.py:107-147`):** Unsandboxed execution of arbitrary LLM-generated Python code via `subprocess.run([sys.executable, tmp_path])`. On Windows, the POSIX `resource.setrlimit` CPU guard is completely unavailable, and the subprocess executes with the full user privileges of the host operating system, presenting a severe Remote Code Execution (RCE) / Host Compromise risk. **This execution path is classified as BLOCKED for host execution.**
2. **Denial-of-Service / Resource Exhaustion in GRIP Repository Checkout:** Over 90,000 benchmark images committed in Git LFS (~GBs) can overwhelm host storage and cause disk-full crashes. Cloning must strictly enforce `GIT_LFS_SKIP_SMUDGE=1`.
3. **Dynamic Library Loading Vulnerability in TRACE (`cairosvg`):** TRACE relies on `cairosvg` which attempts dynamic C-library loading of `libcairo-2.dll` via `ctypes`. On Windows environments lacking Cairo binaries, global registry discovery crashes. Scoped module isolation resolves this.
4. **Data Contamination & Answer Leakage Risk:** Evaluating multimodal LLMs requires physical separation of task prompts from oracle answers to prevent accidental leakage in benchmark datasets.
5. **Permissive Licensing Across All Three Repositories:** All source code is licensed under Apache-2.0 or MIT. Embedded font assets (SIL Open Font License 1.1) and icons (CC0 / CC BY 3.0) are fully compliant with commercial and hackathon use.

---

## 2. Detailed Vulnerability Analysis by Repository

### 2.1 Repository A — TRACE (`trace-tasks`)
- **Upstream SHA:** `5657d0dd154f385ddc4053a89fc89b103af1a097`
- **License:** Apache-2.0

#### Threat Matrix:
| Vector | Evaluation | Risk Level |
|---|---|---|
| Dynamic Code Execution (`eval`/`exec`) | None detected in task generators | **LOW / NONE** |
| Subprocess Calls | None in core generation | **LOW / NONE** |
| Filesystem Access | Reads local bundled fonts/assets | **LOW** |
| Network Egress | 100% offline deterministic execution | **NONE** |
| Native Library Injection | `cairosvg` imports `ctypes.util.find_library('cairo-2')` | **MEDIUM (Windows Crash)** |
| Memory Exhaustion | Global eager task import loads 1,003 modules (>500MB RAM) | **MEDIUM** |

#### In-Depth Findings:
1. **Native C-Library Loading (`libcairo-2.dll`):**
   `trace_tasks/tasks/icons/__init__.py` imports `cairosvg`. If `trace-list` or `list_default_task_ids()` is invoked, python eagerly searches for C-runtime shared libraries. If untrusted DLLs reside in the system search path, DLL hijacking is theoretically possible. Furthermore, on stock Windows machines, it raises an unhandled `OSError`.
   - *Mitigation:* De-register the `icons` and `svg` domains for the Visual Task Factory pipeline, or provide static SVG rasterization via Pillow-only alternatives.
2. **Deterministic Seed PRNG Isolation:**
   TRACE generators use Python's `random.Random(seed)` instances rather than global `random.seed()`. This guarantees that task generation does not interfere with the host process's global entropy or cryptographic RNG.

---

### 2.2 Repository B — GRIP
- **Upstream SHA:** `0681023279aec945228b44077ce20332d38fdded`
- **License:** MIT

#### Threat Matrix:
| Vector | Evaluation | Risk Level |
|---|---|---|
| Dynamic Code Execution | Uses `ast.literal_eval` in `analysis/typed_comparator/` | **LOW / SAFE** |
| Git LFS Storage DoS | 100,562 committed LFS pointers | **HIGH (Disk Exhaustion)** |
| Network Egress | `grip_eval/openrouter.py` initiates outbound HTTPS | **MEDIUM (API Cost/Leakage)** |
| Model Response Parsing | Regex & markdown string manipulation | **LOW** |

#### In-Depth Findings:
1. **Safe Expression Evaluation:**
   Inspection of `research/grip/analysis/typed_comparator/build_reports.py` lines 60 and 170 confirmed that string evaluation is done exclusively using Python's standard library `ast.literal_eval()`, not `eval()`. `ast.literal_eval` safely parses string literals, tuples, numbers, and dicts without executing arbitrary bytecode.
2. **Git LFS Storage Exhaustion (Local DoS):**
   Attempting a full checkout without LFS controls downloaded hundreds of megabytes of binary images, triggering `[Errno 28] No space left on device` on hosts with small root partitions.
   - *Mitigation:* Always clone with `git -c filter.lfs.smudge= -c filter.lfs.required=false clone` and `git lfs install --skip-smudge --local`.
3. **Outbound Multimodal API Calls:**
   `grip_eval/openrouter.py` makes network requests to `https://openrouter.ai/api/v1/chat/completions`. If invoked in batch mode, an unmonitored loop can rapidly exhaust API credits or trigger unexpected billing.
   - *Mitigation:* Enforce strict per-run token limits, request timeouts, and mandatory user confirmation before executing remote benchmark suites.

---

### 2.3 Repository C — Code-based Synthetic Data Generation
- **Upstream SHA:** `174f180175f0063ed0f81cb1690746c437a29fae`
- **License:** MIT

#### Threat Matrix:
| Vector | Evaluation | Risk Level |
|---|---|---|
| Dynamic Code Execution | `src/pipeline.py:run_generated_code` calls `subprocess.run([sys.executable])` | **CRITICAL (RCE Risk)** |
| Platform-Specific Guards | `import resource` fails on Windows; `_cpu_limit` returns `None` | **CRITICAL** |
| Process Isolation | Subprocess inherits full user filesystem & network access | **CRITICAL** |
| Web UI Alternative | `app/components/PythonExecutor.tsx` uses client-side Pyodide WASM | **SAFE** |
| Programmatic QA | `src/qa_templates.py` computes directly from Pandas dataframes | **SAFE** |

#### In-Depth Security Analysis of `src/pipeline.py`:
```python
# Extracted from research/code-based-synthetic/src/pipeline.py:123-136
with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tmp:
    tmp.write(preamble + code)
    tmp_path = tmp.name
try:
    proc = subprocess.run(
        [sys.executable, tmp_path],
        capture_output=True,
        text=True,
        timeout=timeout,
        preexec_fn=_cpu_limit(timeout + 5),
    )
```
1. **Absence of OS Sandboxing:**
   The code writes arbitrary string `code` (received from an LLM prompt response) to a temporary `.py` file and invokes `sys.executable` on it.
   - There is **no filesystem chroot/jail**: The script can read any file readable by the developer/server (e.g., `~/.ssh/id_rsa`, `.env` secrets, system config) and can write or overwrite arbitrary files.
   - There is **no network isolation**: The script can open outbound TCP sockets, exfiltrating local data or downloading secondary payloads.
   - On Windows, `preexec_fn` is invalid, and the `resource` module does not exist. A malicious or looping script can spawn processes, allocate unlimited memory, or crash the machine.
2. **Approved & Safe Alternatives:**
   - **Backend Rendering:** Do **NOT** use `run_generated_code()`. Use the deterministic Matplotlib rendering functions in `src/render.py` (`render_bar`, `render_pie`, `render_line`, `render_scatter`). These invoke hardcoded, parameterized Matplotlib routines with zero dynamic code execution.
   - **Frontend Rendering:** If dynamic user or LLM charting code must be rendered in the browser UI, use `app/components/PythonExecutor.tsx`. This executes the Python script inside **Pyodide (WebAssembly)** directly in the client's browser sandbox, with no access to server filesystem or network sockets.
   - **Backend Container Sandboxing (If LLM code is strictly required):** Must run inside a hardened Docker container:
     ```bash
     docker run --rm --network none --read-only --cap-drop ALL \
       --memory 512m --cpus 1.0 -v /tmp/render:/output:rw \
       python-render-sandbox:latest python /output/script.py
     ```

---

## 3. Data Integrity & Benchmark Contamination Prevention

To ensure visual task benchmarks are scientifically valid and resistant to data leakage:

### 3.1 Physical Schema Separation
The system strictly decouples public task definitions from private oracle answer keys:
```
Pipeline Output
├── tasks.jsonl        <-- PUBLIC: Distributed to evaluated AI models / public benchmarks
├── answer_key.jsonl   <-- RESTRICTED: Kept offline on verification server; never sent to LLMs
├── validation.jsonl   <-- AUDIT: Detailed logs of independent checks and pixel validations
└── images/            <-- Rendered task PNGs (indexed by image_sha256)
```
- **Leakage Prevention:** `tasks.jsonl` contains only `task_id`, `family`, `difficulty`, `seed`, `image_path`, `question`, `answer_type`, and `evidence_refs`. It contains **no** ground-truth answers, **no** bounding box or point annotations, and **no** intermediate reasoning steps.
- **Oracle Integrity:** `answer_key.jsonl` stores `reference_answer`, `scoring_rule`, and `oracle_inputs`.

### 3.2 Cryptographic Provenance Hashing
- Every generated image is verified using its cryptographic **SHA-256** hash (e.g. `944b21e8312a088bfb96dec18c351b4f843a91d70df01259c8e68474c405f6c6`).
- Task metadata schemas are normalized and can be canonically hashed using RFC 8785 canonical JSON to prevent post-generation tampering.

---

## 4. API Key & Credential Management

| Service | Used In | Required For | Security Protocol |
|---|---|---|---|
| **OpenRouter / OpenAI** | GRIP (`grip_eval/openrouter.py`) | Model evaluation | Stored in `.env.local` / system env; NEVER committed to Git; backend proxy only |
| **Cohere API** | Synthetic (`src/pipeline.py`) | Synthetic chart code gen | Optional; bypassed in favor of offline grounded QA |
| **Local File Storage** | All pipelines | Image & metadata caching | Restricted file permissions (0600 for answer keys, 0644 for public tasks) |

### Hardening Rules:
1. No API keys or tokens are ever embedded in client-side bundles (Next.js public envs).
2. All evaluation requests route through FastAPI backend endpoints that validate rate limits and check caller authorization.
3. Automated `.gitignore` patterns strictly exclude all `.env`, `.env.*`, `*credentials*`, and `*secret*` files.

---

## 5. Third-Party Asset & License Audit

| Repository | Declared License | Bundled Third-Party Assets | License Compatibility | Commercial / Hackathon Use |
|---|---|---|---|---|
| **TRACE** | Apache-2.0 | Roboto, Open Sans, Noto Sans fonts (SIL Open Font License 1.1); Icons (CC BY 3.0, CC0) | Compatible | **PERMITTED** |
| **GRIP** | MIT | Geometric math assets, Gauge needle graphics (Pillow raster generation) | Compatible | **PERMITTED** |
| **Code-based Synthetic** | MIT | Next.js, Tailwind CSS, Lucide icons (MIT) | Compatible | **PERMITTED** |

### License Compliance Notes:
- **SIL Open Font License (OFL) 1.1:** Allows bundling, modifying, and redistributing with software provided fonts are not sold individually.
- **Apache 2.0 & MIT:** Both are permissive non-copyleft licenses. Components can be integrated into Visual Task Factory without viral licensing obligations.
- Attribution notices for TRACE, GRIP, and Code-based Synthetic will be preserved in the third-party credits documentation.

---

## 6. Security Audit Verdict & Actionable Directives

### Summary Assessment:
| Repository | Audit Verdict | Condition / Action Required |
|---|---|---|
| **TRACE** | **READY WITH FIXES** | Restrict task loading to `charts` and `geometry` domains to eliminate `cairosvg` dynamic library load crashes on Windows. |
| **GRIP** | **READY WITH FIXES** | Enforce `GIT_LFS_SKIP_SMUDGE=1` on clone; route API calls through backend proxy with budget limits. |
| **Code-based Synthetic** | **READY WITH FIXES (SANDBOXED)** | **BLOCK** `src/pipeline.py:run_generated_code` host subprocess execution. Use `src/render.py` for backend rendering and `PythonExecutor.tsx` (Pyodide WASM) for browser rendering. |

### Concrete Production Directives for Visual Task Factory:
1. **Never execute raw Python scripts generated by external LLMs on the host server.** All visual task generation must follow programmatic, template-driven pipelines (`src/render.py` or TRACE `Task.generate()`).
2. **If dynamic user Python code execution is enabled in the web UI, execute it exclusively in the client's browser via Pyodide WebAssembly (`PythonExecutor.tsx`).**
3. **Strictly enforce dataset separation (`tasks.jsonl` vs `answer_key.jsonl`)** across all export modules.
4. **Enforce cryptographic SHA-256 verification** on all generated task images before storing them in local storage.
