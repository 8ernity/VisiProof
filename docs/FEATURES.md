# Feature Inventory and Source Mapping

| Feature | Source | MVP status | Acceptance test |
|---|---|---|---|
| Synthetic metal surfaces | AutoDefect-CV concept/CLI, original adapter | P0 planned | Clean background, 512px PNG |
| Defect overlays + masks | AutoDefect-CV / IndustrialDefectLib optional | P0 planned | Pixel-aligned image/mask, box and count |
| Five semantic defect types | Project Guide | P0 target, dent conditional | Per-class visible fixture and human review |
| Five QA categories | Guide, MMAD research methodology | P0 planned | 5 independently answerable templates |
| Five difficulty levels | Guide's increasing challenge; existing app's level metadata | P0 planned | Meaningful controlled complexity differences |
| Independent validation | Existing app validators adapted + OpenCV/NumPy | P0 planned | Corrupted answer/mask rejected |
| Batch generation + rejects | Existing `orchestrator.py` | Reuse + adapt | Counts, seeds, stable manifests |
| Split public/private export | Existing `exporter.py` | Reuse + security audit | Public bundle zero oracle leakage |
| Two-model benchmarking | Existing `evaluator.py` + MMAD guidance | Reuse + real credential gate | Same inputs and truthful labels |
| Failure analysis | Existing `ResultsView.tsx` + new defect breakdowns | Adapt | Category/class/condition error examples |
| Task inspector and overlay | Existing `ExplorerView.tsx` + `ReviewerDrawer.tsx` | Adapt | Protected mask/box review |
| Responsive web UI | Existing Next.js/Tailwind, claymorphism | Adapt | Real endpoints and accessible controls |
| Paired blur/light robustness | Project Guide p. 9 | P1 after P0 | Same base scene, one varied factor |
| Additional synthesis from DefectLib | IndustrialDefectLib | Optional integration | Defect labels validated or method flagged synthetic-only |

**Scope guard:** No general-purpose photo VQA, OCR, animal recognition, unrelated game-like task families, synthetic benchmark leaderboard using fabricated numbers, industrial production detector, or all MMAD model scripts. The project may retain legacy chart/gauge code internally but must not expose it as core VisiProof functionality.
