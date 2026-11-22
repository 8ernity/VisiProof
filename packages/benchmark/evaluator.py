"""Multimodal Evaluation Engine and Answer Scoring for Visual Task Factory.

Evaluates vision-language models on generated benchmarks, applies typed scoring,
and strictly enforces that reference answers are NEVER exposed in model prompts.
"""

from __future__ import annotations

import asyncio
import base64
import json
import math
import os
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

from .schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    ModelPrediction,
    TaskRecord,
)


class BaseVisionProvider(ABC):
    """Abstract base class for vision model providers."""

    @abstractmethod
    async def predict(self, image_path: Path, question: str) -> Tuple[str, float, Optional[int], Optional[str]]:
        """Query the model with image and question.

        Returns:
            Tuple of (response_text, latency_ms, tokens, error_message)
        """
        pass


class MockVisionProvider(BaseVisionProvider):
    """Offline test vision provider for testing evaluation workflows without external API keys."""

    def __init__(self, accuracy_rate: float = 0.8, latency_ms: float = 120.0):
        self.model_id = "mock_vision_v1"
        self.accuracy_rate = accuracy_rate
        self.latency_ms = latency_ms

    async def predict(self, image_path: Path, question: str) -> Tuple[str, float, Optional[int], Optional[str]]:
        """Simulate realistic model responses."""
        await asyncio.sleep(0.01)  # Small simulation delay
        q_lower = question.lower()
        if "how many defects" in q_lower or "how many distinct defects" in q_lower:
            ans = "2"
        elif "zone 1" in q_lower or "highlighted" in q_lower:
            ans = "1"
        elif "quadrant" in q_lower:
            ans = "top-left"
        elif "larger surface area" in q_lower or "defect a or defect b" in q_lower:
            ans = "Defect A"
        elif "what type of defect" in q_lower or "defect type" in q_lower:
            ans = "scratch"
        elif "lower half or upper half" in q_lower:
            ans = "upper half"
        elif "minimum value" in q_lower:
            ans = "0"
        elif "danger zone" in q_lower:
            ans = "no"
        elif "exceed the maximum" in q_lower:
            ans = "no; new value 180"
        elif "which bar is" in q_lower or "identify the label" in q_lower or "order" in q_lower:
            ans = "Odie"
        elif "how many" in q_lower:
            ans = "6"
        elif "highest" in q_lower or "lowest" in q_lower:
            ans = "Americas"
        else:
            ans = "Yes"

        return f"Based on the visual evidence, the final answer is: {ans}", self.latency_ms, 45, None


class OpenRouterVisionProvider(BaseVisionProvider):
    """Connects to OpenRouter multimodal API with server-side API key handling and retries."""

    def __init__(self, model_id: str, api_key: Optional[str] = None, timeout_s: float = 30.0, max_retries: int = 3):
        self.model_id = model_id
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    async def predict(self, image_path: Path, question: str) -> Tuple[str, float, Optional[int], Optional[str]]:
        if not self.api_key:
            return "", 0.0, None, "OpenRouter API key is not configured."

        if not image_path.exists():
            return "", 0.0, None, f"Image file not found: {image_path}"

        try:
            with image_path.open("rb") as f:
                b64_data = base64.b64encode(f.read()).decode("utf-8")
        except Exception as e:
            return "", 0.0, None, f"Failed to read image file: {str(e)}"

        data_url = f"data:image/png;base64,{b64_data}"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://github.com/innodata/visual-task-factory",
            "X-Title": "Visual Task Factory",
            "Content-Type": "application/json",
        }

        prompt_text = (
            f"{question}\n\n"
            "Please provide a direct, concise answer. State your final answer clearly on the last line."
        )

        payload = {
            "model": self.model_id,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt_text},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
            "max_tokens": 300,
            "temperature": 0.0,
        }

        # Execute with exponential backoff on rate limits
        last_error = ""
        for attempt in range(self.max_retries):
            t0 = time.time()
            try:
                async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                latency = round((time.time() - t0) * 1000, 2)

                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "")
                        usage = data.get("usage", {}).get("total_tokens")
                        return content, latency, usage, None
                    return "", latency, None, "Empty completion returned by provider."

                if resp.status_code == 429 and attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) * 1.5
                    await asyncio.sleep(wait_time)
                    continue

                last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
            except httpx.TimeoutException:
                last_error = f"Request timed out after {self.timeout_s}s."
            except Exception as e:
                last_error = f"API error: {str(e)}"

            if attempt < self.max_retries - 1:
                await asyncio.sleep(1.0)

        return "", 0.0, None, last_error


