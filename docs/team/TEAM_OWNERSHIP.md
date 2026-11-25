# VisiProof AI — Team Ownership & Modular Architecture
**Innodata Hackathon Track 2: Visual Task Factory**

This document establishes the official ownership boundaries, development responsibilities, source-tree partitions, and change coordination protocols for our 3-member hackathon team.

---

## 1. Team Ownership Matrix

| Role | Team Member | Primary Responsibility | Owned Directories & Files | Preserved vs. Pending Status |
| :--- | :--- | :--- | :--- | :--- |
| **Member 1** | **Core Platform & AI Evaluation** | FastAPI backend, auth, SQLite database, run orchestration, dataset exporters, model evaluators, security | `services/api/`<br>`packages/benchmark/orchestrator.py`<br>`packages/benchmark/evaluator.py`<br>`packages/benchmark/storage.py`<br>`packages/benchmark/exporter.py`<br>`packages/benchmark/schemas.py`<br>`packages/benchmark/defects/annotations.py` | **PRESERVED & OPERATIONAL** |
| **Member 2** | **Computer Vision & Benchmark Engineering** | Procedural defect generation, surface textures, segmentation masks, bounding boxes, question generation, difficulty levels (L1–L5), independent validation | `packages/benchmark/defects/generation.py`<br>`packages/benchmark/defects/surfaces.py`<br>`packages/benchmark/defects/questions.py`<br>`packages/benchmark/defects/validation.py`<br>`packages/benchmark/adapters/autodefect_adapter.py`<br>`packages/benchmark/adapters/industrialdefect_adapter.py`<br>`tests/test_defect_benchmark.py` | **IMPLEMENTED / VERIFIED**; see [report](../../FINAL_VERIFICATION_REPORT.md) |
| **Member 3** | **Frontend & Data Visualization** | Next.js 15 UI, Dashboard, Generator form, Dataset Explorer, Reviewer Drawer with mask overlays, Model Evaluation view, Results analysis | `apps/web/app/page.tsx`<br>`apps/web/components/*`<br>`apps/web/app/globals.css` | **COMPLETED & OPERATIONAL** (All 6 views, Reviewer Drawer, Theme Engine, Next.js 15 build passing) |

---

## 2. Shared Components & Coordination Protocols

### 2.1 Sacred Shared Contracts (Coordination Required Before Modification)
The following files define the physical contracts binding the three team members. **Any modification requires team consensus**:
1. `packages/benchmark/schemas.py`: Pydantic data models for `TaskRecord`, `AnswerKeyRecord`, `GenerationSpec`, `ValidationReportRecord`, `RunManifest`.
2. `packages/benchmark/defects/annotations.py`: In-memory contracts `DefectInstance` and `DefectScene`.
3. `apps/web/lib/api.ts`: Frontend TypeScript interfaces matching backend REST endpoints.
4. `services/api/routers/`: HTTP route endpoints and error status definitions.

### 2.2 Branching & Git Strategy
- `main`: Protected complete original application baseline.
- `chore/team-starter-split`: Active collaborative branch containing the modular starter codebase.
- Feature branches:
  - `feat/member-2-computer-vision`: Member 2's CV algorithms and validation tests.
  - `feat/member-3-frontend-ui`: Member 3's Next.js components and responsive dashboards.

---

## 3. Communication & Interface Rules

1. **Member 1 Guarantees:**
   - The FastAPI backend at `http://127.0.0.1:8000` remains active, stable, and backward-compatible.
   - Calling `/api/v1/runs` with `family: "manufacturing_defects"` generates validated native manufacturing tasks. Renderer unavailability still returns HTTP `503 Service Unavailable`, covered by an injected failure test.
   - Non-CV benchmark families (`charts`, `gauges`, `synthetic_charts`, `combined`) remain fully functional for testing end-to-end evaluation, database persistence, and export bundling.

2. **Member 2 Guarantees:**
   - Implements the exact signatures in `packages/benchmark/defects/` without modifying function arguments or return types expected by `orchestrator.py`.
   - Never leaks ground-truth answers or instance masks into public `TaskRecord` dictionaries.
   - Implements independent validation using OpenCV and connected-component analysis that independently audits scenes without trusting generator metadata.

3. **Member 3 Guarantees:**
   - Builds UI components inside `apps/web/components/` consuming the typed API client `apps/web/lib/api.ts`.
   - Ensures `npm run build` completes with 0 TypeScript or linting errors.
   - Implements the agreed 4-way volumetric claymorphism design language without breaking viewport containment.
