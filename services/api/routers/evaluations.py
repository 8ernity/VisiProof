"""Multimodal Evaluation API Router.

Executes vision-language model evaluations, records accuracy metrics and failure breakdowns,
and provides detailed prediction inspections.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from packages.benchmark.evaluator import (
    BaseVisionProvider,
    MockVisionProvider,
    MultimodalEvaluator,
    OpenRouterVisionProvider,
    OpenAIVisionProvider,
    DEFAULT_MODEL_IDS,
    task_request_provenance,
)
from packages.benchmark.schemas import TaskRecord, public_task_set_sha256
from packages.benchmark.storage import BenchmarkStorage
from services.api.dependencies import check_reviewer_credentials
from services.api.config import settings

router = APIRouter(tags=["Evaluations"])
storage = BenchmarkStorage(db_path=settings.db_path, data_dir=settings.data_dir)


class EvaluationRequest(BaseModel):
    model_id: Optional[str] = Field(default=None, min_length=1, description="Model identifier; defaults to the selected provider's model")
    provider: str = Field(default="mock", description="'mock', 'openrouter', or direct 'openai'")
    api_key: Optional[str] = Field(default=None, description="Optional server-side API key (never stored or logged)")
    sample_size: Optional[int] = Field(default=None, ge=1, le=100, description="Optional limit on tasks to evaluate")
    retry_failed_from: Optional[str] = Field(default=None, description="Explicitly retry failed tasks as a new evaluation")


@router.post("/api/v1/runs/{run_id}/evaluations", response_model=Dict[str, Any])
async def create_evaluation(
    run_id: str,
    request: EvaluationRequest,
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
):
    """Start an evaluation job for a benchmark run against a selected vision model.

    SECURITY SAFEGUARD:
    Using server-funded model credentials without request.api_key
    strictly requires reviewer authorization to prevent unauthorized credit consumption.
    """
    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    provider_type = request.provider.lower()
    if provider_type not in DEFAULT_MODEL_IDS:
        raise HTTPException(status_code=400, detail="Unsupported provider. Use 'mock', 'openrouter', or 'openai'.")
    model_id = request.model_id or DEFAULT_MODEL_IDS[provider_type]

    raw_tasks = storage.get_tasks(run_id, limit=100 if request.retry_failed_from else request.sample_size or 100, accepted_only=True)
    if not raw_tasks:
        raise HTTPException(status_code=400, detail="No accepted tasks available in this run to evaluate.")

    tasks = [TaskRecord(**t) for t in raw_tasks]
    answer_keys = storage.get_answer_key_map(run_id)
    run_dir = storage.get_run_dir(run_id)
    parent = None
    if request.retry_failed_from:
        if request.sample_size is not None:
            raise HTTPException(status_code=400, detail="A failed-task retry cannot specify sample_size.")
        parent = storage.get_evaluation(request.retry_failed_from)
        if not parent or parent["run_id"] != run_id:
            raise HTTPException(status_code=404, detail="Retry source evaluation was not found in this run.")
        if parent["provider_id"] != provider_type or parent["model_id"] != model_id:
            raise HTTPException(status_code=409, detail="Retry requires the original provider and model.")
        failed_ids = {prediction["task_id"] for prediction in parent["predictions"] if prediction["status"] == "failed"}
        if not failed_ids:
            raise HTTPException(status_code=400, detail="The source evaluation has no failed requests to retry.")
        current = {task.task_id: task for task in tasks}
        original_ids = parent["provenance"].get("task_ids", [])
        if not original_ids or any(task_id not in current for task_id in original_ids):
            raise HTTPException(status_code=409, detail="The source dataset is unavailable or no longer accepted.")
        if public_task_set_sha256([current[task_id] for task_id in original_ids]) != parent["provenance"].get("task_set_sha256"):
            raise HTTPException(status_code=409, detail="The source dataset changed or lacks verifiable provenance.")
        for prediction in parent["predictions"]:
            task = current.get(prediction["task_id"])
            provenance = prediction.get("provenance", {})
            actual = task_request_provenance(task, run_dir) if task else {}
            if not actual.get("image_sha256") or any(actual.get(field) != provenance.get(field)
                for field in ("image_sha256", "prompt_sha256")):
                raise HTTPException(status_code=409, detail="The source public image or prompt changed or cannot be verified.")
        tasks = [task for task in tasks if task.task_id in failed_ids]

    # Initialize provider
    provider: BaseVisionProvider

    if provider_type == "mock":
        provider = MockVisionProvider()
    else:
        provider_class = OpenRouterVisionProvider if provider_type == "openrouter" else OpenAIVisionProvider
        provider_name, key_environment = provider_class.provider_name, provider_class.api_key_env
        if not request.api_key:
            if not check_reviewer_credentials(x_reviewer_key, authorization):
                raise HTTPException(
                    status_code=403,
                    detail=f"Reviewer authorization required to use server-funded {provider_name} API credentials. "
                           "Supply 'X-Reviewer-Key' header or provide your own 'api_key' in the request."
                )
            key = os.environ.get(key_environment, "").strip()
        else:
            key = request.api_key.strip()

        if not key:
            raise HTTPException(
                status_code=400,
                detail=f"{provider_name} API key is required for live model evaluation. Provide it in the request or set {key_environment}."
            )
        provider = provider_class(model_id=model_id, api_key=key)

    evaluator = MultimodalEvaluator(provider)
    evaluation_id = f"eval_{uuid.uuid4().hex[:8]}"

    try:
        summary, predictions = await evaluator.evaluate_batch(
            evaluation_id=evaluation_id,
            run_id=run_id,
            tasks=tasks,
            answer_keys=answer_keys,
            base_dir=run_dir,
        )
        summary.provenance.update({"dataset_sha256": run_meta.get("dataset_sha256"),
                                   "dataset_version": run_meta.get("dataset_version"),
                                   "generator_version": run_meta["pipeline_version"],
                                   "generation_seed": run_meta["config"].get("seed")})
        if parent:
            summary.provenance["retry_failed_from"] = parent["evaluation_id"]
        status = "partial" if summary.failed_requests and summary.successful_requests else "failed" if summary.failed_requests else "completed"
        storage.save_evaluation(summary, predictions, status=status)

        return {
            "evaluation_id": evaluation_id,
            "status": status,
            "summary": summary.model_dump(),
        }
    except Exception:
        raise HTTPException(status_code=500, detail="Evaluation could not be persisted.")


@router.get("/api/v1/evaluations/{evaluation_id}", response_model=Dict[str, Any])
async def get_evaluation_details(evaluation_id: str):
    """Get metrics summary and detailed per-task predictions for an evaluation."""
    data = storage.get_evaluation(evaluation_id)
    if not data:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    return data


@router.get("/api/v1/runs/{run_id}/evaluations", response_model=List[Dict[str, Any]])
async def list_run_evaluations(run_id: str):
    """List all evaluations conducted on a specific benchmark run."""
    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return storage.list_evaluations_for_run(run_id)
