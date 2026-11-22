# Setup Guide — VisiProof AI Migration Workspace

These instructions use the existing application's directory layout. **Do not expect VisiProof functionality until the migration phases are implemented.** Verify requirements and commands on your machine and update from actual logs.

## 1. Requirements

- Python 3.11.x (baseline from existing app; newer versions require testing)
- Node.js 20+ and npm
- Git
- Sufficient local disk for generated PNGs and optional Torch wheels
- Optional Docker for final deployment

Do **not** clone massive research datasets or download model weights for the first hackathon demo. MMAD is a methodology reference and no dataset download is required.

## 2. Initialize from the existing app

1. Extract `Visual_Task_Factory(2).zip` into a working directory; back it up/commit baseline.
2. Place this new `docs/` folder into the working app, preserving an archived copy of the old `docs/` and `FINAL_VERIFICATION_REPORT.md`.
3. Work on a new Git branch (`feature/visiproof-migration`).
4. Confirm old app starts/tests before changing dependencies; report failures without claiming success.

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
VISIPROOF_ENABLE_LEGACY_FAMILIES=false
VISIPROOF_USE_DEFECTLIB=false
```

The current app's settings and frontend API client must be reconciled with these exact names. Never place reviewer or provider keys in `NEXT_PUBLIC_` variables, URL parameters or checked-in code.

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
