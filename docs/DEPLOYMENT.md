# Deployment and Reproducibility — VisiProof AI

## Deployment tiers

**Hackathon local demo (preferred):** Next.js on localhost:3000, FastAPI on 127.0.0.1:8000, SQLite and local file artifacts. No need for Kubernetes, external SQL or an always-on paid inference worker.

**Public hosted demo (only after security gate):** HTTPS reverse proxy, authenticated reviewer and paid evaluation access, isolated bounded image worker, CORS exact origin, secure secret management, persistent data volume, backup and cleanup. Do not expose API/docs/private file directories by default.

**Next.js proxy configuration (`apps/web/next.config.js`):** Configure `API_ORIGIN` (or `API_HOST` / `API_PORT`, server-side only; defaults to `http://127.0.0.1:8000`) and `NEXT_PROXY_TIMEOUT_MS` (defaults to `300000` ms) so multi-task generation requests do not drop prematurely. Set `WEB_ORIGIN` and `ALLOWED_ORIGINS` on FastAPI for deployed CORS origins.

## Runtime packaging

- Container may package the **app source only** with locked Python/Node dependencies; do not bake model provider secrets or private datasets into images.
- Use `opencv-python-headless` for server builds; optional Torch image synthesis should not inflate the default container unless a measured requirement justifies it.
- Store SQLite and generated images/masks/answer files on durable volumes with appropriate permissions.
- Avoid external open-source research corpora in the container, particularly MMAD dataset assets with unverified licensing.
- For reproducibility, pin Python minor version, Node major version, pip/lockfile, imported source commits, image hashes and exact run seeds.

## Pre-release checklist

- [ ] Clean install and frontend build run successfully.
- [ ] Generating one image and 5 questions works with empty third-party dataset folders.
- [ ] Actual masks, bbox overlays and independent check reports correspond.
- [ ] All restricted API endpoints reject unauthenticated requests.
- [ ] No reviewer key defaults, no secrets in client bundle/URLs/logs.
- [ ] Paid model access protected; request and storage quotas in effect.
- [ ] Public JSONL/Parquet/ZIP exports contain no private oracle data.
- [ ] HTTPS/CORS/cookie/session settings validated if hosted.
- [ ] No copyrighted MMAD/texture assets unintentionally repackaged.
- [ ] All demo graphs use measured data; mock results labeled.
- [ ] `FINAL_VERIFICATION_REPORT.md` includes exact commands and statuses.

## Backup and rollback

Save the legacy app source and database before migration. Add database schema changes via explicit versioned migration and export old run manifests before converting. If manufacturing generator is unavailable or blocked, keep a graceful disabled-state in the UI; do not silently relabel gauge tasks as defect tasks.
