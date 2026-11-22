# Technology Stack — VisiProof AI

## Keep the existing stack, add only the CV dependencies the new domain requires

| Layer | Selected technology | Why / provenance |
|---|---|---|
| Web frontend | Next.js 15, React 19, TypeScript, Tailwind CSS 3, lucide-react | Already present in `apps/web/package.json` of uploaded ZIP |
| API | Python 3.11 baseline, FastAPI, Pydantic v2, Uvicorn | Already present; typed I/O and run orchestration |
| Core CV | **NumPy, OpenCV (`opencv-python-headless` for server), Pillow** | Project Guide pp. 4, 6–7; AutoDefect-CV approach |
| Optional image synthesis | **PyTorch** only when using IndustrialDefectLib | Its README declares `torch.Tensor` outputs; isolate dependency |
| QA and metrics | Python deterministic templates, pandas where useful, NumPy | Derived from annotations; no LLM oracle |
| Evaluation | Existing OpenRouter HTTP adapter and typed scorer | Avoid new heavyweight provider frameworks |
| Visual analytics | Existing React/TypeScript components; Recharts **optional** | Project Guide proposes Recharts; add only if visualization requires it |
| Storage | SQLite plus local PNG/JSONL/Parquet and immutable manifest | Preserve current storage layer |
| Tests | pytest + Python unittest where upstream expects; Next typecheck/build | Match existing API and upstream conventions |
| Build/deploy | Existing scripts, optional Docker with pinned dependencies | Reproducible CPU-first hackathon demo |

## Explicitly not required

No training pipeline, YOLO, LangChain, agents, RAG, GPU inference servers, PostgreSQL migration, Kubernetes, message brokers, automatic team management or arbitrary Python code generation/execution.

## Install design

- Base app requirements: FastAPI/Pydantic, NumPy, Pillow, OpenCV headless, pytest, HTTP client, storage/export requirements.
- Optional `defectlib` extra: Torch + any IndustrialDefectLib requirements, in an isolated environment if conflicts occur.
- MMAD is **methodological** in MVP: do not install its full multi-model stack or download large industrial datasets.
- Pin exact working versions in a lock/constraints file **after** clean-environment installation; do not invent versions here for libraries not yet tested.
- On Windows, verify OpenCV, Matplotlib, Torch (optional) and Pillow independently; on Linux/Docker avoid GUI OpenCV dependency.

## Environment variables (example names; reconcile with current app)

```dotenv
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
WEB_ORIGIN=http://localhost:3000
DATA_DIR=./data
DB_PATH=./data/benchmark.db
MAX_TASKS_PER_RUN=100
REVIEWER_API_KEY=SET_WITH_A_STRONG_RANDOM_SECRET
OPENROUTER_API_KEY=
VISIPROOF_ENABLE_LEGACY_FAMILIES=false
VISIPROOF_USE_DEFECTLIB=false
```

Do not commit real values. Do not place provider keys in `NEXT_PUBLIC_*`. For unauthenticated public users, **do not** enable operations that spend model API credits.

## Risks and verification

- OpenCV/Pillow channel order: OpenCV BGR vs PIL RGB; add explicit conversion tests.
- PyTorch GPU nondeterminism: prefer CPU baseline and record device; do not promise cross-hardware bit-identical images.
- Size mismatch between masks and RGB images: reject and log; never resize masks with bilinear interpolation.
- Data licensing: actual clean background image rights checked before use; synthetic overlays do not grant rights to originals.
- Existing documentation claims about legacy chart feature readiness are **not VisiProof acceptance evidence**.
