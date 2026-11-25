# Third-Party Attribution, Asset and License Review

This is a **license review worksheet**, not legal approval to copy everything from public GitHub. Repository visibility is not permission to redistribute its code or datasets. Verify current terms at the exact commit and retain notices.

| Source | Intended use | Known from inspected public pages | Action before reuse |
|---|---|---|---|
| [IndustrialDefectLib](https://github.com/SimonThomine/IndustrialDefectLib) | Optional anomaly generation and masks | Root `LICENSE.txt`, repo states MIT | Copy MIT notice/attribution; review third-party algorithms/assets, dependencies |
| [AutoDefect-CV](https://github.com/IshankMittal/AutoDefect-CV) | Procedural metal surfaces, defect examples | README states MIT; separate license file not confirmed | Verify grant (file/maintainer); if unclear do **not** copy source, implement own compatible generator |
| [MMAD](https://github.com/jam-cc/MMAD) | Industrial VQA/evaluation methodology | Research benchmark; explicit code/data redistribution license not confirmed | Cite paper, use general ideas; do **not** bundle source/data or claim official MMAD scores without rights/protocol compliance |
| Project Guide visual references | Conceptual direction | PDF contains external visual/image source links | Do not reuse screenshots/textures in distributed benchmark without rights |
| Actual defect-free texture assets | Input backgrounds | Unspecified until selected | Use authored/procedural or rights-cleared public assets; track URL, author, license, modifications |
| Auxiliary chart benchmarking modules | Legacy/internal only | Old project includes third-party code and notices | Preserve existing notices if modules retained; don't delete obligations during rebrand |

## Attribution ledger (populate during implementation)

### Member 2 implementation review — 2026-11-23

- The four substrate renderers, five semantic defect renderers, AutoDefect-compatible wrapper and IndustrialDefect-compatible anomaly methods are original in-project NumPy/OpenCV implementations. No upstream source, texture asset, model weight or dataset was copied. The retained adapter names describe interface compatibility. CutPaste/scar/texture outputs are generic anomalies, not verified semantic defect classes.
- Existing TRACE source-only checkout: `https://github.com/maveryn/trace`, commit `5657d0dd154f385ddc4053a89fc89b103af1a097`; root `LICENSE` inspected, Apache-2.0. Its existing notices remain in the sparse checkout. The adapter adapts a supported scene for maximum/minimum questions without changing upstream source.
- Existing GRIP source-only checkout: `https://github.com/bilaljawaid980/Geomatric-Reasoning-Benchmark-Dataset`, commit `0681023279aec945228b44077ce20332d38fdded`; root `LICENSE` inspected, MIT. Only gauge Python sources and root metadata are checked out; no image corpus or LFS data downloaded.
- Those two pinned source trees have no local source changes. Other historical research gitlinks were not used for this implementation. This review does not establish grants for uninspected third-party assets or official MMAD evaluation results.

For each imported source or asset record: `repository or URL`, `pinned commit or version`, `file paths`, `license text`, `copyright author`, `modifications`, `dependencies`, `data rights`, `redistribution allowed?`, `human approver`, `review date`.

## MMAD benchmark integrity

Do not present custom synthetic-defect tasks as official MMAD test data. If using MMAD images or annotations, verify permissions for underlying source datasets, dataset splits, few-shot protocol and non-commercial constraints. Keep its original results and our model evaluations clearly separate.

## Publication gate

Before publishing source/build/demo datasets, scan manifests, sample images, build bundles and Git history for unapproved source assets, dataset copies and secret keys. Preserve citation and license notices in the repository; this file should be updated with verified commit-specific findings.
