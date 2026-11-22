# VisiProof AI — Team Development Starter Project
> **Innodata Hackathon — Track 2: Visual Task Factory**
> Modular Team Starter Architecture for 3-Member Collaborative Engineering

VisiProof AI is an end-to-end benchmark factory and evaluation platform for synthetic visual intelligence in manufacturing quality inspection and visual reasoning.

To support parallel hackathon collaboration across our three team members, the repository is partitioned into clear ownership domains:
- **Member 1 (Core Platform & AI Evaluation):** Preserved & Operational backend, SQLite database, run orchestration, dataset exports, and multimodal model evaluators.
- **Member 2 (Computer Vision & Benchmark Engineering):** Pending implementation for procedural defect synthesis, surfaces, 5-level questions, and independent validation.
- **Member 3 (Frontend & Data Visualization):** Complete & Operational (All 6 SaaS views, Reviewer Drawer, Theme System & Charts — Next.js 15 build passing).

---

## 👥 Team Ownership & Technical Responsibilities

| Role | Member | Responsibilities | Status in Starter Codebase |
| :--- | :--- | :--- | :--- |
| **Member 1** | **Core Platform & Evaluation** | FastAPI backend, SQLite storage, run orchestrator, dataset exports, security, evaluation pipeline | **Fully Preserved & Operational** (All 62 core tests passing) |
| **Member 2** | **Computer Vision & Benchmarks** | Defect generation (5 classes), surface physics, annotations, questions (L1–L5), independent validation | **Interface Placeholders** (Raises HTTP 503 until implemented) |
| **Member 3** | **Frontend & UI Visualization** | Next.js 15 UI, Dashboard, Generator form, Dataset Explorer, Reviewer drawer, Results analysis | **Complete & Operational** (All 6 SaaS views, Reviewer Drawer, Theme System & Charts — Next.js 15 build passing) |

