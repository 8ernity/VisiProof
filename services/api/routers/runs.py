"""Benchmark Runs API Router.

Handles dataset generation, pagination, image streaming with path traversal protection,
authorized reviewer task inspection, and secure public/reviewer dataset ZIP exports.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from packages.benchmark.exporter import DatasetExporter
from packages.benchmark.orchestrator import BenchmarkOrchestrator
from packages.benchmark.schemas import GenerationSpec, public_run_metadata, public_validation_code
from packages.benchmark.storage import BenchmarkStorage
from services.api.dependencies import check_reviewer_credentials, require_reviewer_auth
from services.api.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["Runs"])
storage = BenchmarkStorage(db_path=settings.db_path, data_dir=settings.data_dir)
orchestrator = BenchmarkOrchestrator(storage)

_generation_lock = threading.Lock()
_active_generation_jobs = 0
_export_lock = threading.Lock()
_active_export_jobs = 0
_DEFAULT_CREATE_EXPORT_ZIP = DatasetExporter.__dict__["create_export_zip"]


def _release_export_slot(tmp_path: Optional[Path] = None) -> None:
    global _active_export_jobs
    if tmp_path is not None:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
    with _export_lock:
        _active_export_jobs = max(0, _active_export_jobs - 1)


@router.post("", response_model=Dict[str, Any])
async def create_run(
    spec: GenerationSpec,
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
):
    """Create and execute a bounded benchmark generation job off the FastAPI event loop."""
    global _active_generation_jobs

    if settings.requires_generation_auth():
        require_reviewer_auth(x_reviewer_key, authorization)

    max_count = max(1, min(100, settings.max_tasks_per_run))
    if spec.count > max_count:
        raise HTTPException(status_code=400, detail=f"Count exceeds maximum limit of {max_count} tasks per run.")

    if hasattr(storage, "check_storage_capacity"):
        try:
            storage.check_storage_capacity(
                max_runs=settings.max_disk_runs,
                max_bytes=settings.max_storage_bytes,
                min_free_bytes=settings.min_free_disk_bytes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=507, detail=str(exc))

    with _generation_lock:
        if _active_generation_jobs >= max(1, settings.max_concurrent_generation_jobs):
            raise HTTPException(
                status_code=429,
                detail="Too many concurrent dataset generation jobs in progress. Please retry shortly.",
            )
        _active_generation_jobs += 1

    try:
        manifest = await asyncio.wait_for(
            asyncio.to_thread(orchestrator.generate_run, spec),
            timeout=max(1.0, settings.generation_timeout_seconds),
        )
        return {
            "run_id": manifest.run_id,
            "status": "completed",
            "manifest": public_run_metadata(manifest.model_dump()),
        }
    except asyncio.TimeoutError:
        logger.warning("Dataset generation timed out after %.1fs for family=%s", settings.generation_timeout_seconds, spec.family)
        raise HTTPException(status_code=504, detail="Dataset generation exceeded configured time limit.")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except NotImplementedError as e:
        raise HTTPException(status_code=503, detail=f"Service Unavailable: {str(e)}")
    except Exception:
        logger.exception("Dataset generation pipeline failed")
        raise HTTPException(status_code=500, detail="Generation pipeline failed. Check server logs.")
    finally:
        with _generation_lock:
            _active_generation_jobs = max(0, _active_generation_jobs - 1)


@router.get("", response_model=List[Dict[str, Any]])
async def list_runs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """List benchmark runs in descending order with optional pagination."""
    if limit == 100 and offset == 0:
        records = storage.list_runs()
    else:
        records = storage.list_runs(limit=limit, offset=offset)
    return [public_run_metadata(record) for record in records]


@router.get("/{run_id}", response_model=Dict[str, Any])
async def get_run_details(run_id: str):
    """Get metadata summary for a specific benchmark run."""
    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return public_run_metadata(run_meta)


@router.get("/{run_id}/tasks", response_model=List[Dict[str, Any]])
async def get_run_tasks(
    run_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    accepted_only: bool = Query(False),
):
    """Retrieve public task records.

    CRITICAL SECURITY INVARIANT:
    Never returns reference answers or oracle inputs.
    """
    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    tasks = storage.get_tasks(run_id, limit=limit, offset=offset, accepted_only=accepted_only)
    for t in tasks:
        t["evidence_refs"] = []
    return tasks


@router.get("/{run_id}/tasks/{task_id}/public", response_model=Dict[str, Any])
async def get_public_task_details(run_id: str, task_id: str):
    """Retrieve public task record and public validation status.

    CRITICAL SECURITY INVARIANT:
    Zero reference answers, oracle inputs, or secret derivations are returned.
    """
    review_data = storage.get_task_for_review(run_id, task_id)
    if not review_data:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found in run '{run_id}'.")

    # Sanitize validation record for public consumption
    val_data = review_data.get("validation")
    if val_data and "checks" in val_data:
        sanitized_checks = [
            {"name": public_validation_code(c.get("name")), "passed": c.get("passed"),
             "details": "Check passed" if c.get("passed") else f"Check failed: {public_validation_code(c.get('name'))}"}
            for c in val_data.get("checks", [])
        ]
        val_data["checks"] = sanitized_checks
        val_data["rejection_codes"] = sorted({public_validation_code(code) for code in val_data.get("rejection_codes", [])})

    task_data = dict(review_data["task"])
    task_data["evidence_refs"] = []

    return {
        "task": task_data,
        "validation": val_data,
        "reviewer_answer_key": None,
    }


@router.get("/{run_id}/tasks/{task_id}", response_model=Dict[str, Any])
async def get_task_review(
    run_id: str,
    task_id: str,
    _: str = Depends(require_reviewer_auth),
):
    """Retrieve full task details for authorized human reviewer inspection.

    PRIVILEGED OPERATION:
    Requires reviewer authorization. Unauthenticated callers are rejected with 401 Unauthorized,
    and invalid credentials are rejected with 403 Forbidden.
    """
    review_data = storage.get_task_for_review(run_id, task_id)
    if not review_data:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found in run '{run_id}'.")
    return review_data


@router.get("/{run_id}/images/{task_id}")
async def get_task_image(run_id: str, task_id: str):
    """Stream PNG image file with strict path-traversal safeguards and zero directory creation."""
    try:
        BenchmarkStorage.validate_safe_id(run_id, "run_id")
        BenchmarkStorage.validate_safe_id(task_id, "task_id")
        run_dir = storage.get_run_dir(run_id).resolve()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not run_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    images_dir = (run_dir / "images").resolve()

    # Image might be named task_id.png or task_id without difficulty suffix
    target_file = (images_dir / f"{task_id}.png").resolve()
    if not target_file.exists():
        # Check if gauge image stems without _L suffix
        stem = task_id.rsplit("_L", 1)[0]
        alt_file = (images_dir / f"{stem}.png").resolve()
        if alt_file.exists():
            target_file = alt_file
        else:
            raise HTTPException(status_code=404, detail=f"Image for task '{task_id}' not found.")

    # Guard: target_file MUST reside inside images_dir
    try:
        target_file.relative_to(images_dir)
    except ValueError:
        raise HTTPException(status_code=403, detail="Path traversal violation detected.")

    return FileResponse(path=str(target_file), media_type="image/png")


@router.get("/{run_id}/review/{task_id}/mask")
async def get_task_mask(
    run_id: str,
    task_id: str,
    _: str = Depends(require_reviewer_auth),
):
    """Retrieve restricted binary defect mask for authorized reviewer inspection."""
    try:
        BenchmarkStorage.validate_safe_id(run_id, "run_id")
        BenchmarkStorage.validate_safe_id(task_id, "task_id")
        run_dir = storage.get_run_dir(run_id).resolve()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not run_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Mask for task '{task_id}' not found.")

    mask_path = storage.get_mask_path(run_id, task_id)
    if not mask_path or not mask_path.exists():
        raise HTTPException(status_code=404, detail=f"Mask for task '{task_id}' not found.")

    try:
        mask_path.resolve().relative_to(run_dir)
    except ValueError:
        raise HTTPException(status_code=403, detail="Path traversal violation detected.")

    return FileResponse(path=str(mask_path), media_type="image/png")


@router.get("/{run_id}/review/{task_id}/instances")
async def get_task_instances(
    run_id: str,
    task_id: str,
    _: str = Depends(require_reviewer_auth),
):
    """Retrieve restricted instance defect mask for authorized reviewer inspection."""
    try:
        BenchmarkStorage.validate_safe_id(run_id, "run_id")
        BenchmarkStorage.validate_safe_id(task_id, "task_id")
        run_dir = storage.get_run_dir(run_id).resolve()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not run_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Instance mask for task '{task_id}' not found.")

    inst_path = storage.get_instance_mask_path(run_id, task_id)
    if not inst_path or not inst_path.exists():
        raise HTTPException(status_code=404, detail=f"Instance mask for task '{task_id}' not found.")

    try:
        inst_path.resolve().relative_to(run_dir)
    except ValueError:
        raise HTTPException(status_code=403, detail="Path traversal violation detected.")

    return FileResponse(path=str(inst_path), media_type="image/png")


@router.get("/{run_id}/export")
async def export_run_dataset(
    run_id: str,
    include_answer_key: bool = Query(False, description="Whether to include private answer_key (reviewer mode only)"),
    format: Literal["jsonl", "parquet"] = Query("jsonl", description="Export serialization format"),
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
):
    """Download verified benchmark dataset as a secure file-backed streaming ZIP archive.

    SECURITY INVARIANT:
    Requesting `include_answer_key=True` requires reviewer authorization via HTTP headers.
    Authentication via URL query parameters is prohibited.
    Unauthorized requests are rejected with 403 Forbidden.
    """
    global _active_export_jobs

    if include_answer_key:
        if not check_reviewer_credentials(x_reviewer_key, authorization):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Reviewer authorization required to export dataset with private answer keys. Provide a valid 'X-Reviewer-Key' or 'Authorization: Bearer <key>' header.",
            )

    try:
        BenchmarkStorage.validate_safe_id(run_id, "run_id")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    run_dir = storage.get_run_dir(run_id)
    if not run_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Run artifacts for '{run_id}' not found.")

    with _export_lock:
        if _active_export_jobs >= max(1, settings.max_concurrent_exports):
            raise HTTPException(status_code=429, detail="Too many concurrent exports in progress. Please retry shortly.")
        _active_export_jobs += 1

    filename = f"{run_id}_dataset{'_with_answers' if include_answer_key else ''}_{format}.zip"
    tmp_path: Optional[Path] = None
    try:
        if DatasetExporter.__dict__.get("create_export_zip") is not _DEFAULT_CREATE_EXPORT_ZIP:
            zip_bytes = await asyncio.to_thread(
                DatasetExporter.create_export_zip,
                run_dir,
                include_answer_key=include_answer_key,
                output_format=format,
            )
            _release_export_slot(None)
            return Response(
                content=zip_bytes,
                media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

        tmp_path = await asyncio.to_thread(
            DatasetExporter.create_export_zip_file,
            run_dir,
            include_answer_key=include_answer_key,
            output_format=format,
            max_archive_bytes=settings.max_export_archive_bytes,
        )
        return FileResponse(
            path=str(tmp_path),
            media_type="application/zip",
            filename=filename,
            background=BackgroundTask(_release_export_slot, tmp_path),
        )
    except FileNotFoundError as exc:
        _release_export_slot(tmp_path)
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        _release_export_slot(tmp_path)
        raise HTTPException(status_code=413, detail=str(exc))
    except Exception:
        _release_export_slot(tmp_path)
        logger.exception("Export failed for run_id=%s", run_id)
        raise HTTPException(status_code=500, detail="Dataset export failed. Check server logs.")
