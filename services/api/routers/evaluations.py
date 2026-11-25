"""Durable evaluation submission, read-only reconciliation, and explicit recovery."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from packages.benchmark.evaluator import (BaseVisionProvider, DEFAULT_MODEL_IDS, MockVisionProvider,
    MultimodalEvaluator, OpenAIVisionProvider, OpenRouterVisionProvider, GroqVisionProvider, task_request_provenance)
from packages.benchmark.evaluation_runner import (CheckpointEvaluationRunner, build_checkpoint_plan, validate_checkpoint_inputs)
from packages.benchmark.schemas import EvaluationSummary, TaskRecord, public_task_set_sha256
from packages.benchmark.storage import BenchmarkStorage, EvaluationConflict
from services.api.config import settings
from services.api.dependencies import check_reviewer_credentials

router = APIRouter(tags=["Evaluations"])
storage = BenchmarkStorage(db_path=settings.db_path, data_dir=settings.data_dir)


class EvaluationRequest(BaseModel):
    model_id: Optional[str] = Field(default=None, min_length=1)
    provider: str = "mock"
    api_key: Optional[str] = Field(default=None, description="Never stored or logged")
    sample_size: Optional[int] = Field(default=None, ge=1, le=100)
    client_request_id: Optional[str] = Field(default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
    retry_failed_from: Optional[str] = None
    retry_uncertain_from: Optional[str] = None
    expected_retry_count: Optional[int] = Field(default=None, ge=1, le=100, strict=True)
    confirmed: bool = False
    acknowledge_duplicate_charge: bool = False


class ResumeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: bool = False
    api_key: Optional[str] = Field(default=None, description="Never stored or logged")


def request_fingerprint(run_id: str, request: EvaluationRequest, provider_id: str, model_id: str) -> str:
    """Hash execution intent, excluding credentials and idempotency identifiers."""
    retry = request.retry_failed_from or request.retry_uncertain_from
    normalized = {"run_id": run_id, "provider_id": provider_id, "model_id": model_id,
        "sample_size": request.sample_size if retry else request.sample_size or 100,
        "retry_failed_from": request.retry_failed_from, "retry_uncertain_from": request.retry_uncertain_from,
        "acknowledge_duplicate_charge": bool(request.retry_uncertain_from and request.acknowledge_duplicate_charge)}
    if request.expected_retry_count is not None:
        normalized["expected_retry_count"] = request.expected_retry_count
    return hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def initialized_provider(provider_id: str, model_id: str, api_key: Optional[str], reviewer_key, authorization) -> BaseVisionProvider:
    if provider_id == "mock":
        return MockVisionProvider()
    provider_classes = {"openrouter": OpenRouterVisionProvider, "openai": OpenAIVisionProvider, "groq": GroqVisionProvider}
    if provider_id not in provider_classes:
        raise HTTPException(status_code=400, detail="Unsupported provider. Use 'mock', 'openrouter', 'openai', or 'groq'.")
    provider_class = provider_classes[provider_id]
    if not api_key:
        if not check_reviewer_credentials(reviewer_key, authorization):
            raise HTTPException(status_code=403, detail=f"Reviewer authorization required to use server-funded {provider_class.provider_name} API credentials. "
                "Supply 'X-Reviewer-Key' header or provide your own 'api_key' in the request.")
        key = os.environ.get(provider_class.api_key_env, "").strip()
    else:
        key = api_key.strip()
    if not key:
        raise HTTPException(status_code=400, detail=f"{provider_class.provider_name} API key is required for live model evaluation. "
            f"Provide it in the request or set {provider_class.api_key_env}.")
    return provider_class(model_id=model_id, api_key=key)


def evaluation_response(record: dict, *, replayed=False) -> dict:
    return {"evaluation_id": record["evaluation_id"], "status": record["status"],
            "summary": {key: value for key, value in record.items() if key != "predictions"}, "replayed": replayed}


async def execute_plan(evaluation_id: str, provider: BaseVisionProvider) -> dict:
    try:
        result = await CheckpointEvaluationRunner(storage, MultimodalEvaluator(provider)).run(evaluation_id)
        return evaluation_response(result)
    except EvaluationConflict as error:
        raise HTTPException(status_code=409, detail=str(error))
    except Exception:
        raise HTTPException(status_code=500, detail="Evaluation interrupted; committed progress is retained for explicit recovery.")


def retry_tasks(run_id: str, request: EvaluationRequest, provider_id: str, model_id: str, tasks: List[TaskRecord]):
    parent_id = request.retry_failed_from or request.retry_uncertain_from
    if not parent_id:
        return tasks, None, None
    if request.sample_size is not None:
        raise HTTPException(status_code=400, detail="A retry cannot specify sample_size.")
    parent = storage.get_evaluation(parent_id)
    if not parent or parent["run_id"] != run_id:
        raise HTTPException(status_code=404, detail="Retry source evaluation was not found in this run.")
    if (parent["provider_id"], parent["model_id"]) != (provider_id, model_id):
        raise HTTPException(status_code=409, detail="Retry requires the original provider and model.")
    if parent.get("execution") and parent["execution"]["lease_active"]:
        raise HTTPException(status_code=409, detail="The source evaluation is still running.")
    kind = "uncertain" if request.retry_uncertain_from else "failed"
    current = {task.task_id: task for task in tasks}
    original_ids = parent["provenance"].get("task_ids", [])
    if not original_ids or any(task_id not in current for task_id in original_ids):
        raise HTTPException(status_code=409, detail="The source dataset is unavailable or no longer accepted.")
    if public_task_set_sha256([current[task_id] for task_id in original_ids]) != parent["provenance"].get("task_set_sha256"):
        raise HTTPException(status_code=409, detail="The source dataset changed or lacks verifiable provenance.")
    if parent["checkpoint_version"]:
        checkpoints = storage.get_evaluation_plan(parent_id)
        if any(checkpoint["state"] == "in_flight" for checkpoint in checkpoints):
            raise HTTPException(status_code=409, detail="Recover the interrupted source evaluation before retrying uncertain requests.")
        try:
            for checkpoint in checkpoints:
                validate_checkpoint_inputs(storage, parent, checkpoint)
        except EvaluationConflict as error:
            raise HTTPException(status_code=409, detail=str(error))
        failed = {prediction["task_id"] for prediction in parent["predictions"] if prediction["status"] == "failed"}
        candidates = [checkpoint for checkpoint in checkpoints if checkpoint["state"] == "uncertain"] if kind == "uncertain" else [
            checkpoint for checkpoint in checkpoints if checkpoint["state"] == "completed" and checkpoint["task_id"] in failed]
        eligible = [checkpoint for checkpoint in candidates if checkpoint["retry_evaluation_id"] is None]
        if candidates and not eligible:
            raise HTTPException(status_code=409, detail="These source tasks already belong to a retry evaluation.")
        selected_ids = {checkpoint["task_id"] for checkpoint in eligible}
    else:
        if kind == "uncertain":
            raise HTTPException(status_code=409, detail="Legacy evaluations do not have durable uncertain checkpoints.")
        selected_ids = {prediction["task_id"] for prediction in parent["predictions"] if prediction["status"] == "failed"}
        for prediction in parent["predictions"]:
            task = current.get(prediction["task_id"])
            actual = task_request_provenance(task, storage.get_run_dir(run_id)) if task else {}
            if not actual.get("image_sha256") or any(actual.get(field) != prediction.get("provenance", {}).get(field)
                for field in ("image_sha256", "prompt_sha256")):
                raise HTTPException(status_code=409, detail="The source public image or prompt changed or cannot be verified.")
    if request.expected_retry_count is not None and len(selected_ids) != request.expected_retry_count:
        raise HTTPException(status_code=409, detail="The retryable task count changed. Review and confirm the current count before retrying.")
    if not selected_ids:
        raise HTTPException(status_code=400, detail=f"The source evaluation has no {kind} requests to retry.")
    return [task for task in tasks if task.task_id in selected_ids], parent, kind


@router.post("/api/v1/runs/{run_id}/evaluations", response_model=Dict[str, Any])
async def create_evaluation(run_id: str, request: EvaluationRequest,
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"), authorization: Optional[str] = Header(None, alias="Authorization")):
    provider_id = request.provider.lower()
    if provider_id not in DEFAULT_MODEL_IDS:
        raise HTTPException(status_code=400, detail="Unsupported provider. Use 'mock', 'openrouter', 'openai', or 'groq'.")
    model_id = request.model_id or DEFAULT_MODEL_IDS[provider_id]
    if request.retry_failed_from and request.retry_uncertain_from:
        raise HTTPException(status_code=400, detail="Choose either failed or uncertain retry, not both.")
    if request.retry_uncertain_from and not (request.confirmed and request.acknowledge_duplicate_charge and request.client_request_id):
        raise HTTPException(status_code=400, detail="Uncertain retry requires confirmation, duplicate-charge acknowledgement and a new client_request_id.")
    request.client_request_id = request.client_request_id or str(uuid.uuid4())
    fingerprint = request_fingerprint(run_id, request, provider_id, model_id)
    try:
        existing = storage.get_evaluation_by_client_request_id(request.client_request_id, fingerprint) if request.client_request_id else None
    except EvaluationConflict as error:
        raise HTTPException(status_code=409, detail=str(error))
    if existing:
        return evaluation_response(existing, replayed=True)
    run_meta = storage.get_run(run_id)
    if not run_meta:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    limit = 100 if request.retry_failed_from or request.retry_uncertain_from else request.sample_size or 100
    tasks = [TaskRecord(**task) for task in storage.get_tasks(run_id, limit=limit, accepted_only=True)]
    if not tasks:
        raise HTTPException(status_code=400, detail="No accepted tasks available in this run to evaluate.")
    tasks, parent, retry_kind = retry_tasks(run_id, request, provider_id, model_id, tasks)
    provider = initialized_provider(provider_id, model_id, request.api_key, x_reviewer_key, authorization)
    try:
        plan = build_checkpoint_plan(tasks, storage.get_answer_key_map(run_id), storage.get_run_dir(run_id))
        evaluation_id = f"eval_{uuid.uuid4().hex[:12]}"
        provenance = {"source": "evaluation_engine", "requested_model_id": model_id, "request_policy": "one_attempt_per_task",
            "dataset_sha256": run_meta.get("dataset_sha256"), "dataset_version": run_meta.get("dataset_version"),
            "generator_version": run_meta["pipeline_version"], "generation_seed": run_meta["config"].get("seed")}
        if parent:
            provenance[f"retry_{retry_kind}_from"] = parent["evaluation_id"]
            if retry_kind == "uncertain":
                provenance["duplicate_charge_acknowledged"] = True
        summary = EvaluationSummary(evaluation_id=evaluation_id, run_id=run_id, model_id=provider.model_id,
            provider_id=provider.provider_id, is_mock=isinstance(provider, MockVisionProvider), provenance=provenance)
        created = storage.create_checkpointed_evaluation(summary, plan, request.client_request_id, fingerprint,
            retry_parent_id=parent["evaluation_id"] if parent else None, retry_kind=retry_kind,
            expected_retry_count=request.expected_retry_count)
    except EvaluationConflict as error:
        raise HTTPException(status_code=409, detail=str(error))
    except Exception:
        raise HTTPException(status_code=500, detail="The evaluation plan could not be persisted; no new requests were dispatched.")
    if not created["created"]:
        return evaluation_response(storage.get_evaluation(created["evaluation_id"]), replayed=True)
    return await execute_plan(created["evaluation_id"], provider)


@router.get("/api/v1/evaluation-requests/{client_request_id}", response_model=Dict[str, Any])
async def get_evaluation_request(client_request_id: str):
    record = storage.get_evaluation_by_client_request_id(client_request_id)
    if not record:
        raise HTTPException(status_code=404, detail="The evaluation request was not found.")
    return record


@router.post("/api/v1/evaluations/{evaluation_id}/resume", response_model=Dict[str, Any])
async def resume_evaluation(evaluation_id: str, request: ResumeRequest,
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"), authorization: Optional[str] = Header(None, alias="Authorization")):
    if not request.confirmed:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to recover this evaluation.")
    record = storage.get_evaluation(evaluation_id)
    if not record:
        raise HTTPException(status_code=404, detail="The evaluation was not found.")
    if not record["checkpoint_version"]:
        raise HTTPException(status_code=409, detail="Legacy evaluations have no durable plan to resume.")
    if record["execution"]["lease_active"]:
        raise HTTPException(status_code=409, detail="Another worker owns the active evaluation lease.")
    if not record["resume_available"]:
        return evaluation_response(record)
    provider = initialized_provider(record["provider_id"], record["model_id"], request.api_key, x_reviewer_key, authorization)
    return await execute_plan(evaluation_id, provider)


@router.get("/api/v1/evaluations/{evaluation_id}", response_model=Dict[str, Any])
async def get_evaluation_details(evaluation_id: str):
    data = storage.get_evaluation(evaluation_id)
    if not data:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    return data


@router.get("/api/v1/runs/{run_id}/evaluations", response_model=List[Dict[str, Any]])
async def list_run_evaluations(run_id: str):
    if not storage.get_run(run_id):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return storage.list_evaluations_for_run(run_id)
