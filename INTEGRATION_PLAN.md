# Integration Plan & Upstream Architecture — VisiProof AI
**Innodata Hackathon Track 2: Visual Task Factory**

This document establishes the architecture, boundaries, and concrete integration methodology connecting VisiProof AI to upstream open-source computer vision repositories.

---

## 1. Upstream Technology Selection & Status

To deliver a production-grade synthetic visual intelligence benchmarking platform, VisiProof AI selectively integrates proven open-source computer vision and multi-modal benchmarking methodologies while maintaining a clean, hardened internal implementation.

| Upstream Project | Upstream Role | Integration Level | Implementation Location | Verification Suite |
| :--- | :--- | :--- | :--- | :--- |
| **AutoDefect-CV** | Defect geometry & stroke rendering | **ADAPTED** | `packages/benchmark/defects/generation.py` | `tests/test_defect_benchmark.py` |
| **IndustrialDefectLib** | Substrate physics & CutPaste anomalies | **ADAPTED** | `packages/benchmark/adapters/synthetic_data_adapter.py` | `tests/test_synthetic_adapter.py` |
| **MMAD** | VQA reasoning taxonomy & evaluation | **METHODOLOGY ONLY** | `packages/benchmark/defects/questions.py`, `evaluator.py` | `tests/test_evaluation_pipeline.py` |

---

## 2. Integration Detail & Code Isolation

### 2.1 AutoDefect-CV (Status: ADAPTED)
- **Upstream Scope:** Algorithmic defect generation for scratches, cracks, and pitting.
- **VisiProof AI Adaptation:**
  - Integrated crack fracture random walk paths and directional scratch brush algorithms.
  - **P0 Hardening Applied:** Replaced upstream naive center-distance sampling with dilated mask collision detection (`cv2.dilate` with 45–75px separation kernels) to prevent defect instances from merging into single connected components.
  - Added strict post-render geometry recalculation guaranteeing tight bounding boxes, exact pixel areas, and non-overlapping masks.

### 2.2 IndustrialDefectLib (Status: ADAPTED)
- **Upstream Scope:** Procedural metal texture synthesis and patch-based anomaly injection.
- **VisiProof AI Adaptation:**
  - Integrated procedural brushed metal striations, CNC milling patterns, and galvanized crystalline spangles.
  - Implemented genuine CutPaste and CutPaste Scar algorithmic synthesis replacing legacy simulated stubs.
  - Ensures all generated anomalies produce deterministic binary masks and valid ground-truth annotations.

### 2.3 MMAD (Status: METHODOLOGY ONLY)
- **Upstream Scope:** Multi-modal anomaly detection benchmark questions and reasoning taxonomy.
- **VisiProof AI Implementation:**
  - Upstream code is not directly executed; instead, MMAD's cognitive reasoning taxonomy is implemented natively.
  - Level 1: Identification (defect classification).
  - Level 2: Discrete counting (global and half-plane).
  - Level 3: Spatial localization (quadrant and coordinate bounding).
  - Level 4: Relational comparison (pairwise surface area ranking with >=5% area threshold).
  - Level 5: Constrained region comprehension (Zone 1 boundary filtering).

---

## 3. Boundary & Security Isolation

All upstream algorithmic imports and adapters are fully isolated within `packages/benchmark/` and exposed exclusively through standardized internal interfaces:
1. **No External Network Dependencies at Runtime:** Defect generation, validation, and scoring execute entirely locally without requiring remote HuggingFace or GitHub downloads.
2. **Deterministic Seed Control:** All procedural operations accept an integer seed ensuring 100% reproducible benchmark tasks across evaluation runs.
3. **Public Task Decoupling:** Regardless of generator source, public tasks strip all privileged oracle coordinates and reference answers via `TaskRecord.to_public_safe()`.
