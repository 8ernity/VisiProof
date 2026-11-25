"""Benchmark Runs API Router.

Handles dataset generation, pagination, image streaming with path traversal protection,
authorized reviewer task inspection, and secure public/reviewer dataset ZIP exports.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from fastapi.responses import FileResponse

from packages.benchmark.exporter import DatasetExporter
from packages.benchmark.orchestrator import BenchmarkOrchestrator
from packages.benchmark.schemas import GenerationSpec, RunManifest, public_run_metadata, public_validation_code
from packages.benchmark.storage import BenchmarkStorage
from services.api.dependencies import check_reviewer_credentials, require_reviewer_auth
from services.api.config import settings

router = APIRouter(prefix="/api/v1/runs", tags=["Runs"])
storage = BenchmarkStorage(db_path=settings.db_path, data_dir=settings.data_dir)
orchestrator = BenchmarkOrchestrator(storage)


@router.post("", response_model=Dict[str, Any])
async def create_run(spec: GenerationSpec):
    """Create and execute a bounded benchmark generation job."""
    if spec.count > 100:
        raise HTTPException(status_code=400, detail="Count exceeds maximum limit of 100 tasks per run.")

    try:
        manifest = orchestrator.generate_run(spec)
        return {
            "run_id": manifest.run_id,
            "status": "completed",
            "manifest": public_run_metadata(manifest.model_dump()),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except NotImplementedError as e:
        raise HTTPException(status_code=503, detail=f"Service Unavailable: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation pipeline failed: {str(e)}")


@router.get("", response_model=List[Dict[str, Any]])
async def list_runs():
    """List all benchmark runs in descending order."""
    return [public_run_metadata(record) for record in storage.list_runs()]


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
    """Stream PNG image file with strict path-traversal safeguards."""
    # Validate task_id and run_id format to prevent path manipulation
    if ".." in run_id or "/" in run_id or "\\" in run_id:
        raise HTTPException(status_code=400, detail="Invalid run_id parameter.")
    if ".." in task_id or "/" in task_id or "\\" in task_id:
        raise HTTPException(status_code=400, detail="Invalid task_id parameter.")

    run_dir = storage.get_run_dir(run_id).resolve()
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
    if ".." in run_id or "/" in run_id or "\\" in run_id:
        raise HTTPException(status_code=400, detail="Invalid run_id parameter.")
    if ".." in task_id or "/" in task_id or "\\" in task_id:
        raise HTTPException(status_code=400, detail="Invalid task_id parameter.")

    mask_path = storage.get_mask_path(run_id, task_id)
    if not mask_path or not mask_path.exists():
        raise HTTPException(status_code=404, detail=f"Mask for task '{task_id}' not found.")

    run_dir = storage.get_run_dir(run_id).resolve()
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
    if ".." in run_id or "/" in run_id or "\\" in run_id:
        raise HTTPException(status_code=400, detail="Invalid run_id parameter.")
    if ".." in task_id or "/" in task_id or "\\" in task_id:
        raise HTTPException(status_code=400, detail="Invalid task_id parameter.")

    inst_path = storage.get_instance_mask_path(run_id, task_id)
    if not inst_path or not inst_path.exists():
        raise HTTPException(status_code=404, detail=f"Instance mask for task '{task_id}' not found.")

    run_dir = storage.get_run_dir(run_id).resolve()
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
    """Download verified benchmark dataset as a secure ZIP archive.

    SECURITY INVARIANT:
    Requesting `include_answer_key=True` requires reviewer authorization via HTTP headers.
    Authentication via URL query parameters is prohibited.
    Unauthorized requests are rejected with 403 Forbidden.
    """
    if include_answer_key:
        if not check_reviewer_credentials(x_reviewer_key, authorization):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Reviewer authorization required to export dataset with private answer keys. Provide a valid 'X-Reviewer-Key' or 'Authorization: Bearer <key>' header.",
            )

    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    run_dir = storage.get_run_dir(run_id)
    zip_bytes = DatasetExporter.create_export_zip(
        run_dir,
        include_answer_key=include_answer_key,
        output_format=format,
    )

    filename = f"{run_id}_dataset{'_with_answers' if include_answer_key else ''}_{format}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
