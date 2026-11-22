"""Tests for SQLite persistence, DatasetExporter, Parquet output, and ZIP packaging."""

import io
import json
import zipfile
from pathlib import Path
from packages.benchmark.exporter import DatasetExporter
from packages.benchmark.orchestrator import BenchmarkOrchestrator
from packages.benchmark.schemas import GenerationSpec
from packages.benchmark.storage import BenchmarkStorage


def test_batch_storage_and_export(tmp_path):
    db_file = tmp_path / "test.db"
    data_dir = tmp_path / "data"
    storage = BenchmarkStorage(db_path=db_file, data_dir=data_dir)
    orch = BenchmarkOrchestrator(storage=storage)

    spec = GenerationSpec(
        family="gauges",
        difficulty_levels=[1, 2, 3],
        count=6,
        seed=42,
    )

    manifest = orch.generate_run(spec, run_id="run_test_export")
    assert manifest.total_generated == 6
    assert manifest.total_accepted == 6

    # Verify SQLite tasks
    tasks = storage.get_tasks("run_test_export", limit=10)
    assert len(tasks) == 6
    for t in tasks:
        assert "reference_answer" not in t, "CRITICAL: reference answer must not be in public task!"

    # Verify filesystem files
    run_dir = storage.get_run_dir("run_test_export")
    assert (run_dir / "tasks.jsonl").exists()
    assert (run_dir / "answer_key.jsonl").exists()
    assert (run_dir / "validation.jsonl").exists()
    assert (run_dir / "validation_public.jsonl").exists()
    assert (run_dir / "manifest.json").exists()

    # Verify default public ZIP export excludes answer_key.jsonl and sanitizes validation
    public_zip = DatasetExporter.create_export_zip(run_dir, include_answer_key=False)
    verification_public = DatasetExporter.verify_export_bundle(public_zip)
    assert verification_public["valid"] is True
    assert verification_public["has_tasks"] is True
    assert verification_public["has_answer_key"] is False, "Public export must NEVER contain answer_key.jsonl!"

    # Inspect public validation.jsonl inside ZIP to guarantee zero answer leakage
    with zipfile.ZipFile(io.BytesIO(public_zip)) as zf:
        val_content = zf.read("validation.jsonl").decode("utf-8")
        # Ensure no answer values leaked
        assert "reference_answer" not in val_content
        assert "oracle_inputs" not in val_content
        for line in val_content.splitlines():
            if not line.strip():
                continue
            v_data = json.loads(line)
            for chk in v_data.get("checks", []):
                # Details must be sanitized, e.g. 'Check passed'
                assert "Expected recomputed" not in chk.get("details", "")
                assert "Ground truth answer:" not in chk.get("details", "")

    # Verify reviewer ZIP export includes answer_key.jsonl
    reviewer_zip = DatasetExporter.create_export_zip(run_dir, include_answer_key=True)
    verification_reviewer = DatasetExporter.verify_export_bundle(reviewer_zip)
    assert verification_reviewer["has_answer_key"] is True


def test_parquet_export_functionality(tmp_path):
    """Test generating a benchmark run with parquet export format."""
    db_file = tmp_path / "parquet_test.db"
    data_dir = tmp_path / "data_parquet"
    storage = BenchmarkStorage(db_path=db_file, data_dir=data_dir)
    orch = BenchmarkOrchestrator(storage=storage)

    spec = GenerationSpec(
        family="synthetic_charts",
        difficulty_levels=[1, 2],
        count=4,
        seed=10,
        output_format="parquet",
    )

    manifest = orch.generate_run(spec, run_id="run_parquet_test")
    assert manifest.total_generated == 4

    run_dir = storage.get_run_dir("run_parquet_test")
    assert (run_dir / "tasks.parquet").exists(), "tasks.parquet must be generated"
    assert (run_dir / "validation.parquet").exists()

    # Public export with parquet format
    pq_zip = DatasetExporter.create_export_zip(run_dir, include_answer_key=False, output_format="parquet")
    with zipfile.ZipFile(io.BytesIO(pq_zip)) as zf:
        namelist = zf.namelist()
        assert "tasks.parquet" in namelist
        assert "validation.parquet" in namelist
        assert "answer_key.parquet" not in namelist


def test_zip_slip_rejection():
    """Negative test: ZIP with path traversal must be rejected."""
    bad_buffer = io.BytesIO()
    with zipfile.ZipFile(bad_buffer, "w") as zf:
        zf.writestr("../../etc/passwd", "root:x:0:0:")
    bad_buffer.seek(0)

    try:
        DatasetExporter.verify_export_bundle(bad_buffer.getvalue())
        assert False, "Should have raised ValueError on path traversal!"
    except ValueError as e:
        assert "Insecure path detected" in str(e)


def test_parquet_export_no_silent_fallback_on_missing_files(tmp_path):
    """Negative test: A requested Parquet export must fail explicitly if parquet files are missing."""
    import pytest
    empty_dir = tmp_path / "empty_run"
    empty_dir.mkdir()
    (empty_dir / "manifest.json").write_text("{}", encoding="utf-8")
    # Only jsonl exists, no parquet
    (empty_dir / "tasks.jsonl").write_text("{}\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="Requested Parquet export failed"):
        DatasetExporter.create_export_zip(empty_dir, include_answer_key=False, output_format="parquet")
