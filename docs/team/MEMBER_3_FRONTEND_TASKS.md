# Member 3 — Frontend & Data Visualization Task Guide
**VisiProof AI • Innodata Hackathon Track 2: Visual Task Factory**

Welcome, Member 3! You own the **Next.js 15 Web Application, Dashboard, Data Visualization, and Interactive Reviewer Interface**.

This document defines your technical scope, component architecture, API integration contracts, and styling conventions.

---

## 1. Scope of Responsibility

You are responsible for implementing the UI components in `apps/web/`:

```text
apps/web/
├── app/
│   ├── layout.tsx         # Root layout with font imports and metadata (Preserved)
│   ├── globals.css        # Tailwind and claymorphism styles (Preserved)
│   └── page.tsx           # Main application view container
├── components/
│   ├── DashboardView.tsx   # System overview, stats counters, activity charts
│   ├── GeneratorView.tsx   # Interactive dataset synthesis configuration form
│   ├── ExplorerView.tsx    # Visual benchmark inspection grid with difficulty filter
│   ├── ReviewerDrawer.tsx  # Slide-over inspector with toggleable mask overlays
│   ├── EvaluationView.tsx  # Multimodal model evaluation runner and progress bar
│   ├── ResultsView.tsx     # Accuracy analysis, comparative charts, failure modes
│   ├── Sidebar.tsx         # Fixed navigation sidebar with branding illustration
│   └── Navbar.tsx          # Top bar with run selector and reviewer key prompt
└── lib/
    └── api.ts              # Pre-configured, typed API client (Preserved)
```

---

## 2. Technical Requirements

### 1. Dashboard View (`DashboardView.tsx`)
- Display total runs, total generated tasks, accepted vs. rejected counts, and evaluation statistics.
- Visual charts: task family distribution (pie/doughnut), difficulty breakdown (bar chart), and model performance comparisons.
- Recent runs list with quick links to explore or evaluate.

### 2. Generate Dataset View (`GeneratorView.tsx`)
- Form controls for:
  - Benchmark family: `manufacturing_defects` (when implemented), `charts`, `gauges`, `synthetic_charts`, `combined`.
  - Task types (multi-select based on family).
  - Difficulty levels (L1 through L5).
  - Task count (1 to 100).
  - Output format (`jsonl` or `parquet`).
  - Defect options (surface material, defect classes, lighting, noise, blur).
- Progress indicator during generation.
- Handles HTTP 503 gracefully when `manufacturing_defects` is requested while Member 2 is implementing CV!

### 3. Dataset Explorer (`ExplorerView.tsx`)
- Responsive grid of task cards displaying challenge images.
- Badge indicators for difficulty level (`Level 1` to `Level 5`) and task category (`identification`, `counting`, `spatial`, etc.).
- Search and filter bar by difficulty, task type, or keyword.
- Export download buttons for `tasks.jsonl`, `tasks.parquet`, and full ZIP package.

### 4. Review & Verify Drawer (`ReviewerDrawer.tsx`)
- Slide-over inspector panel for deep ground-truth inspection.
- Input prompt for `X-Reviewer-Key`.
- Toggles to overlay:
  - Tight bounding box rectangles (`[x, y, w, h]`).
  - Binary segmentation masks (`/api/v1/runs/{run_id}/review/{task_id}/mask`).
  - Diagnostic validation checks (Otsu threshold, connected components, contrast delta).

### 5. Model Evaluation View (`EvaluationView.tsx`)
- Model selection: GPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Pro, and Mock Vision Evaluator.
- Evaluator configuration: temperature, max tokens, API key override.
- Real-time progress bar showing processed task count.

### 6. Results & Analysis View (`ResultsView.tsx`)
- Overall accuracy score breakdown by model.
- Performance split by difficulty level (L1–L5) and question category.
- Failure mode categorization: misclassification, count error, spatial localization failure, comparative rank hallucination.
- Task-by-task inspector showing model prediction vs. reference answer.

### 7. Responsive SaaS Design & Claymorphism
- Consistent 4-way volumetric claymorphism classes defined in `globals.css`:
  - `.clay-card`: Main panels and dashboards.
  - `.clay-card-tile`: Interactive clickable cards.
  - `.clay-image-well`: Inset containers for challenge images and preview canvases.
  - `.clay-pill`: Rounded pill tags and status indicators.
  - `.clay-primary`: Elevated action buttons.
- Viewport containment: prevent horizontal scrolling and double scrollbar bugs (`h-screen overflow-hidden` on root, `overflow-y-auto` on main workspace).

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
