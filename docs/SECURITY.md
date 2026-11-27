# Security Policy — VisiProof AI

This policy covers the migrated **benchmark application**, not an industrial control system.

## Confidential information

- Provider API keys, reviewer authentication keys, internal URLs, and billing quotas stay on the server.
- Reference answers, oracle inputs, per-instance defect annotations/masks, hidden region coordinates, and private validator diagnostics must not appear in model prompts, public exports, or unauthenticated APIs.
- Synthetic images can still inherit license/privacy constraints from **real defect-free background textures**. Audit those sources.

## Hard rules

1. No unrestricted execution of generated Python, model output, or user-uploaded code.
2. No default reviewer key in shipped development or production UI; strong secret supplied from environment. Reviewer and API override credentials stay strictly in React memory (`useState`), never written to `sessionStorage` or `localStorage`.
3. No credentials in query strings, browser bundle, screenshots, public links, filenames or logs.
4. No publicly accessible raw `private/` directory; restrict mask/answer retrieval to authorized routes.
5. Authentication and rate/budget limits on operations that can spend provider API credits (`MAX_CONCURRENT_LIVE_EVALUATIONS`, `MAX_LIVE_REQUESTS_PER_WINDOW`, `MAX_LIVE_TOKENS_BUDGET`) or exhaust generation compute (`MAX_CONCURRENT_GENERATION_JOBS`, `GENERATION_TIMEOUT_SECONDS`, `MAX_DISK_RUNS`, `MAX_STORAGE_BYTES`).
6. Restrict file path resolution to run root; validate IDs strictly, disallow directory creation on read-only lookups (`get_run_dir(..., create=False)`), and verify archive bounds/entries.
7. Limit image pixel dimensions, upload bytes, batch count, disk usage and concurrency.
8. Use locked dependencies and review third-party source/licenses before vendoring.
9. Report model errors separately from incorrect answers and avoid misleading metrics.
10. Do not distribute MMAD datasets or asset bundles until actual licensing and attribution are verified.

## Vulnerability reporting

Do not post credentials or exploit data to a public issue. Report privately to the application's maintainer through the repository's configured private disclosure method. The team must add a real contact channel before public release; no placeholder security email should be advertised.

## Pre-deployment gate

Run `TESTING.md` security suite and record evidence. Public hosting requires HTTPS, authentication, CORS restrictions, secret storage, budgets and bounded asynchronous work. Local demo may bind to 127.0.0.1 only; do not present that as internet deployment security.
