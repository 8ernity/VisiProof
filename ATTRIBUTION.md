# Third-Party Notices & Attribution — VisiProof AI

VisiProof AI incorporates algorithms, architectural patterns, procedural defect synthesis models, and validation strategies adapted from open-source research repositories. In accordance with ethical benchmarking standards and open-source licenses, their exact integration statuses and contributions are detailed below:

---

## Integration Summary Matrix

| Repository | Upstream Author | Upstream License | Integration Status | Core Adapted Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| **AutoDefect-CV** | Ishank Mittal | MIT License | **ADAPTED** | Surface defect taxonomy, multi-point crack random walks, directional stroke paths, normalized bbox conventions |
| **IndustrialDefectLib** | M. C. Frank | Permissive / Research | **ADAPTED** | Procedural metallic substrate striations (brushed, milled, galvanized), CutPaste anomaly synthesis, texture perturbation |
| **MMAD** | MMAD Authors | MIT License | **METHODOLOGY ONLY** | Cognitive tier taxonomy for visual reasoning, question-answer formulation architecture, error categorization |

---

## 1. AutoDefect-CV [ADAPTED]
- **Repository:** [https://github.com/IshankMittal/AutoDefect-CV](https://github.com/IshankMittal/AutoDefect-CV)
- **Pinned Commit:** `98c5d6d193b6a07393c220bfb5389a86d5608111`
- **License:** MIT License
- **Integration Status:** `ADAPTED`
- **Adapted Capabilities:**
  - Surface defect classification taxonomy (`scratch`, `crack`, `pitting/porosity`, `discoloration/stain`, and `defect-free control`).
  - Directional stroke generation and multi-point crack fracture random walk paths.
  - Normalized defect bounding box conventions and instance separation rules.
  - Adapted inside `packages/benchmark/defects/generation.py` with custom non-overlap spatial dilation checks and exact geometry recomputation.

---

## 2. IndustrialDefectLib [ADAPTED]
- **Repository:** [https://github.com/m-c-frank/IndustrialDefectLib](https://github.com/m-c-frank/IndustrialDefectLib)
- **Pinned Commit:** `f2111a58492fd5c7ddad6a021eeaf167dab715b1`
- **License:** Academic Research & Permissive Open Source
- **Integration Status:** `ADAPTED`
- **Adapted Capabilities:**
  - Procedural metallic texture synthesis (brushed linear striations, CNC circular toolmarks, galvanized spangle crystalline facets).
  - Differential illumination profiles and local contrast gradient injection.
  - Surface lighting variation (uniform studio light, directional specular glare, low-angle grazing shadow).
  - CutPaste, CutPaste Scar, and Texture Perturbation anomaly generation in `packages/benchmark/adapters/synthetic_data_adapter.py`.

---

## 3. MMAD (Multi-Modal Anomaly Detection) [METHODOLOGY ONLY]
- **Repository:** [https://github.com/M-M-A-D/MMAD](https://github.com/M-M-A-D/MMAD)
- **Pinned Commit:** `49db95b39b49acd344c7b915d0b422b09d303102`
- **License:** MIT License
- **Integration Status:** `METHODOLOGY ONLY`
- **Adapted Capabilities:**
  - Multimodal visual reasoning question-answer schema for manufacturing inspection.
  - Fine-grained inspection taxonomy across cognitive tiers (identification, discrete counting, spatial localization, relational comparison, constrained region comprehension).
  - Strict failure mode categorizations for vision-language evaluation (misclassification, count error, spatial localization failure, comparative rank hallucination).
  - Implemented natively within `packages/benchmark/defects/questions.py` and `packages/benchmark/evaluator.py`.

---

## Licensing Terms
All adaptations in VisiProof AI comply with the respective upstream licenses (MIT and Apache-2.0). Upstream copyrights remain with their respective authors. No confidential, proprietary, or closed-source code has been incorporated.
