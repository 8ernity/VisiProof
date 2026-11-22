# Security Architecture — Threat Model and Trust Boundaries

## Actors and assets

Actors: public web users, authorized reviewer, benchmark creator, model API provider, package dependencies, malformed synthetic image/metadata sources. Assets: provider keys, model-billing allowance, host machine, answer keys, private defect masks, images, result integrity and reputation of the benchmark.

## Trust boundaries

1. **Browser → FastAPI:** validate and authorize requests on the server, even if UI elements are hidden.
2. **FastAPI → generation worker:** bounded trusted templates; no eval/exec of user or model generated code.
3. **Upstream adapter → canonical model:** external Tensor/PIL/NumPy outputs untrusted until validated; enforce dimensions, class enums, mask layout and provenance.
4. **Storage → public export:** allowlist public data; never serialize private scene and attempt to remove fields afterward.
5. **Evaluation engine → multimodal provider:** image and question only; no hidden masks, answer keys or diagnostic metadata.
6. **Reviewer → oracle store:** authenticated access with audit logging and no browser-visible shared default secret.

## Threat table

| Threat | Mitigation | Test |
|---|---|---|
| Reference answer leakage through exports/validation | Public data projection, separate private directory and schemas | Scan all ZIP entries including JSONL/Parquet/image metadata |
| Paid API abuse | Auth, request caps, allowlisted models, throttling, explicit cost notice | Unauthenticated/over-budget calls rejected |
| Predictable reviewer key | Strong env secret, no frontend defaults, production fails closed | Build grep for known dev key, startup negative test |
| Image decompression bomb | Pillow max pixels; byte/pixel caps; strict format decode | Malformed/oversized PNG rejected |
| Torch/CV runtime risk | Optional dependency isolation, permissions, pinned SHA, resource limits | Clean worker smoke test |
| Insecure paths | Canonical path containment, symlink checks, safe archive extraction | `../`, encoded path, symlink, ZIP slip tests |
| Data poisoning and wrong labels | Independent rendered/mask checks + human QA | Wrong class/shifted mask rejected |
| Provider prompt injection | Treat image/question as untrusted data; no tools available to provider | Adversarial question doesn't disclose keys |
| Hidden duplicate/contamination | Hashes, seed trace, public/private split, train/eval provenance | Duplicates and private fields detected |
| Stale code/data permissions | License ledger and source-specific review | Third-party release checklist |

## Data handling

- Use source-only Git repository; ignore `.env`, actual private keys, masks and produced datasets unless explicit rights/provenance are clear.
- Public challenge images must not include embedded EXIF/text hints for expected defect count/class.
- Store masks, bbox sets and answers under restricted server paths; protected reviewer overlays may be generated on demand with no-store headers.
- Avoid storing provider API keys in SQLite; redact provider responses containing sensitive credentials.
- Retention/cleanup policies should apply to run artifacts and temporary files.

## Generated-code execution

The previous tabular chart module included an untrusted Python subprocess execution path identified in prior audits. Do not reenable it while migrating to manufacturing. AutoDefect-CV controlled CLI invocation is different: execute only a pinned script with allowlisted arguments in a constrained environment. Never pass untrusted shell fragments.

## Permissions and licensing

IndustrialDefectLib has an MIT file according to its repository; AutoDefect-CV's README states MIT but the source license file was unconfirmed here; MMAD's code/data reuse grant was not established. Treat third-party source and assets as restricted until resolved. See `THIRD_PARTY.md`.
