"""Multimodal Evaluation Engine and Answer Scoring for Visual Task Factory.

Evaluates vision-language models on generated benchmarks, applies typed scoring,
and strictly enforces that reference answers are NEVER exposed in model prompts.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import math
import os
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    ModelPrediction,
    TaskRecord,
    public_task_set_sha256,
)

DEFAULT_MODEL_IDS = {
    "mock": "mock_vision_v1",
    "openrouter": "google/gemini-2.5-flash",
    "openai": "gpt-6-luna",
    "groq": "qwen/qwen3.8-27b",
    "gemini": "gemini-3.8-flash",
}


def vision_prompt(question: str) -> str:
    return (
        f"{question}\n\n"
        "Respond concisely without step-by-step explanation. "
        "Return only the requested JSON object if a JSON format is specified, "
        "otherwise state your final answer clearly on the last line."
    )


def public_question(task: TaskRecord) -> str:
    return task.question + ("\n\nOptions:\n" + "\n".join(task.options) if task.options else "")


def select_evaluation_tasks(
    accepted_tasks: List[TaskRecord],
    sample_size: int,
) -> Tuple[List[TaskRecord], Dict[str, Any]]:
    """Deterministically select a balanced, distinct-image-prioritized subset of accepted tasks."""
    ordered = sorted(accepted_tasks, key=lambda t: t.task_id)
    if sample_size <= 0 or not ordered:
        return [], {
            "sampling_method": "stratified_image_balanced_v1",
            "requested_sample_size": sample_size,
            "available_accepted_tasks": len(ordered),
            "selected_count": 0,
            "distinct_images_selected": 0,
            "distinct_images_available": 0,
            "fully_balanced": False,
            "balance_note": "No accepted tasks available for sampling.",
        }

    all_images = {t.image_id or t.image_path or t.task_id for t in ordered}
    all_categories = {t.task_type for t in ordered}
    all_difficulties = {t.difficulty for t in ordered}

    if sample_size >= len(ordered):
        selected = ordered
        sampling_method = "full_accepted_set"
    else:
        sampling_method = "stratified_image_balanced_v1"
        remaining = list(ordered)
        selected = []
        image_counts: Dict[str, int] = {}
        cat_counts_sel: Dict[str, int] = {}
        diff_counts_sel: Dict[int, int] = {}
        fam_counts_sel: Dict[str, int] = {}

        while len(selected) < sample_size and remaining:
            best_idx = min(
                range(len(remaining)),
                key=lambda idx: (
                    image_counts.get(remaining[idx].image_id or remaining[idx].image_path or remaining[idx].task_id, 0),
                    cat_counts_sel.get(remaining[idx].task_type, 0),
                    diff_counts_sel.get(remaining[idx].difficulty, 0),
                    fam_counts_sel.get(remaining[idx].family, 0),
                    remaining[idx].task_id,
                ),
            )
            chosen = remaining.pop(best_idx)
            selected.append(chosen)
            img_key = chosen.image_id or chosen.image_path or chosen.task_id
            image_counts[img_key] = image_counts.get(img_key, 0) + 1
            cat_counts_sel[chosen.task_type] = cat_counts_sel.get(chosen.task_type, 0) + 1
            diff_counts_sel[chosen.difficulty] = diff_counts_sel.get(chosen.difficulty, 0) + 1
            fam_counts_sel[chosen.family] = fam_counts_sel.get(chosen.family, 0) + 1

        selected.sort(key=lambda t: t.task_id)

    selected_images = {t.image_id or t.image_path or t.task_id for t in selected}
    cat_counts: Dict[str, int] = {}
    diff_counts: Dict[str, int] = {}
    for t in selected:
        cat_counts[t.task_type] = cat_counts.get(t.task_type, 0) + 1
        diff_counts[str(t.difficulty)] = diff_counts.get(str(t.difficulty), 0) + 1

    limitations: List[str] = []
    if len(selected_images) < len(selected):
        limitations.append(
            f"Shared source images reused ({len(selected_images)} distinct images across {len(selected)} tasks)"
        )
    if len(cat_counts) < len(all_categories):
        limitations.append("Sample size smaller than available category coverage")
    if len(diff_counts) < len(all_difficulties):
        limitations.append("Sample size smaller than available difficulty coverage")
    if cat_counts and max(cat_counts.values()) - min(cat_counts.values()) > 1:
        limitations.append("Available accepted pool has uneven category counts")

    metadata = {
        "sampling_method": sampling_method,
        "requested_sample_size": sample_size,
        "available_accepted_tasks": len(ordered),
        "selected_count": len(selected),
        "distinct_images_selected": len(selected_images),
        "distinct_images_available": len(all_images),
        "task_type_counts": cat_counts,
        "difficulty_counts": diff_counts,
        "fully_balanced": len(limitations) == 0,
        "balance_note": (
            "Balanced across distinct images, categories, and difficulties."
            if not limitations
            else "; ".join(limitations)
        ),
    }
    return selected, metadata


def task_request_provenance(task: TaskRecord, base_dir: Path) -> Dict[str, Any]:
    """Hash the actual bytes and public prompt, never answer keys or private geometry."""
    try:
        image_hash = hashlib.sha256((base_dir / task.image_path).read_bytes()).hexdigest()
    except OSError:
        image_hash = None
    return {"image_sha256": image_hash,
            "prompt_sha256": hashlib.sha256(vision_prompt(public_question(task)).encode("utf-8")).hexdigest()}


def _safe_http_error_detail(resp: httpx.Response, provider_name: str, api_key: str) -> str:
    msg = ""
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                msg = str(err.get("message") or "").strip()
            elif isinstance(err, str):
                msg = err.strip()
            elif isinstance(payload.get("message"), str):
                msg = payload["message"].strip()
    except Exception:
        msg = ""
    if msg:
        if api_key:
            msg = msg.replace(api_key, "[REDACTED]")
        msg = " ".join(msg.split())[:180]
        return f"HTTP {resp.status_code}: {provider_name} request failed — {msg}"
    return f"HTTP {resp.status_code}: {provider_name} request failed."


def failure_category(error: str) -> str:
    lowered = error.lower()
    if "timed out" in lowered or "timeout" in lowered:
        return "timeout"
    if "http 429" in lowered:
        return "rate_limit"
    if "http 401" in lowered or "http 403" in lowered or "key is not configured" in lowered:
        return "authentication"
    if "http " in lowered:
        return "http_error"
    if "response" in lowered or "completion" in lowered:
        return "invalid_response"
    if "image file" in lowered:
        return "image_unavailable"
    return "provider_error"


class BaseVisionProvider(ABC):
    """Abstract base class for vision model providers."""

    provider_id = "unknown"

    @abstractmethod
    async def predict(self, image_path: Path, question: str) -> Tuple[str, float, Optional[int], Optional[str]]:
        """Query the model with image and question.

        Returns:
            Tuple of (response_text, latency_ms, tokens, error_message)
        """
        pass


class MockVisionProvider(BaseVisionProvider):
    """Offline test vision provider for testing evaluation workflows without external API keys."""

    provider_id = "mock"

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


class _ChatCompletionsVisionProvider(BaseVisionProvider):
    """Shared public message and response handling for fixed provider HTTP transports."""

    def __init__(self, model_id: str, api_key: Optional[str] = None, timeout_s: float = 30.0, max_retries: int = 1):
        self.model_id = model_id
        self.api_key = (api_key if api_key is not None else os.environ.get(self.api_key_env, "")).strip()
        self.timeout_s = min(max(timeout_s, 0.01), 120.0)
        self.max_retries = 1  # Keep the constructor argument compatible; automatic paid retries are disabled.

    async def predict(self, image_path: Path, question: str) -> Tuple[str, float, Optional[int], Optional[str]]:
        self.last_request_metadata = {"transport_attempts": 0}
        if not self.api_key:
            return "", 0.0, None, f"{self.provider_name} API key is not configured."

        if not image_path.exists():
            return "", 0.0, None, "Image file not found."

        try:
            with image_path.open("rb") as f:
                image_bytes = f.read()
                b64_data = base64.b64encode(image_bytes).decode("utf-8")
        except OSError:
            return "", 0.0, None, "Failed to read image file."

        data_url = f"data:image/png;base64,{b64_data}"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.provider_id == "openrouter":
            headers.update({"HTTP-Referer": "https://github.com/8ernity/VisiProof", "X-Title": "VisiProof AI"})

        prompt_text = vision_prompt(question)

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
            **self.request_parameters(),
        }
        self.last_request_metadata.update({
            "image_sha256": hashlib.sha256(image_bytes).hexdigest(),
            "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
        })

        started = time.perf_counter()
        self.last_request_metadata["transport_attempts"] = 1
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post(self.endpoint, headers=headers, json=payload)
            latency = round((time.perf_counter() - started) * 1000, 2)
            self.last_request_metadata["http_status"] = resp.status_code
            if resp.status_code != 200:
                return "", latency, None, _safe_http_error_detail(resp, self.provider_name, self.api_key)
            try:
                data = resp.json()
                choice = data["choices"][0]
                message = choice["message"]
                content = message.get("content")
                reasoning = message.get("reasoning") or message.get("reasoning_content")
                finish_reason = choice.get("finish_reason")
                tokens = data.get("usage", {}).get("total_tokens")
                returned_model = data.get("model")
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                return "", latency, None, "Invalid response returned by provider."
            if (isinstance(returned_model, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,199}", returned_model)
                and returned_model != self.api_key and not returned_model.startswith("sk-")):
                self.last_request_metadata["returned_model_id"] = returned_model
            if not isinstance(content, str) or not content.strip():
                if isinstance(reasoning, str) and reasoning.strip():
                    return (
                        "",
                        latency,
                        tokens if type(tokens) is int and tokens >= 0 else None,
                        f"Model spent its output budget on internal reasoning before producing a final answer (finish_reason={finish_reason or 'unknown'}). Use a direct non-reasoning model or provider with larger reasoning budget.",
                    )
                return "", latency, None, "Empty or non-text response returned by provider."
            return content, latency, tokens if type(tokens) is int and tokens >= 0 else None, None
        except httpx.TimeoutException:
            error = f"Request timed out after {self.timeout_s}s."
        except Exception:
            error = f"{self.provider_name} transport request failed."
        return "", round((time.perf_counter() - started) * 1000, 2), None, error


class OpenRouterVisionProvider(_ChatCompletionsVisionProvider):
    """One request to OpenRouter, with its own credential and no fallback."""

    provider_id = "openrouter"
    provider_name = "OpenRouter"
    api_key_env = "OPENROUTER_API_KEY"
    endpoint = "https://openrouter.ai/api/v1/chat/completions"

    def request_parameters(self) -> Dict[str, Any]:
        return {"max_tokens": 300, "temperature": 0.0, "provider": {"allow_fallbacks": False}}


class OpenAIVisionProvider(_ChatCompletionsVisionProvider):
    """One direct OpenAI request, using a separate credential and endpoint."""

    provider_id = "openai"
    provider_name = "OpenAI"
    api_key_env = "OPENAI_API_KEY"
    endpoint = "https://api.openai.com/v1/chat/completions"

    def request_parameters(self) -> Dict[str, Any]:
        return {"max_completion_tokens": 300, "reasoning_effort": "none"}


class GroqVisionProvider(_ChatCompletionsVisionProvider):
    """Direct Groq vision transport; account plan determines billing and limits."""

    provider_id = "groq"
    provider_name = "Groq"
    api_key_env = "GROQ_API_KEY"
    endpoint = "https://api.groq.com/openai/v1/chat/completions"

    def request_parameters(self) -> Dict[str, Any]:
        return {"max_completion_tokens": 300, "reasoning_effort": "none", "temperature": 0.0,
                "service_tier": "on_demand"}


class GeminiVisionProvider(_ChatCompletionsVisionProvider):
    """Direct Google Gemini vision transport supporting AI Studio OpenAI-compat and native AQ. auth keys."""

    provider_id = "gemini"
    provider_name = "Google Gemini"
    api_key_env = "GEMINI_API_KEY"
    endpoint = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    ai_studio_native_base = "https://generativelanguage.googleapis.com/v1beta/models"

    def request_parameters(self) -> Dict[str, Any]:
        # Gemini counts thinking tokens inside max_completion_tokens; Pro models do not allow reasoning_effort='none'.
        effort = "low" if "pro" in self.model_id.lower() else "none"
        return {"max_completion_tokens": 1500, "reasoning_effort": effort, "temperature": 0.0}

    async def predict(self, image_path: Path, question: str) -> Tuple[str, float, Optional[int], Optional[str]]:
        if not self.api_key.startswith("AQ."):
            return await super().predict(image_path, question)

        self.last_request_metadata = {"transport_attempts": 0}
        if not self.api_key:
            return "", 0.0, None, f"{self.provider_name} API key is not configured."
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", self.model_id):
            return "", 0.0, None, "Invalid Gemini model identifier."
        if not image_path.exists():
            return "", 0.0, None, "Image file not found."
        try:
            with image_path.open("rb") as f:
                image_bytes = f.read()
                b64_data = base64.b64encode(image_bytes).decode("utf-8")
        except OSError:
            return "", 0.0, None, "Failed to read image file."

        prompt_text = vision_prompt(question)
        gen_config: Dict[str, Any] = {"temperature": 0.0, "maxOutputTokens": 1500}
        if "2.5" in self.model_id:
            gen_config["thinkingConfig"] = {
                "thinkingBudget": 1024 if "pro" in self.model_id.lower() else 0,
            }

        payload = {
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": prompt_text},
                    {"inlineData": {"mimeType": "image/png", "data": b64_data}},
                ],
            }],
            "generationConfig": gen_config,
        }
        url = f"{self.ai_studio_native_base}/{self.model_id}:generateContent"
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        self.last_request_metadata.update({
            "image_sha256": hashlib.sha256(image_bytes).hexdigest(),
            "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
        })

        started = time.perf_counter()
        self.last_request_metadata["transport_attempts"] = 1
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post(url, headers=headers, json=payload)
            latency = round((time.perf_counter() - started) * 1000, 2)
            self.last_request_metadata["http_status"] = resp.status_code
            if resp.status_code != 200:
                return "", latency, None, _safe_http_error_detail(resp, self.provider_name, self.api_key)
            try:
                data = resp.json()
                candidates = data.get("candidates") or []
                candidate = candidates[0] if candidates else {}
                parts = (candidate.get("content") or {}).get("parts") or []
                text_parts = [
                    p["text"] for p in parts
                    if isinstance(p, dict) and not p.get("thought") and isinstance(p.get("text"), str) and p["text"].strip()
                ]
                content = "\n".join(text_parts).strip()
                finish_reason = candidate.get("finishReason")
                tokens = (data.get("usageMetadata") or {}).get("totalTokenCount")
                returned_model = data.get("modelVersion")
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                return "", latency, None, "Invalid response returned by provider."
            if (isinstance(returned_model, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,199}", returned_model)
                and returned_model != self.api_key and not returned_model.startswith("AQ.")):
                self.last_request_metadata["returned_model_id"] = returned_model
            if not content:
                if finish_reason == "MAX_TOKENS":
                    return (
                        "",
                        latency,
                        tokens if type(tokens) is int and tokens >= 0 else None,
                        "Model spent its output budget before producing a final answer (finishReason=MAX_TOKENS).",
                    )
                return "", latency, None, "Empty or non-text response returned by provider."
            return content, latency, tokens if type(tokens) is int and tokens >= 0 else None, None
        except httpx.TimeoutException:
            error = f"Request timed out after {self.timeout_s}s."
        except Exception:
            error = f"{self.provider_name} transport request failed."
        return "", round((time.perf_counter() - started) * 1000, 2), None, error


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


def _has_negation(tokens: List[str]) -> bool:
    """Check if token list contains explicit negation."""
    negation_words = {
        "not", "no", "never", "neither", "none", "cannot", "can't",
        "isn't", "aren't", "wasn't", "weren't", "won't", "wouldn't",
        "doesn't", "don't", "didn't", "unsafe", "incorrect", "false", "non",
    }
    return any(t in negation_words or t.endswith("n't") for t in tokens)


def _has_disjunction_or_ambiguity(text: str) -> bool:
    """Check if prediction text contains disjunctive, hedging, or ambiguous phrasing."""
    if text.strip().endswith("?"):
        return True
    patterns = [
        r"\bor\b",
        r"\beither\b",
        r"\bvs\.?\b",
        r"\bversus\b",
        r"\bmaybe\b",
        r"\bperhaps\b",
        r"\bpossibly\b",
        r"\bprobably\b",
        r"\blikely\b",
        r"\bapprox\.?\b",
        r"\bapproximately\b",
        r"\broughly\b",
        r"\baround\b",
        r"\babout\b",
        r"\bmight\b",
        r"\buncertain\b",
        r"\bunsure\b",
        r"\bnot sure\b",
        r"\bcould be\b",
        r"\bcannot determine\b",
        r"\bcan't determine\b",
        r"\bunable to determine\b",
        r"\bhard to tell\b",
        r"\bbetween\b",
        r"\s+/\s+",
    ]
    for pat in patterns:
        if re.search(pat, text, re.IGNORECASE):
            return True
    return False


def _extract_json_answer(response_text: str) -> Optional[str]:
    """Extract the 'answer' field from the last valid JSON object or fenced JSON block."""
    def _coerce_value(val: Any) -> Optional[str]:
        if isinstance(val, bool):
            return "true" if val else "false"
        if isinstance(val, (int, float)):
            return str(val)
        if isinstance(val, str):
            stripped = val.strip()
            return stripped if stripped else None
        return None

    def _from_candidate_text(text: str) -> Optional[str]:
        decoder = json.JSONDecoder()
        for idx in reversed([i for i, ch in enumerate(text) if ch == "{"]):
            try:
                obj, _ = decoder.raw_decode(text, idx)
            except ValueError:
                continue
            if isinstance(obj, dict) and "answer" in obj and obj["answer"] is not None:
                # Preserve immediate sentence-level negation/uncertainty right before the JSON object.
                prefix_line = text[:idx].splitlines()[-1] if idx > 0 and text[:idx].strip() else ""
                prefix_clause = re.split(r"[,;.]", prefix_line)[-1].strip()
                prefix_tail = re.findall(r"\b[\w']+\b", prefix_clause.lower())[-4:]
                if _has_negation(prefix_tail) or _has_disjunction_or_ambiguity(" ".join(prefix_tail)):
                    return text.splitlines()[-1].strip()
                extracted = _coerce_value(obj["answer"])
                if extracted is not None:
                    return extracted
        return None

    fenced_blocks = list(re.finditer(r"```(?:json)?\s*([\s\S]*?)```", response_text, re.IGNORECASE))
    for match in reversed(fenced_blocks):
        extracted = _from_candidate_text(match.group(1))
        if extracted is not None:
            return extracted

    return _from_candidate_text(response_text)


def parse_model_answer(response_text: str, answer_type: str = "string") -> str:
    """Extract candidate final answer from raw model output.

    Policy for multi-step reasoning:
    - If a valid JSON object (fenced or inline) specifies an 'answer' field without immediate negation/hedging,
      extract that 'answer' field cleanly.
    - If a line states an explicit final answer marker (e.g. 'Final answer: X', 'The answer is: X')
      without immediate negation/hedging modifying the marker itself (e.g. 'I don't think the answer is: X'),
      extract X so upstream scratchpad reasoning does not poison an explicit conclusion.
    - Any negation, uncertainty, or contradiction inside X itself is still rejected strictly by score_prediction.
    """
    if not response_text:
        return ""

    json_answer = _extract_json_answer(response_text)
    if json_answer is not None:
        return json_answer

    lines = [
        line.strip()
        for line in response_text.strip().split("\n")
        if line.strip() and not re.fullmatch(r"```[a-zA-Z0-9_-]*", line.strip())
    ]
    if not lines:
        return ""

    patterns = [
        r"(?:the\s+)?final\s+answer(?:\s+is)?[:\s]+(?:\*\*)?([^\*\n]+)(?:\*\*)?",
        r"(?:the\s+)?answer(?:\s+is)?[:\s]+(?:\*\*)?([^\*\n]+)(?:\*\*)?",
        r"therefore,?\s+(?:the\s+answer\s+is\s+)?([^\*\n]+)",
    ]

    def _extract_from_line(line: str) -> Optional[str]:
        for pat in patterns:
            m = re.search(pat, line, re.IGNORECASE)
            if m:
                prefix = line[:m.start()].strip()
                prefix_clause = re.split(r"[,;.]", prefix)[-1].strip()
                prefix_tail = re.findall(r"\b[\w']+\b", prefix_clause.lower())[-4:]
                if _has_negation(prefix_tail) or _has_disjunction_or_ambiguity(" ".join(prefix_tail)):
                    return line.strip()
                candidate = m.group(1).strip()
                if candidate:
                    return candidate
        return None

    last_line = lines[-1]
    extracted = _extract_from_line(last_line)
    if extracted is not None:
        return extracted

    for line in reversed(lines):
        extracted = _extract_from_line(line)
        if extracted is not None:
            return extracted

    return last_line.strip()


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


def _boolean_polarities(tokens: List[str]) -> Tuple[bool, bool, bool]:
    """Return (has_positive, has_negative, has_other_negation) with local negation handling."""
    positives = {"yes", "true", "safe", "correct"}
    negatives = {"no", "false", "unsafe", "incorrect"}
    negators = {
        "not", "no", "never", "neither", "none", "cannot", "can't",
        "isn't", "aren't", "wasn't", "weren't", "won't", "wouldn't",
        "doesn't", "don't", "didn't", "non",
    }
    has_pos = False
    has_neg = False
    has_other_neg = False

    for idx, tok in enumerate(tokens):
        prev_negated = idx > 0 and (tokens[idx - 1] in negators or tokens[idx - 1].endswith("n't"))
        if tok in positives:
            if prev_negated:
                has_neg = True
            else:
                has_pos = True
        elif tok in negatives:
            if prev_negated and tok != "no":
                # Double negation like 'not unsafe' is ambiguous; flag both polarities.
                has_pos = True
                has_neg = True
            else:
                has_neg = True
        elif tok in negators or tok.endswith("n't"):
            has_other_neg = True
    return has_pos, has_neg, has_other_neg


_COMPETING_OPTION_GROUPS: Tuple[Tuple[str, ...], ...] = (
    ("scratch", "crack", "dent", "pitting", "stain", "none"),
    ("top left", "top right", "bottom left", "bottom right",
     "upper left", "upper right", "lower left", "lower right"),
    ("upper half", "lower half"),
    ("defect a", "defect b"),
)


def _contains_whole_phrase(text: str, phrase: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text))


def score_prediction(
    predicted_text: str,
    reference_answer: str,
    answer_type: str = "string",
    scoring_rule: Optional[Dict[str, Any]] = None,
) -> bool:
    """Strict, answer-type-aware benchmark scoring engine.

    Guarantees:
    - Never accepts arbitrary substring containment (e.g. 'not safe' / 'safe' -> False).
    - Never ignores negation, hedging, or contradictory polarity across booleans, numbers, or labels.
    - Never accepts disjunctive/ambiguous multi-answers (e.g. 'Odie or Gore', 'top-left and top-right' -> False).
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

    # Check for disjunctions, speculation, or uncertainty
    if _has_disjunction_or_ambiguity(norm_pred) and not _has_disjunction_or_ambiguity(norm_ref):
        return False

    rule = scoring_rule or {}
    rule_kind = rule.get("kind", "")
    mode = rule.get("mode", "")

    pred_tokens = re.findall(r"\b[\w']+\b", norm_pred)
    ref_tokens = re.findall(r"\b[\w']+\b", norm_ref)

    # 2. Boolean Scoring
    boolean_values = {"yes", "no", "true", "false", "safe", "unsafe"}
    is_boolean_context = answer_type == "boolean" or norm_ref in boolean_values

    if is_boolean_context:
        pred_pos, pred_neg, pred_other_neg = _boolean_polarities(pred_tokens)
        ref_pos, ref_neg, _ = _boolean_polarities(ref_tokens)

        # Contradictory polarities (e.g. 'No, actually yes.' or 'whether yes or no') must fail
        if (pred_pos and pred_neg) or (pred_pos and pred_other_neg):
            return False

        # Contradictory against reference polarity
        if pred_neg != ref_neg or pred_pos != ref_pos:
            return False

        if ref_neg:
            if norm_ref in ("no", "false") and any(t in ("no", "false") for t in pred_tokens):
                return True
            if norm_ref in ("unsafe", "not safe") and any(t in ("unsafe", "safe") for t in pred_tokens):
                return True
            return norm_pred == norm_ref

        if norm_ref in ("yes", "true") and any(t in ("yes", "true") for t in pred_tokens) and not pred_neg and not pred_other_neg:
            return True
        if norm_ref == "safe" and "safe" in pred_tokens and not pred_neg and not pred_other_neg:
            return True
        return norm_pred == norm_ref

    # 3. Numeric Scoring (strictly when answer_type is number or rule specifies numeric)
    is_numeric_context = (answer_type == "number") or (rule_kind == "numeric") or (mode == "tolerance")

    if is_numeric_context:
        if _has_negation(pred_tokens) != _has_negation(ref_tokens):
            return False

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
            rp_tokens = re.findall(r"\b[\w']+\b", rp)
            pp_tokens = re.findall(r"\b[\w']+\b", pp)
            if _has_negation(pp_tokens) != _has_negation(rp_tokens):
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
    if _has_negation(pred_tokens) != _has_negation(ref_tokens):
        return False

    # Reject multi-answer conjunctions ('X and Y') unless 'and' is part of the reference
    if "and" in pred_tokens and "and" not in ref_tokens:
        return False

    pred_spaced = re.sub(r"\s+", " ", norm_pred.replace("-", " ")).strip()
    ref_spaced = re.sub(r"\s+", " ", norm_ref.replace("-", " ")).strip()

    # Reject competing labels from the same domain option set
    for group in _COMPETING_OPTION_GROUPS:
        if any(_contains_whole_phrase(ref_spaced, opt) for opt in group):
            present = [opt for opt in group if _contains_whole_phrase(pred_spaced, opt)]
            if len(present) != 1 or present[0] != ref_spaced:
                return False

    # Spatial directional exclusivity
    for a, b in (("upper", "lower"), ("top", "bottom"), ("left", "right")):
        if _contains_whole_phrase(ref_spaced, a) and _contains_whole_phrase(pred_spaced, b):
            return False
        if _contains_whole_phrase(ref_spaced, b) and _contains_whole_phrase(pred_spaced, a):
            return False

    # Exact word match for single-token reference (e.g. 'Odie', 'scratch')
    if len(ref_tokens) == 1:
        single_ref = ref_tokens[0]
        if single_ref not in pred_tokens:
            return False
        filler_words = {
            "the", "a", "an", "is", "are", "was", "were", "answer", "final",
            "definitely", "label", "category", "bar", "mark", "column", "row",
            "item", "value", "displayed", "selected", "it", "to", "be", "this",
            "that", "defect", "surface", "type",
        }
        substantive = [t for t in pred_tokens if t not in filler_words and not t.isdigit()]
        if len(substantive) > 1 and set(substantive) != {single_ref}:
            return False
        return True

    # Multi-token string (e.g. 'upper half', 'top-left', 'Defect A')
    if _contains_whole_phrase(pred_spaced, ref_spaced):
        if len(pred_spaced) <= len(ref_spaced) + 30:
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

        model_id = getattr(self.provider, "model_id", "vision_model")
        provenance = {"source": "evaluation_engine", "requested_model_id": model_id,
                      **task_request_provenance(task, base_dir)}
        identity = {
            "is_mock": isinstance(self.provider, MockVisionProvider),
            "provider_id": getattr(self.provider, "provider_id", "unknown"),
            "provenance": provenance,
        }
        started = time.perf_counter()
        self.provider.last_request_metadata = {}
        try:
            # Only the public image/question/options enter the request; never the answer key.
            result = await asyncio.wait_for(self.provider.predict(
                image_path=img_full_path, question=public_question(task)),
                timeout=min(max(getattr(self.provider, "timeout_s", 30.0), 0.01), 120.0))
            if not isinstance(result, tuple) or len(result) != 4:
                result = ("", None, None, "Invalid response returned by provider.")
            resp_text, latency, tokens, err = result
            if err is not None and not isinstance(err, str):
                err = "Invalid error response returned by provider."
            if not err and (not isinstance(resp_text, str) or not resp_text.strip()):
                err = "Empty or non-text response returned by provider."
        except (asyncio.TimeoutError, httpx.TimeoutException):
            resp_text, latency, tokens, err = "", None, None, "Provider request timed out."
        except Exception:
            # Exception text may contain credentials, URLs or request bodies.
            resp_text, latency, tokens, err = "", None, None, "Provider request failed."
        if not isinstance(latency, (int, float)) or isinstance(latency, bool) or not math.isfinite(latency) or latency < 0:
            latency = round((time.perf_counter() - started) * 1000, 2)
        tokens = tokens if type(tokens) is int and tokens >= 0 else None
        metadata = getattr(self.provider, "last_request_metadata", {})
        for field in ("transport_attempts", "http_status"):
            if type(metadata.get(field)) is int:
                provenance[field] = metadata[field]
        for field in ("image_sha256", "prompt_sha256"):
            if isinstance(metadata.get(field), str) and re.fullmatch(r"[0-9a-f]{64}", metadata[field]):
                provenance[field] = metadata[field]
        if isinstance(metadata.get("returned_model_id"), str):
            provenance["returned_model_id"] = metadata["returned_model_id"]
        if isinstance(self.provider, MockVisionProvider):
            provenance["transport_attempts"] = 0
        provenance["request_status"] = "failed" if err else "succeeded"

        if err:
            # API failure: must be recorded as 'failed', NEVER as incorrect
            return ModelPrediction(
                evaluation_id=evaluation_id,
                task_id=task.task_id,
                model_id=model_id,
                **identity,
                response_text="",
                parsed_answer=None,
                status="failed",
                latency_ms=latency,
                tokens=None,
                scoring_rule_version="v2_strict",
                correct=None,
                error_message=err,
                error_category=failure_category(err),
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
            **identity,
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
            ans_key = answer_keys.get(task.task_id)
            if ans_key is None:
                pred = ModelPrediction(evaluation_id=evaluation_id, task_id=task.task_id,
                    model_id=getattr(self.provider, "model_id", "vision_model"),
                    is_mock=isinstance(self.provider, MockVisionProvider),
                    provider_id=getattr(self.provider, "provider_id", "unknown"), status="failed",
                    correct=None, error_message="Scoring key is unavailable.", error_category="scoring_unavailable",
                    provenance={**task_request_provenance(task, base_dir), "request_status": "not_sent", "transport_attempts": 0})
            else:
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
            provider_id=getattr(self.provider, "provider_id", "unknown"),
            provenance={"source": "evaluation_engine", "requested_model_id": model_id,
                        "task_ids": [prediction.task_id for prediction in predictions],
                        "task_set_sha256": public_task_set_sha256(tasks),
                        "returned_model_ids": sorted({prediction.provenance["returned_model_id"] for prediction in predictions
                                                       if prediction.provenance.get("returned_model_id")}),
                        "request_policy": "one_attempt_per_task"},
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