def normalize_text(text: str) -> str:
    """Normalize string for robust comparison, stripping harmless formatting and punctuation."""
    if not text:
        return ""
    t = text.strip()
    # Strip markdown bold / italic markers
    t = re.sub(r"^\*+|\*+$", "", t)
    # Strip enclosing quotes
    t = re.sub(r"^[\'\"]+|[\'\"]+$", "", t)
    # Strip trailing period if not part of a decimal
    if t.endswith(".") and not re.search(r"\d+\.$", t):
        t = t[:-1]
    # Collapse multiple spaces
    t = " ".join(t.split())
    return t.lower()


def parse_model_answer(response_text: str, answer_type: str = "string") -> str:
    """Extract candidate final answer from raw model output."""
    if not response_text:
        return ""

    lines = [line.strip() for line in response_text.strip().split("\n") if line.strip()]
    if not lines:
        return ""

    # Check last line for "answer is: X" or "final answer: X"
    last_line = lines[-1]
    patterns = [
        r"(?:the\s+)?final\s+answer(?:\s+is)?[:\s]+(?:\*\*)?([^\*\n]+)(?:\*\*)?",
        r"(?:the\s+)?answer(?:\s+is)?[:\s]+(?:\*\*)?([^\*\n]+)(?:\*\*)?",
        r"therefore,?\s+(?:the\s+answer\s+is\s+)?([^\*\n]+)",
    ]
    for pat in patterns:
        m = re.search(pat, last_line, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip()
            if candidate:
                return candidate

    # Search through whole text if not found in last line
    for line in reversed(lines):
        for pat in patterns:
            m = re.search(pat, line, re.IGNORECASE)
            if m:
                candidate = m.group(1).strip()
                if candidate:
                    return candidate

    # Fallback to last non-empty line
    return last_line.strip()


def _has_negation(tokens: List[str]) -> bool:
    """Check if token list contains explicit negation."""
    negation_words = {
        "not", "no", "never", "neither", "none", "cannot", "can't",
        "isn't", "aren't", "wasn't", "weren't", "won't", "wouldn't",
        "doesn't", "don't", "didn't", "unsafe", "incorrect", "false", "non"
    }
    return any(t in negation_words or t.endswith("n't") for t in tokens)


def _has_disjunction_or_ambiguity(text: str) -> bool:
    """Check if prediction text contains disjunctive, alternative, or ambiguous phrasing."""
    patterns = [
        r"\bor\b",
        r"\beither\b",
        r"\bvs\.?\b",
        r"\bversus\b",
        r"\bmaybe\b",
        r"\bperhaps\b",
        r"\bnot sure\b",
        r"\bcould be\b",
        r"\s+/\s+",
    ]
    for pat in patterns:
        if re.search(pat, text, re.IGNORECASE):
            return True
    return False


def _extract_all_numeric_values(text: str) -> List[float]:
    """Extract all valid numeric values from a string."""
    matches = re.findall(r"[-+]?\d*\.?\d+", text)
    nums: List[float] = []
    for m in matches:
        try:
            nums.append(float(m))
        except ValueError:
            continue
    return nums


def _extract_numeric_value(text: str) -> Optional[float]:
    """Extract a complete isolated numeric value from a string."""
    nums = _extract_all_numeric_values(text)
    if not nums:
        return None
    return nums[-1]


def score_prediction(
    predicted_text: str,
    reference_answer: str,
    answer_type: str = "string",
    scoring_rule: Optional[Dict[str, Any]] = None,
) -> bool:
    """Strict, answer-type-aware benchmark scoring engine.

    Guarantees:
    - Never accepts arbitrary substring containment (e.g. 'not safe' / 'safe' -> False).
    - Never ignores negation words.
    - Never accepts disjunctive/ambiguous multi-answers (e.g. 'Odie or Gore' / 'Odie' -> False).
    - Compares complete parsed final answers.
    - Numbers use strict numerical parsing without prefix/substring confusion (e.g. 100 != 10, '10 or 100' -> False).
    - Numeric tolerance applied ONLY when explicitly requested in scoring_rule.
    - Compound answers verify all required components with matching clause structure.
    """
    if not predicted_text:
        return False

    parsed = parse_model_answer(predicted_text, answer_type)
    norm_pred = normalize_text(parsed)
    norm_ref = normalize_text(reference_answer)

    if not norm_pred or not norm_ref:
        return False

    # 1. Exact normalized match always passes
    if norm_pred == norm_ref:
        return True

    # Check for disjunctions/alternatives: if prediction presents alternatives and reference does not, reject
    if _has_disjunction_or_ambiguity(norm_pred) and not _has_disjunction_or_ambiguity(norm_ref):
        return False

    rule = scoring_rule or {}
    rule_kind = rule.get("kind", "")
    mode = rule.get("mode", "")

    # 2. Boolean Scoring
    boolean_values = {"yes", "no", "true", "false", "safe", "unsafe"}
    is_boolean_context = answer_type == "boolean" or norm_ref in boolean_values

    if is_boolean_context:
        positives = {"yes", "true", "safe", "correct"}
        negatives = {"no", "false", "unsafe", "incorrect", "not safe"}

        pred_tokens = re.findall(r"\b\w+\b", norm_pred)
        pred_has_neg = _has_negation(pred_tokens) or any(t in negatives for t in pred_tokens)
        ref_tokens = re.findall(r"\b\w+\b", norm_ref)
        ref_has_neg = _has_negation(ref_tokens) or any(t in negatives for t in ref_tokens)

        # Contradictory polarities must NEVER match
        if pred_has_neg != ref_has_neg:
            return False

        # If both are negative
        if ref_has_neg:
            if norm_ref in ("no", "false") and any(t in ("no", "false") for t in pred_tokens):
                return True
            if norm_ref in ("unsafe", "not safe") and any(t in ("unsafe", "safe") for t in pred_tokens):
                return True
            return norm_pred == norm_ref

        # If both are positive
        if norm_ref in ("yes", "true") and any(t in ("yes", "true") for t in pred_tokens) and not pred_has_neg:
            return True
        if norm_ref == "safe" and "safe" in pred_tokens and not pred_has_neg:
            return True
        return norm_pred == norm_ref

    # 3. Numeric Scoring (strictly when answer_type is number or rule specifies numeric)
    is_numeric_context = (answer_type == "number") or (rule_kind == "numeric") or (mode == "tolerance")

    if is_numeric_context:
        ref_nums = _extract_all_numeric_values(norm_ref)
        pred_nums = _extract_all_numeric_values(norm_pred)

        if not ref_nums or not pred_nums:
            return False

        # If reference is a single number, prediction must have exactly one unique number
        if len(ref_nums) == 1:
            if len(set(pred_nums)) != 1:
                return False
            val_ref = ref_nums[0]
            val_pred = pred_nums[0]
        elif len(ref_nums) == len(pred_nums):
            val_ref = ref_nums[0]
            val_pred = pred_nums[0]
        else:
            return False

        tol = rule.get("tolerance")
        if tol is not None and mode == "tolerance":
            tol_float = float(tol)
            tol_type = rule.get("tolerance_type", "relative")
            if tol_type == "relative" and val_ref != 0:
                rel_err = abs(val_pred - val_ref) / abs(val_ref)
                return rel_err <= tol_float
            else:
                return abs(val_pred - val_ref) <= tol_float
        else:
            # Exact numeric match
            return abs(val_pred - val_ref) < 1e-9

    # 4. Compound Answers (e.g., 'no; new value 180', 'yes; exceeds threshold by 12')
    if ";" in norm_ref:
        ref_parts = [p.strip() for p in norm_ref.split(";") if p.strip()]
        pred_parts = [p.strip() for p in norm_pred.split(";") if p.strip()]

        # Part count must strictly match. Extra, missing, or contradictory clauses must fail.
        if len(pred_parts) != len(ref_parts):
            return False

        for rp, pp in zip(ref_parts, pred_parts):
            if _has_disjunction_or_ambiguity(pp) and not _has_disjunction_or_ambiguity(rp):
                return False
            rp_nums = _extract_all_numeric_values(rp)
            pp_nums = _extract_all_numeric_values(pp)
            if rp_nums and len(rp_nums) == 1:
                if len(set(pp_nums)) != 1:
                    return False
                if abs(rp_nums[0] - pp_nums[0]) > 1e-9:
                    return False
            else:
                if not score_prediction(pp, rp, answer_type="string"):
                    return False
        return True

    # 5. Categorical / Label / String Scoring
    pred_tokens = re.findall(r"\b\w+\b", norm_pred)
    ref_tokens = re.findall(r"\b\w+\b", norm_ref)

    # Check for negation in prediction when reference does not have it
    if _has_negation(pred_tokens) and not _has_negation(ref_tokens):
        return False
    if _has_negation(ref_tokens) and not _has_negation(pred_tokens):
        return False

    # Exact word match for single-token reference (e.g. 'Odie')
    if len(ref_tokens) == 1:
        single_ref = ref_tokens[0]
        if single_ref not in pred_tokens:
            return False
        # Filter out common filler/stop words to inspect substantive words
        filler_words = {
            "the", "a", "an", "is", "are", "was", "were", "answer", "final",
            "label", "category", "bar", "mark", "column", "row", "item",
            "value", "displayed", "selected", "it", "to", "be", "this", "that"
        }
        substantive = [t for t in pred_tokens if t not in filler_words and not t.isdigit()]
        # If model gave multiple competing substantive words (e.g. 'Odie Gore', 'Odie or Gore')
        if len(substantive) > 1 and set(substantive) != {single_ref}:
            return False
        return True

    # Multi-token string (e.g. 'upper half')
    if norm_ref in norm_pred:
        match_idx = norm_pred.find(norm_ref)
        preceding = norm_pred[:match_idx].strip().split()
        if preceding and _has_negation(preceding):
            return False
        if "upper" in norm_ref and "lower" in norm_pred:
            return False
        if "lower" in norm_ref and "upper" in norm_pred:
            return False
        if len(norm_pred) <= len(norm_ref) + 30:
            return True

    return False


class MultimodalEvaluator:
    """Coordinates execution of evaluation jobs across tasks."""

    def __init__(self, provider: BaseVisionProvider):
        self.provider = provider

    async def evaluate_task(
        self,
        evaluation_id: str,
        task: TaskRecord,
        answer_key: AnswerKeyRecord,
        base_dir: Path,
    ) -> ModelPrediction:
        """Evaluate a single task against the configured vision provider."""
        img_full_path = base_dir / task.image_path

        # Send request to provider (NEVER pass answer key)
        resp_text, latency, tokens, err = await self.provider.predict(
            image_path=img_full_path,
            question=task.question,
        )

        model_id = getattr(self.provider, "model_id", "vision_model")

        if err:
            # API failure: must be recorded as 'failed', NEVER as incorrect
            return ModelPrediction(
                evaluation_id=evaluation_id,
                task_id=task.task_id,
                model_id=model_id,
                response_text="",
                parsed_answer=None,
                status="failed",
                latency_ms=latency,
                tokens=None,
                scoring_rule_version="v2_strict",
                correct=None,
                error_message=err,
            )

        # Parse and score
        parsed = parse_model_answer(resp_text, task.answer_type)
        is_correct = score_prediction(
            predicted_text=resp_text,
            reference_answer=answer_key.reference_answer,
            answer_type=task.answer_type,
            scoring_rule=answer_key.scoring_rule,
        )

        return ModelPrediction(
            evaluation_id=evaluation_id,
            task_id=task.task_id,
            model_id=model_id,
            response_text=resp_text,
            parsed_answer=parsed,
            status="succeeded",
            latency_ms=latency,
            tokens=tokens,
            scoring_rule_version="v2_strict",
            correct=is_correct,
            error_message=None,
        )

    async def evaluate_batch(
        self,
        evaluation_id: str,
        run_id: str,
        tasks: List[TaskRecord],
        answer_keys: Dict[str, AnswerKeyRecord],
        base_dir: Path,
    ) -> Tuple[EvaluationSummary, List[ModelPrediction]]:
        """Run batch evaluation over tasks and calculate statistical summary."""
        predictions: List[ModelPrediction] = []

        difficulty_stats: Dict[str, Dict[str, int]] = {}
        task_type_stats: Dict[str, Dict[str, int]] = {}

        for task in tasks:
            if task.task_id not in answer_keys:
                continue

            ans_key = answer_keys[task.task_id]
            pred = await self.evaluate_task(evaluation_id, task, ans_key, base_dir)
            predictions.append(pred)

            diff_key = f"Level {task.difficulty}"
            if diff_key not in difficulty_stats:
                difficulty_stats[diff_key] = {"total": 0, "correct": 0, "failed": 0}
            difficulty_stats[diff_key]["total"] += 1

            ttype_key = task.task_type
            if ttype_key not in task_type_stats:
                task_type_stats[ttype_key] = {"total": 0, "correct": 0, "failed": 0}
            task_type_stats[ttype_key]["total"] += 1

            if pred.status == "succeeded":
                if pred.correct is True:
                    difficulty_stats[diff_key]["correct"] += 1
                    task_type_stats[ttype_key]["correct"] += 1
            else:
                difficulty_stats[diff_key]["failed"] += 1
                task_type_stats[ttype_key]["failed"] += 1

        total_tasks = len(tasks)
        successful = sum(1 for p in predictions if p.status == "succeeded")
        failed = sum(1 for p in predictions if p.status == "failed")
        correct = sum(1 for p in predictions if p.correct is True)
        incorrect = sum(1 for p in predictions if p.correct is False and p.status == "succeeded")

        # When 0 requests succeed, accuracy is None (unavailable/unevaluated), NEVER 0.0%
        accuracy = round(correct / successful, 4) if successful > 0 else None

        # Calculate percentage accuracy in breakdowns
        diff_breakdown: Dict[str, Dict[str, Any]] = {}
        for k, v in difficulty_stats.items():
            succ = v["total"] - v["failed"]
            acc = round(v["correct"] / succ, 4) if succ > 0 else None
            diff_breakdown[k] = {
                "total": v["total"],
                "correct": v["correct"],
                "failed": v["failed"],
                "accuracy": acc,
            }

        type_breakdown: Dict[str, Dict[str, Any]] = {}
        for k, v in task_type_stats.items():
            succ = v["total"] - v["failed"]
            acc = round(v["correct"] / succ, 4) if succ > 0 else None
            type_breakdown[k] = {
                "total": v["total"],
                "correct": v["correct"],
                "failed": v["failed"],
                "accuracy": acc,
            }

        is_mock = isinstance(self.provider, MockVisionProvider)
        model_id = getattr(self.provider, "model_id", "vision_model")

        summary = EvaluationSummary(
            evaluation_id=evaluation_id,
            run_id=run_id,
            model_id=model_id,
            is_mock=is_mock,
            total_tasks=total_tasks,
            evaluated_tasks=len(predictions),
            successful_requests=successful,
            failed_requests=failed,
            correct_count=correct,
            incorrect_count=incorrect,
            accuracy=accuracy,
            difficulty_breakdown=diff_breakdown,
            task_type_breakdown=type_breakdown,
        )

        return summary, predictions
