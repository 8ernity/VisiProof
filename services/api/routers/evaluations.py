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
)
from packages.benchmark.schemas import TaskRecord
from packages.benchmark.storage import BenchmarkStorage
from services.api.dependencies import check_reviewer_credentials

router = APIRouter(tags=["Evaluations"])
storage = BenchmarkStorage()


class EvaluationRequest(BaseModel):
    model_id: str = Field(default="mock_vision_v1", description="Identifier of vision-language model")
    provider: str = Field(default="mock", description="'mock' for offline testing, 'openrouter' for frontier models")
    api_key: Optional[str] = Field(default=None, description="Optional server-side API key (never stored or logged)")
    sample_size: Optional[int] = Field(default=None, ge=1, le=100, description="Optional limit on tasks to evaluate")


@router.post("/api/v1/runs/{run_id}/evaluations", response_model=Dict[str, Any])
async def create_evaluation(
    run_id: str,
    request: EvaluationRequest,
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
):
    """Start an evaluation job for a benchmark run against a selected vision model.

    SECURITY SAFEGUARD:
    Using server-funded model credentials (provider='openrouter' without request.api_key)
    strictly requires reviewer authorization to prevent unauthorized credit consumption.
    """
    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    raw_tasks = storage.get_tasks(run_id, limit=request.sample_size or 100, accepted_only=True)
    if not raw_tasks:
        raise HTTPException(status_code=400, detail="No accepted tasks available in this run to evaluate.")

    tasks = [TaskRecord(**t) for t in raw_tasks]
    answer_keys = storage.get_answer_key_map(run_id)
    run_dir = storage.get_run_dir(run_id)

    # Initialize provider
    provider_type = request.provider.lower()
    provider: BaseVisionProvider

    if provider_type == "mock":
        provider = MockVisionProvider()
    elif provider_type == "openrouter":
        if not request.api_key:
            # Caller wants to use server-funded OPENROUTER_API_KEY
            if not check_reviewer_credentials(x_reviewer_key, authorization):
                raise HTTPException(
                    status_code=403,
                    detail="Reviewer authorization required to use server-funded OpenRouter API credentials. "
                           "Supply 'X-Reviewer-Key' header or provide your own 'api_key' in the request."
                )
            key = os.environ.get("OPENROUTER_API_KEY", "")
        else:
            key = request.api_key

        if not key:
            raise HTTPException(
                status_code=400,
                detail="OpenRouter API key is required for live model evaluation. Provide it in the request or set OPENROUTER_API_KEY."
            )
        provider = OpenRouterVisionProvider(model_id=request.model_id, api_key=key)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: '{request.provider}'. Use 'mock' or 'openrouter'.")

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
        storage.save_evaluation(summary, predictions, status="completed")

        return {
            "evaluation_id": evaluation_id,
            "status": "completed",
            "summary": summary.model_dump(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")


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