For complete task breakdowns, see:
- 📖 [docs/team/TEAM_OWNERSHIP.md](file:///D:/Projects/PROBE/docs/team/TEAM_OWNERSHIP.md)
- 🛠️ [docs/team/MEMBER_2_CV_TASKS.md](file:///D:/Projects/PROBE/docs/team/MEMBER_2_CV_TASKS.md)
- 🎨 [docs/team/MEMBER_3_FRONTEND_TASKS.md](file:///D:/Projects/PROBE/docs/team/MEMBER_3_FRONTEND_TASKS.md)
- 📐 [docs/team/INTEGRATION_CONTRACTS.md](file:///D:/Projects/PROBE/docs/team/INTEGRATION_CONTRACTS.md)

---

## 1. Quick Start

### Starting Backend & Frontend Services
Launch the unified start script:
```bash
start.bat
```
This automatically initializes:
- **FastAPI Backend Server:** [http://127.0.0.1:8000](http://127.0.0.1:8000) (Swagger Docs at `/docs`)
- **Next.js Web Starter:** [http://localhost:3000](http://localhost:3000)

### Running Automated Tests
```bash
# Run core platform passing tests (62 passed, 17 pending CV implementation)
.venv\Scripts\python.exe -m pytest tests/ -v
```

---

## 1. Mission & High-Stakes Application Domain

### Application Scenario
Mission-critical industrial equipment, medical telemetry, and process automation:
- **Analog Gauges & Dials:** High-pressure boilers, autoclave indicators, turbine speedometers, and hospital gas monitors.
- **Scientific & Diagnostic Dashboards:** Ordered statistical bar charts, multi-series performance curves, and epidemiological metric summaries.

### The Cost of Visual AI Mistakes
Frontier multimodal models frequently hallucinate or misread visual dials and axes:
1. **False Negative on Danger Zones:** A vision model evaluating an analog gauge incorrectly answers that the needle is safe when pressure has exceeded the critical red-line threshold (e.g. 190 psi on a 160 psi threshold), leading to boiler explosion or equipment destruction.
2. **Scale & Interpolation Errors:** Confusing minor ticks or reading values on non-linear sweeps leads to 10× dosage errors or mechanical overspeed.
3. **Inability to Hypothesize (Extrapolative Reasoning):** Failing Level 5 counterfactual questions (+25% scale increase projection) means an AI supervisor cannot anticipate threshold breaches before an operator commits a dangerous action.

---

## 2. Integrated Upstream Repositories

VisiProof AI combines the best features of three pinned open-source repositories behind canonical, normalized Pydantic v2 data contracts:

| Component | Pinned Commit | Upstream License | Capabilities Integrated |
|---|---|---|---|
| **AutoDefect-CV** | `98c5d6d` | MIT | Surface defect taxonomy (scratches, cracks, pitting/porosity, stains, and defect-free control substrates). |
| **IndustrialDefectLib** | `f2111a5` | Academic Research | Industrial texture blending, structural anomaly synthesis, controlled local contrast & illumination variation. |
| **MMAD** | `49db95b` | MIT | Multi-modal anomaly evaluation, fine-grained inspection questions, strict failure mode diagnosis. |

---

## 3. Mandatory Security Safeguards Enforced

1. **Strict Anti-Leakage Separation:**
   - Public task manifests (`tasks.jsonl`) contain only image paths, questions, and metadata.
   - Privileged oracle keys (`answer_key.jsonl`) are held strictly in restricted server storage and are **NEVER** sent to evaluated models.
2. **Blocked Host Subprocess Execution:**
   - Unsandboxed execution of arbitrary LLM-generated Python (such as `src/pipeline.py:run_generated_code()`) is completely disabled. Only static, allowlisted Matplotlib and Pillow templates run.
3. **Server-Side Credential Isolation:**
   - Model API keys are handled server-side in memory and never exposed to Next.js browser bundles or stored in disk logs.
4. **Path-Traversal & Zip-Slip Protection:**
   - Image lookups and dataset exports strictly validate that target paths resolve within approved run directories.
5. **Accurate Error Accounting:**
   - If a model API call times out or encounters HTTP 429/500, it is recorded as a **job error / unevaluated**, NEVER as an incorrect prediction.

---

## 4. Repository Layout

```text
PROBE/
├── apps/
│   └── web/                   # Next.js 15 UI (React 19, TypeScript, Tailwind CSS, Framer Motion)
│       ├── app/               # App Router pages and layout (Light/Dark circular reveal, 3-font typography)
│       ├── components/        # DashboardView, GeneratorView, ExplorerView, ReviewerDrawer, EvaluationView, ResultsView, SettingsView, Sidebar, Navbar
│       └── lib/               # Typed API client (FastAPI integration with graceful fallback handling)
├── services/
│   └── api/                   # FastAPI backend service
│       ├── routers/           # health, families, runs, evaluations
│       ├── config.py          # Environment settings
│       └── main.py            # FastAPI entry point & CORS
├── packages/
│   └── benchmark/             # Core benchmark engine
│       ├── schemas.py         # Pydantic v2 canonical schemas (DATA_SCHEMA.md)
│       ├── adapters/          # TraceTaskAdapter, GripTaskAdapter, GripValidationAdapter, SyntheticGroundedAdapter
│       ├── storage.py         # SQLite persistence & filesystem manager
│       ├── exporter.py        # Split JSONL, manifest, and ZIP exporter
│       ├── evaluator.py       # MultimodalEvaluator (Mock & OpenRouter)
│       └── orchestrator.py    # Batch generation orchestrator
├── tests/                     # 28 passing pytest unit, contract, and negative tests
├── data/                      # Local SQLite database (benchmark.db) & generated runs
├── docs/                      # Primary specification documents
├── .env.example               # Environment template
└── README.md
```

---

## 5. Quickstart & Local Setup

### One-Click Launch (Windows)
Double click `start.bat` or run:
```cmd
start.bat
```
This automatically verifies dependencies, starts the FastAPI backend on port 8000, boots the Next.js web interface on port 3000, and opens your browser.

### Manual Setup

#### Prerequisites
- Python 3.11+
- Node.js v20+ and npm

#### 1. Backend Setup
```bash
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies (requirements.txt contains all core dependencies)
pip install -r requirements.txt

# Start FastAPI server (runs on port 8000)
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload
```
Interactive API documentation is accessible at `http://127.0.0.1:8000/docs`.

#### 2. Frontend Setup
```bash
cd apps/web

# Install dependencies
npm install

# Start production or development server (runs on port 3000)
npm run dev
# or for production:
npm run build && npm run start
```
Open `http://localhost:3000` in your browser.

---

## 6. Test Suite & Verification Results

Run the full Python test suite with pytest:
```bash
& ".\.venv\Scripts\pytest.exe" tests/ -v
```

### Verified Test Summary (46/46 Passed, 100% Pass Rate)
- `tests/test_schemas.py`: Schema validation, boundary limits, anti-leakage invariants, public validation record sanitization (`to_public_safe()`).
- `tests/test_trace_adapter.py`: Single-series order statistic generation, seed 42 determinism, bitwise SHA-256 match, task type filtering (`order_statistic_label`, `maximum_label`, `minimum_label`, `order_statistic_value`), and bar-count difficulty scaling (5–22 bars).
- `tests/test_grip_adapter.py`: Analog gauge generation covering 5 difficulty levels (L1–L5), seed reproducibility.
- `tests/test_grip_validator.py`: Independent raster pixel needle verification & rational geometry recomputation; negative tests for corrupted answers, wrong needle positions, blank renders, corrupted scale values, and missing images.
- `tests/test_synthetic_adapter.py`: Static chart rendering, task type filtering (`maximum_category`, `minimum_category`, `threshold_count`, `category_difference`), and grounded pandas question-answer generation.
- `tests/test_storage_export.py`: SQLite persistence, split JSONL files, Apache Parquet export (`pyarrow`), public ZIP anti-leakage, and Zip-Slip path traversal rejection.
- `tests/test_evaluator.py`: Strict answer-type-aware scoring engine; regression tests preventing false positives (`safe` vs `not safe`, `10` vs `100`, `yes` vs `not yes`, `125` vs `12.5`, `upper half` vs `lower half`, missing compound components, negations in explanation), and missing-data accuracy handling (`accuracy=None` on 0 responses).
- `tests/test_api_endpoints.py`: End-to-end FastAPI endpoint integration (runs, pagination, authorized reviewer view, exports, evaluations).
- `tests/test_security_negative.py`: Server-side reviewer authorization enforcement (401 unauthenticated, 403 invalid key), unauthorized answer key export blocks (403), path traversal attack blocks, oversized batch rejections, and arbitrary code execution prevention.

Frontend verification:
```bash
cd apps/web
npm run build
# Result: Compiled successfully in Next.js 15, static pages generated without type errors.
```

---

## 7. API Reference (Base `/api/v1`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Server liveness and supported family capabilities |
| `GET` | `/api/v1/families` | Metadata for Gauges, Bar Charts, Grounded Charts, and Manufacturing Defect suite |
| `POST` | `/api/v1/runs` | Generate bounded visual reasoning benchmark dataset (`GenerationSpec`) |
| `GET` | `/api/v1/runs` | List all historical benchmark runs |
| `GET` | `/api/v1/runs/{id}` | Run metadata summary, task counts, and artifact paths |
| `GET` | `/api/v1/runs/{id}/tasks` | Paginated public task records (model-facing, NO answer keys) |
| `GET` | `/api/v1/runs/{id}/tasks/{task_id}` | Authorized reviewer view with validation report & reference answer |
| `GET` | `/api/v1/runs/{id}/images/{task_id}` | Stream PNG visual artifact (path-traversal protected) |
| `GET` | `/api/v1/runs/{id}/export` | Download verified dataset ZIP bundle (`tasks.jsonl`, `manifest.json`, `images/`) |
| `POST` | `/api/v1/runs/{id}/evaluations` | Launch vision model evaluation job (Mock or OpenRouter frontier models) |
| `GET` | `/api/v1/evaluations/{id}` | Complete evaluation metrics, accuracy, difficulty breakdowns, and failure records |
| `GET` | `/api/v1/runs/{id}/evaluations` | List all evaluations conducted for a specific benchmark run |

---

## 8. License & Attribution

- **AutoDefect-CV:** Licensed under [MIT License](https://github.com/autodefec-cv/autodefec-cv).
- **IndustrialDefectLib:** Licensed for Academic Research.
- **MMAD:** Licensed under [MIT License](https://github.com/mmad-benchmark/MMAD).
- **VisiProof AI Core:** Licensed under Apache-2.0.
