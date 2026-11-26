"""Synchronous durable evaluation execution with explicit recovery and fenced writes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Dict, List

from .evaluator import MultimodalEvaluator, task_request_provenance
from .schemas import AnswerKeyRecord, EvaluationCheckpointPlan, TaskRecord, public_task_set_sha256
from .storage import BenchmarkStorage, EvaluationConflict


def scoring_fingerprint(answer: AnswerKeyRecord) -> str:
    """Private fingerprint: neither this value nor its inputs belong in public API records."""
    value = {"answer_key": answer.model_dump(), "scoring_rule_version": "v2_strict"}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def build_checkpoint_plan(tasks: List[TaskRecord], answers: Dict[str, AnswerKeyRecord], base_dir: Path) -> List[EvaluationCheckpointPlan]:
    plan = []
    for task in tasks:
        evidence = task_request_provenance(task, base_dir)
        if not evidence["image_sha256"] or evidence["image_sha256"] != task.image_sha256 or task.task_id not in answers:
            raise EvaluationConflict("An accepted task's image changed or its scoring key is unavailable.")
        plan.append(EvaluationCheckpointPlan(task=task.to_public_safe(), **evidence,
                                             scoring_sha256=scoring_fingerprint(answers[task.task_id])))
    return plan


def validate_checkpoint_inputs(storage: BenchmarkStorage, evaluation: dict, checkpoint: dict) -> AnswerKeyRecord:
    task = TaskRecord.model_validate_json(checkpoint["public_task_json"])
    current_record = storage.get_task_by_id(evaluation["run_id"], task.task_id)
    answer = storage.get_answer_key_map(evaluation["run_id"]).get(task.task_id)
    if not current_record or current_record["validation_status"] != "accepted" or not answer:
        raise EvaluationConflict("A frozen task is no longer accepted or its scoring key is unavailable.")
    current = TaskRecord(**current_record)
    actual = task_request_provenance(task, storage.get_run_dir(evaluation["run_id"]))
    if (public_task_set_sha256([task]) != public_task_set_sha256([current])
        or checkpoint["image_sha256"] != task.image_sha256
        or any(actual.get(field) != checkpoint[field] for field in ("image_sha256", "prompt_sha256"))
        or scoring_fingerprint(answer) != checkpoint["scoring_sha256"]):
        raise EvaluationConflict("The frozen public input, acceptance status or scoring key changed.")
    return answer


class CheckpointEvaluationRunner:
    def __init__(self, storage: BenchmarkStorage, evaluator: MultimodalEvaluator):
        self.storage, self.evaluator = storage, evaluator

    async def run(self, evaluation_id: str) -> dict:
        evaluation = self.storage.get_evaluation(evaluation_id)
        if not evaluation or not evaluation["checkpoint_version"]:
            raise EvaluationConflict("The evaluation has no durable execution plan.")
        if (evaluation["provider_id"], evaluation["model_id"]) != (
            self.evaluator.provider.provider_id, self.evaluator.provider.model_id):
            raise EvaluationConflict("The worker provider does not match the frozen evaluation.")
        for checkpoint in self.storage.get_evaluation_plan(evaluation_id):
            validate_checkpoint_inputs(self.storage, evaluation, checkpoint)
        lease = self.storage.acquire_evaluation_lease(evaluation_id)
        token, epoch = lease["lease_token"], lease["lease_epoch"]
        try:
            for checkpoint in self.storage.get_evaluation_plan(evaluation_id):
                if checkpoint["state"] != "pending":
                    continue
                answer = validate_checkpoint_inputs(self.storage, evaluation, checkpoint)
                claimed = self.storage.claim_next_evaluation_task(evaluation_id, token, epoch)
                if not claimed or claimed["task_id"] != checkpoint["task_id"]:
                    raise EvaluationConflict("The next pending task changed before dispatch.")
                task = TaskRecord.model_validate_json(claimed["public_task_json"])
                prediction = await self.evaluator.evaluate_task(evaluation_id, task, answer,
                    self.storage.get_run_dir(evaluation["run_id"]))
                self.storage.complete_evaluation_task(evaluation_id, task.task_id, prediction, token, epoch)
            self.storage.finish_evaluation(evaluation_id, token, epoch)
        except BaseException:
            # An in-flight request may have been charged; never silently replay it.
            try:
                self.storage.interrupt_evaluation(evaluation_id, token, epoch)
            except Exception:
                # If storage or ownership is unavailable, expiry recovery classifies the claim.
                pass
            raise
        return self.storage.get_evaluation(evaluation_id)
