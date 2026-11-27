"""Clean Packaging Script for VisiProof AI Release ZIP.

Packages runtime application source, vendored MIT assets/notices, tests,
essential documentation, and CI configuration while excluding virtualenvs,
build caches, runtime data, and internal process/verification markdown files.
"""

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ZIP = ROOT / "VisiProof_AI.zip"
TEMP_ZIP = ROOT / "VisiProof_AI_staging.zip"

EXCLUDE_DIRS = {
    ".venv",
    "venv",
    "env",
    "node_modules",
    ".next",
    "out",
    ".pytest_cache",
    "__pycache__",
    ".git",
    ".idea",
    ".vscode",
    "checkpoints",
    "research",
}

EXCLUDE_EXTS = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".pth",
    ".pt",
    ".bin",
    ".h5",
    ".tsbuildinfo",
    ".zip",
}

EXCLUDE_ROOT_FILES = {
    "Visual_Task_Factory.zip",
    "Visual_Task_Factory_remediated.zip",
    "Visual_Task_Factory_new.zip",
    "VisiProof_AI.zip",
    "VisiProof_AI_staging.zip",
    "docs.zip",
    "Visual_Task_Factory_Audit_Report.docx",
    "Visual_Task_Factory_Audit_Report.pdf",
    "FINAL_VERIFICATION_REPORT.md",
    "INTEGRATION_PLAN.md",
    "TEAM_SPLIT_VERIFICATION_REPORT.md",
    "VISIPROOF_FINAL_REFINEMENT_REPORT.md",
    ".env",
    ".DS_Store",
    "Thumbs.db",
}

ESSENTIAL_DOCS = {
    "API.md",
    "ARCHITECTURE.md",
    "DATA_SCHEMA.md",
    "DEPLOYMENT.md",
    "SECURITY.md",
    "SETUP.md",
    "TESTING.md",
    "THIRD_PARTY.md",
    "VisiProof_AI_Illustrated_User_Manual.pdf",
}


def should_include(rel_path: Path) -> bool:
    parts = rel_path.parts
    if not parts:
        return False

    if any(p in EXCLUDE_DIRS for p in parts):
        return False

    if rel_path.suffix in EXCLUDE_EXTS:
        return False

    if len(parts) == 1:
        return parts[0] not in EXCLUDE_ROOT_FILES

    top_dir = parts[0]

    if top_dir == "docs":
        return len(parts) == 2 and parts[1] in ESSENTIAL_DOCS

    if top_dir in ("apps", "services", "packages", "tests", "scripts", ".github"):
        return True

    if top_dir == "data":
        if len(parts) >= 2 and parts[1] in ("runs", "images", "test_smoke"):
            return False
        return True

    return False


def package() -> Path:
    if TEMP_ZIP.exists():
        TEMP_ZIP.unlink()

    print(f"Creating clean release ZIP: {OUTPUT_ZIP.name}...")
    file_count = 0
    total_uncompressed = 0

    with zipfile.ZipFile(TEMP_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(ROOT, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDE_DIRS)

            for file in sorted(files):
                abs_file = Path(root) / file
                rel_file = abs_file.relative_to(ROOT)

                if not should_include(rel_file):
                    continue

                try:
                    zf.write(abs_file, str(rel_file).replace("\\", "/"))
                    file_count += 1
                    total_uncompressed += abs_file.stat().st_size
                except Exception as e:
                    print(f"Skipping {rel_file}: {e}")

    if OUTPUT_ZIP.exists():
        OUTPUT_ZIP.unlink()
    TEMP_ZIP.rename(OUTPUT_ZIP)

    zip_size_mb = OUTPUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"SUCCESS: Created {OUTPUT_ZIP.name}")
    print(f"  Files packaged: {file_count}")
    print(f"  Uncompressed:   {total_uncompressed / (1024 * 1024):.2f} MB")
    print(f"  Compressed ZIP: {zip_size_mb:.2f} MB")
    return OUTPUT_ZIP


if __name__ == "__main__":
    package()
