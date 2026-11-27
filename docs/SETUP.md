# Setup Guide — VisiProof AI Migration Workspace

Member 2 is implemented. The verified local environment is Windows, Python 3.12.6, Node 24.8.0 and npm 11.6.0. Install `requirements.lock.txt` to reproduce the tested Python versions; `requirements.txt` describes the broader supported dependency ranges. See [current verification evidence](../FINAL_VERIFICATION_REPORT.md).

## Current checkout and optional legacy sources

The native manufacturing generator and both manufacturing adapters need no research checkout, Torch, weights or external datasets. The full regression suite also exercises legacy TRACE charts and GRIP gauges. This repository preserves their gitlinks but has no `.gitmodules`; prepare their exact source revisions explicitly after cloning:

```powershell
$env:GIT_LFS_SKIP_SMUDGE = '1'
git clone --filter=blob:none --no-checkout https://github.com/maveryn/trace.git research/trace
git -C research/trace sparse-checkout init --cone
git -C research/trace sparse-checkout set src
git -C research/trace checkout --detach 5657d0dd154f385ddc4053a89fc89b103af1a097
git clone --filter=blob:none --no-checkout https://github.com/bilaljawaid980/Geomatric-Reasoning-Benchmark-Dataset.git research/grip
git -C research/grip sparse-checkout init --no-cone
git -C research/grip sparse-checkout set '/Dataset/gauge_reading_dataset_3000/*.py' '/LICENSE' '/.gitignore' '/.gitattributes'
git -C research/grip checkout --detach 0681023279aec945228b44077ce20332d38fdded
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe scripts/verify_member2.py --output-dir data/runs/member2_verification
```

These clone commands apply to absent/empty research directories; preserve existing source checkouts. No LFS image corpus is required. The remaining instructions describe the original migration workflow and optional deployment setup; creating commits is subject to the user's instructions.

## 1. Requirements

- Python 3.12.6 (tested); older baseline documentation used 3.11
- Node.js 20+ and npm
- Git
- Sufficient local disk for generated PNGs and optional Torch wheels
- Optional Docker for final deployment

Do **not** clone massive research datasets or download model weights for the first hackathon demo. MMAD is a methodology reference and no dataset download is required.

## 2. Clean Git Clone & Installation

Clone the repository and install dependencies directly from the repository root:

```powershell
git clone https://github.com/8ernity/VisiProof.git
cd VisiProof
copy .env.example .env
```

> Configure a strong random `REVIEWER_API_KEY` in `.env` (16+ characters required when `APP_ENV=production`). Keep `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, and `GROQ_API_KEY` empty until live inference is explicitly authorized.

### Windows PowerShell backend

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest tests -q
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload
```

### macOS/Linux backend

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest tests -q
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend

```bash
cd apps/web
npm ci
npm run dev
# Separately: npm run build
```

The existing frontend's `package.json` has `dev`, `build`, and `start` scripts. Add `test` or `typecheck` scripts only once properly configured. Do not invent a Vitest suite that has not been installed.

## 3. Add CV dependencies safely

- After auditing upstream code, add required pinned NumPy, Pillow and **headless OpenCV** to server requirements.
- Keep optional Torch/IndustrialDefectLib in an extra requirements file or isolated worker environment; it is not required for the minimal AutoDefect-style procedural smoke test.
- Record exact pip install and resolved environment in the source revision; no hidden global dependencies.
- Pin AutoDefect-CV commit and verify its actual import/CLI paths. Do not execute network-retrieving install hooks blindly.

## 4. Environment template

Use `.env.example` with placeholders and `.env` ignored by Git:

```dotenv
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
WEB_ORIGIN=http://localhost:3000
DATA_DIR=./data
DB_PATH=./data/benchmark.db
MAX_TASKS_PER_RUN=100
REVIEWER_API_KEY=REPLACE_WITH_STRONG_RANDOM_SECRET
OPENROUTER_API_KEY=
OPENAI_API_KEY=
GROQ_API_KEY=
VISIPROOF_ENABLE_LEGACY_FAMILIES=false
VISIPROOF_USE_DEFECTLIB=false
```

The API honors `DB_PATH` and `DATA_DIR`; use absolute paths to isolate environments. Reviewer and provider credentials are separate. `OPENAI_API_KEY` configures direct OpenAI; `OPENROUTER_API_KEY` configures OpenRouter; `GROQ_API_KEY` configures direct Groq vision (`qwen/qwen3.8-27b`). The browser's OpenRouter override is never reused for OpenAI or Groq; these UI options require reviewer-authorized server credentials. Health reports configuration only. Never place keys in `NEXT_PUBLIC_` variables, URL parameters or checked-in code. Live calls require deliberate confirmation and owner authorization. Groq free testing requires a Free-plan account; the same model on a paid account can be billed. See [the actual one-image Groq test](groq_free_test_report.md).

## 5. Smallest new smoke test

1. Start backend and frontend.
2. Request available family capabilities; confirm only tested defect types are enabled.
3. Generate one RGB manufacturing image, mask and instance JSON from a fixed seed.
4. Produce five category questions with separate answer keys; run independent checks.
5. Retrieve image through public API and mask through reviewer-only API.
6. Export public dataset and audit for oracle leakage.
7. Run offline evaluator contract test; live provider test only with authorized credentials.

Write these precise commands into `DEMO_PLAN.md`/`FINAL_VERIFICATION_REPORT.md` after actual implementation.

## 6. Troubleshooting

- `ModuleNotFoundError` → inspect installed package/lock, not global site-packages.
- OpenCV GUI/shared-library issue → use `opencv-python-headless` for server environments.
- Image/mask channel mismatch → verify RGB/BGR and uint8 conventions.
- Torch slow download/OOM → disable optional IndustrialDefectLib, use baseline CPU generator.
- Validation rejects many images → inspect actual rendered overlays; don't weaken validators to improve pass rate artificially.
- Provider 401/429 → inspect server-side keys/rate limits; don't expose secrets to browser.
