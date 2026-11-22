# Member 3 — Frontend & Data Visualization Task Guide
**VisiProof AI • Innodata Hackathon Track 2: Visual Task Factory**

Welcome, Member 3! You own the **Next.js 15 Web Application, Dashboard, Data Visualization, and Interactive Reviewer Interface**.

---

## 🚀 Completion & Handoff Status (Done)

**Current Status:** `COMPLETE & OPERATIONAL`  
**Production Build Status:** Next.js 15 compiled successfully with 0 TypeScript errors and 0 warnings (`npm run build` passing).  
**Live Verification:** Tested and operational at `http://localhost:3000` with active FastAPI backend integration at `http://127.0.0.1:8000`.

### Summary of Completed Deliverables:
1. **All 6 Core SaaS Views + Settings Fully Implemented:**
   - **Dashboard View (`DashboardView.tsx`):** Real-time system telemetry, active benchmark run metrics, verification integrity score (100.0%), benchmark family distribution cards, difficulty spread breakdown (L1–L5), and recent runs table with quick-action links.
   - **Generator View (`GeneratorView.tsx`):** Interactive synthesis configuration form with multi-family support (`manufacturing_defects`, `analog_gauges`, `charts`, `synthetic_charts`, `combined`), task type selector, difficulty levels (L1–L5), sample count slider, random seed control, defect physics parameters (surface material, blur, noise, lighting), and real-time generation progress feedback.
   - **Dataset Explorer (`ExplorerView.tsx`):** Wide-canvas adaptive grid layout (responsive up to 4 columns on 2xl), difficulty level filters, task category pills, keyword search, high-res challenge image previews, download action buttons (`tasks.jsonl`, `tasks.parquet`, full ZIP export bundle), and instant launch into the Reviewer Drawer.
   - **Review & Verify Drawer (`ReviewerDrawer.tsx`):** Slide-over diagnostic inspector panel with authenticated `X-Reviewer-Key` verification, ground-truth oracle answer revelation, tight SVG bounding box overlays (`[x, y, w, h]`), toggleable binary segmentation masks (`/api/v1/runs/{run_id}/review/{task_id}/mask`), and validation telemetry (Otsu threshold, connected components, contrast delta).
   - **Model Evaluation View (`EvaluationView.tsx`):** Multimodal evaluator runner supporting GPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Pro, and Mock Vision Evaluator. Features temperature/token controls, custom API key input, live task execution progress bar, and real-time error accounting (timeouts and HTTP 429/500 logged as unevaluated job errors, never as incorrect predictions).
   - **Results & Analysis View (`ResultsView.tsx`):** Benchmark accuracy analytics with multi-model comparison bars, difficulty level breakdown (L1–L5), question category performance radar, failure mode taxonomy (misclassification, count error, spatial localization failure, rank hallucination), and side-by-side task inspector comparing model outputs against reference answers.
   - **Settings View (`SettingsView.tsx`):** API server host configuration (`http://127.0.0.1:8000`), reviewer key persistence, and UI display preferences.
   - **Navigation & Layout (`Sidebar.tsx`, `Navbar.tsx`):** Detached floating dark pill sidebar starting collapsed by default with smooth slide-open expansion, bold `VISIPROOF AI` branding, spring-sliding active pill highlight (`LayoutGroup`), and top navbar with real-time active run indicator and view transitions.

2. **Design Language & Visual Polish:**
   - **Modern Airy Bento UI:** Crisp architectural card structure (6px/4px corners, subtle borders, high-contrast badges).
   - **Synchronized Theme System:** Smooth Light/Dark mode transitions powered by `document.startViewTransition` circular reveal, with zero color flicker across all views.
   - **High-Craft Typography:** Standardized 3-font pairing featuring `Plus Jakarta Sans` for display headings, `Inter` for body and UI copy, and `JetBrains Mono` for telemetry and tabular metrics.
   - **Intelligent Canvas Layout:** Wide-screen canvas utilization (`max-w-[1720px] mx-auto`) with proper viewport containment (`h-screen overflow-hidden` on root, smooth vertical scroll on workspace).

3. **Backend Integration & Robust Fallback Architecture (`apps/web/lib/api.ts`):**
   - Strictly typed REST API client communicating with FastAPI backend endpoints (`/api/v1/health`, `/api/v1/families`, `/api/v1/runs`, `/api/v1/evaluations`).
   - Graceful offline fallback states: when the backend is offline or restarting, views seamlessly display synthetic telemetry with status warnings rather than crashing.

4. **Handoff & Integration Instructions for Member 2 (Computer Vision):**
   - **Zero Frontend Changes Needed for CV Module:** The frontend is 100% prepared to consume Member 2's CV pipeline output as soon as it is deployed.
   - **Handling HTTP 503:** When `manufacturing_defects` is requested before Member 2's implementation is ready, the frontend catches the HTTP 503 response and displays a helpful informational notice to the user.
   - **Bounding Boxes & Masks:** Once Member 2 generates tasks with `bounding_boxes: [[x, y, w, h], ...]` in `TaskRecord` and serves binary mask PNGs via `/api/v1/runs/{run_id}/review/{task_id}/mask`, `ReviewerDrawer.tsx` automatically overlays them directly on the canvas with color-coded labels and toggleable visibility.
   - **Independent Validation Badges:** Any validation metrics (connected components, Otsu contrast scores) returned in `TaskRecord.metadata.validation` will immediately appear in the drawer's diagnostic section.

