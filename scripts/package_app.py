"""Clean Packaging Script for Visual Task Factory Release ZIP.

Matches original project boundaries:
- apps/ (excluding node_modules, .next, out)
- services/
- packages/
- tests/
- docs/
- root scripts, requirements, docs, start.bat, ATTRIBUTION.md, .gitignore
"""

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ZIP = ROOT / "Visual_Task_Factory.zip"
TEMP_ZIP = ROOT / "Visual_Task_Factory_remediated.zip"

EXCLUDE_DIRS = {
    ".venv",
    "venv_trace",
    "venv_grip",
    "venv_synthetic",
    "node_modules",
    ".next",
    "out",
    ".pytest_cache",
    "__pycache__",
    ".git",
    ".idea",
    ".vscode",
    "grip_output_test",
    "checkpoints",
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
}

EXCLUDE_ROOT_FILES = {
    "Visual_Task_Factory.zip",
    "Visual_Task_Factory_remediated.zip",
    "Visual_Task_Factory_new.zip",
    "docs.zip",
    ".DS_Store",
    "Thumbs.db",
}


def should_include(rel_path: Path) -> bool:
    parts = rel_path.parts
    if not parts:
        return False

    # Check excluded directory names
    if any(p in EXCLUDE_DIRS for p in parts):
        return False

    # Check extension
    if rel_path.suffix in EXCLUDE_EXTS:
        return False

    # Root files
    if len(parts) == 1:
        if parts[0] in EXCLUDE_ROOT_FILES:
            return False
        return True

    top_dir = parts[0]

    # Standard app directories
    if top_dir in ("apps", "services", "packages", "tests", "docs", "scripts"):
        return True

    # Data directory: keep directory structure if empty or keep only gitkeep/schema
    if top_dir == "data":
        if len(parts) >= 2 and parts[1] in ("runs", "images"):
            return False
        return True

    # Research directory: scope to integrated components
    if top_dir == "research":
        if len(parts) == 2 and rel_path.suffix == ".py":
            return True  # PoC / test scripts

        sub = parts[1]
        if sub == "trace":
            if len(parts) >= 3 and parts[2] in ("src", "pyproject.toml", "README.md", "LICENSE"):
                return True
            return False
        elif sub == "grip":
            # Only include gauge_reading_dataset_3000 and LICENSE
            if len(parts) == 3 and parts[2] == "LICENSE":
                return True
            if len(parts) >= 4 and parts[2] == "Dataset" and parts[3] == "gauge_reading_dataset_3000":
                # Exclude any nested pre-rendered images folder if exists
                if len(parts) >= 5 and parts[4] == "images":
                    return False
                return True
            return False
        elif sub == "code-based-synthetic":
            # Include covid-19-dataset, src, and LICENSE
            if len(parts) == 3 and parts[2] in ("LICENSE", "requirements.txt", "README.md"):
                return True
            if len(parts) >= 3 and parts[2] in ("data", "src"):
                return True
            return False
        elif sub == "external_repos":
            if any(p in ("dataset", "images", "figs", "all_result", "results", "checkpoints") for p in parts):
                return False
            return True
        elif sub in ("poc", "reports"):
            return True
        else:
            return False

    return False


def package():
    if TEMP_ZIP.exists():
        TEMP_ZIP.unlink()

    print(f"Creating clean release ZIP: {OUTPUT_ZIP.name}...")
    file_count = 0
    total_uncompressed = 0

    with zipfile.ZipFile(TEMP_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(ROOT, followlinks=False):
            # Prune directory search
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]

            for file in files:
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

    # Replace old zip
    if OUTPUT_ZIP.exists():
        OUTPUT_ZIP.unlink()
    TEMP_ZIP.rename(OUTPUT_ZIP)

    zip_size_mb = OUTPUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"SUCCESS: Created {OUTPUT_ZIP.name}")
    print(f"  Files packaged: {file_count}")
    print(f"  Uncompressed:   {total_uncompressed / (1024 * 1024):.2f} MB")
    print(f"  Compressed ZIP: {zip_size_mb:.2f} MB")


if __name__ == "__main__":
    package()