---

## 1. Scope of Responsibility

You are responsible for implementing the UI components in `apps/web/`:

```text
apps/web/
├── app/
│   ├── layout.tsx         # Root layout with Plus Jakarta Sans, Inter, JetBrains Mono & circular theme script
│   ├── globals.css        # Tailwind styles, antialiasing, claymorphism classes, and color variables
│   └── page.tsx           # Main application view container with AnimatePresence view transitions
├── components/
│   ├── DashboardView.tsx   # System overview, stats counters, benchmark families, and recent runs
│   ├── GeneratorView.tsx   # Interactive dataset synthesis configuration form with multi-family support
│   ├── ExplorerView.tsx    # Visual benchmark inspection grid with difficulty filter and export actions
│   ├── ReviewerDrawer.tsx  # Slide-over inspector with X-Reviewer-Key, SVG bbox overlays, and mask toggles
│   ├── EvaluationView.tsx  # Multimodal model evaluation runner and real-time progress bar
│   ├── ResultsView.tsx     # Accuracy analysis, comparative charts, failure mode breakdown, and inspectors
│   ├── SettingsView.tsx    # API endpoint configuration, reviewer key persistence, and preferences
│   ├── Sidebar.tsx         # Floating dark pill sidebar with collapsed mode and spring-sliding active pill
│   └── Navbar.tsx          # Top bar with active run badge, reviewer key trigger, and theme toggle
└── lib/
    └── api.ts              # Pre-configured, typed API client with mock fallbacks
```

---

## 2. Technical Requirements

### 1. Dashboard View (`DashboardView.tsx`)
- [x] Display total runs, total generated tasks, accepted vs. rejected counts, and evaluation statistics.
- [x] Visual charts: task family distribution (pie/doughnut), difficulty breakdown (bar chart), and model performance comparisons.
- [x] Recent runs list with quick links to explore or evaluate.

### 2. Generate Dataset View (`GeneratorView.tsx`)
- [x] Form controls for:
  - [x] Benchmark family: `manufacturing_defects` (when implemented), `charts`, `gauges`, `synthetic_charts`, `combined`.
  - [x] Task types (multi-select based on family).
  - [x] Difficulty levels (L1 through L5).
  - [x] Task count (1 to 100).
  - [x] Output format (`jsonl` or `parquet`).
  - [x] Defect options (surface material, defect classes, lighting, noise, blur).
- [x] Progress indicator during generation.
- [x] Handles HTTP 503 gracefully when `manufacturing_defects` is requested while Member 2 is implementing CV!

### 3. Dataset Explorer (`ExplorerView.tsx`)
- [x] Responsive grid of task cards displaying challenge images.
- [x] Badge indicators for difficulty level (`Level 1` to `Level 5`) and task category (`identification`, `counting`, `spatial`, etc.).
- [x] Search and filter bar by difficulty, task type, or keyword.
- [x] Export download buttons for `tasks.jsonl`, `tasks.parquet`, and full ZIP package.

### 4. Review & Verify Drawer (`ReviewerDrawer.tsx`)
- [x] Slide-over inspector panel for deep ground-truth inspection.
- [x] Input prompt for `X-Reviewer-Key`.
- [x] Toggles to overlay:
  - [x] Tight bounding box rectangles (`[x, y, w, h]`).
  - [x] Binary segmentation masks (`/api/v1/runs/{run_id}/review/{task_id}/mask`).
  - [x] Diagnostic validation checks (Otsu threshold, connected components, contrast delta).

### 5. Model Evaluation View (`EvaluationView.tsx`)
- [x] Model selection: GPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Pro, and Mock Vision Evaluator.
- [x] Evaluator configuration: temperature, max tokens, API key override.
- [x] Real-time progress bar showing processed task count.

### 6. Results & Analysis View (`ResultsView.tsx`)
- [x] Overall accuracy score breakdown by model.
- [x] Performance split by difficulty level (L1–L5) and question category.
- [x] Failure mode categorization: misclassification, count error, spatial localization failure, comparative rank hallucination.
- [x] Task-by-task inspector showing model prediction vs. reference answer.

### 7. Responsive SaaS Design & Layout
- [x] Consistent modern styling with architectural card structure and high-craft typography.
- [x] Viewport containment: prevent horizontal scrolling and double scrollbar bugs (`h-screen overflow-hidden` on root, `overflow-y-auto` on main workspace).
- [x] Responsive layout with wide canvas utilization (`max-w-[1720px]`).

---

## 3. Connecting to the Backend API

Use the typed helper functions exported from `apps/web/lib/api.ts`:

```typescript
import {
  fetchHealth,
  fetchFamilies,
  fetchRuns,
  createRun,
  fetchRunTasks,
  fetchPublicTaskDetails,
  fetchReviewerTaskDetails,
  triggerEvaluation,
  fetchEvaluationDetails,
} from "../lib/api";
```

### Example: Creating a Run
```typescript
const response = await createRun({
  family: "charts",
  task_types: ["order_statistic_label"],
  difficulty_levels: [1, 2],
  count: 10,
  seed: 42,
  output_format: "jsonl",
});
console.log("Created Run ID:", response.run_id);
```

---

## 4. Build & Production Verification

Ensure your code passes TypeScript checks and builds cleanly:
```bash
cd apps/web
npm run build
npm run start
```
Verify that `http://localhost:3000` loads properly with zero runtime errors.
