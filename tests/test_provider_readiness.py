"""Independent offline transport contracts; these fixtures are never live-model evidence."""

import asyncio
import base64
import hashlib
import json

import httpx
from PIL import Image
import pytest

from packages.benchmark import evaluator as engine
from packages.benchmark.schemas import AnswerKeyRecord, RunManifest, TaskRecord
from packages.benchmark.storage import BenchmarkStorage


PROVIDERS = {
    "openai": ("OpenAIVisionProvider", "https://api.openai.com/v1/chat/completions", "gpt-6-luna", "OPENAI_API_KEY"),
    "openrouter": ("OpenRouterVisionProvider", "https://openrouter.ai/api/v1/chat/completions", "google/gemini-2.5-flash", "OPENROUTER_API_KEY"),
    "groq": ("GroqVisionProvider", "https://api.groq.com/openai/v1/chat/completions", "qwen/qwen3.8-27b", "GROQ_API_KEY"),
    "gemini": ("GeminiVisionProvider", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "gemini-3.8-flash", "GEMINI_API_KEY"),
}
PRIVATE_CANARY = "private-oracle-canary-f83d"


@pytest.fixture(autouse=True)
def offline_http(monkeypatch):
    """Replace the actual shared HTTP boundary; no real provider request can run."""
    state = {"calls": [], "responses": []}

    class OfflineClient:
        def __init__(self, **kwargs):
            assert 0 < kwargs["timeout"] <= 120

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers, json):
            state["calls"].append({"url": url, "headers": dict(headers), "json": json})
            assert state["responses"], "Unexpected transport call; external HTTP is disabled"
            response = state["responses"].pop(0)
            if isinstance(response, Exception):
                raise response
            return response

    monkeypatch.setattr(httpx, "AsyncClient", OfflineClient)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    return state


@pytest.fixture
def public_scene(tmp_path):
    run_dir = tmp_path / "artifacts/runs/readiness"
    (run_dir / "images").mkdir(parents=True)
    image = run_dir / "images/public.png"
    Image.new("RGB", (13, 9), (23, 71, 113)).save(image)
    (run_dir / "private").mkdir()
    Image.new("RGB", (13, 9), (255, 0, 0)).save(run_dir / "private/mask.png")
    task = TaskRecord(task_id="public-scene", run_id="readiness", family="synthetic_charts",
        task_type="label", difficulty=2, seed=42, image_path="images/public.png",
        image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        question="Which mark is highlighted?", options=["Alpha", "Beta"], answer_type="label",
        validation_status="accepted", evidence_refs=[PRIVATE_CANARY])
    answer = AnswerKeyRecord(task_id=task.task_id, reference_answer="Alpha", answer_type="label",
        oracle_inputs={"private_answer": PRIVATE_CANARY, "mask_path": "private/mask.png"}, reference_method="fixture")
    return run_dir, task, answer


def completion(text="Alpha", model="reported-model-version"):
    return httpx.Response(200, json={"model": model, "choices": [{"message": {"content": text}}],
                                    "usage": {"total_tokens": 7}})


def evaluate(provider_id, public_scene, *, key=None, evaluation_id="transport-fixture"):
    run_dir, task, answer = public_scene
    class_name, _, model, _ = PROVIDERS[provider_id]
    provider = getattr(engine, class_name)(model_id=model, api_key=key, max_retries=99)
    return asyncio.run(engine.MultimodalEvaluator(provider).evaluate_batch(
        evaluation_id, task.run_id, [task], {task.task_id: answer}, run_dir))


def test_independent_providers_send_identical_public_content_with_separate_credentials(public_scene, offline_http):
    summaries, predictions = [], []
    for provider_id in PROVIDERS:
        offline_http["responses"].append(completion(model=f"{provider_id}-reported-model"))
        summary, results = evaluate(provider_id, public_scene, key=f"fixture-{provider_id}-credential")
        summaries.append(summary)
        predictions.append(results[0])
    assert len(offline_http["calls"]) == len(PROVIDERS)
    run_dir, task, _ = public_scene
    messages = []
    for provider_id, call, prediction in zip(PROVIDERS, offline_http["calls"], predictions):
        assert call["url"] == PROVIDERS[provider_id][1]
        assert call["headers"]["Authorization"] == f"Bearer fixture-{provider_id}-credential"
        payload = call["json"]
        assert payload["model"] == PROVIDERS[provider_id][2]
        messages.append(payload["messages"])
        contents = payload["messages"][0]["content"]
        assert len(contents) == 2
        prompt = next(item["text"] for item in contents if item["type"] == "text")
        assert task.question in prompt and "Options:\nAlpha\nBeta" in prompt
        url = next(item["image_url"]["url"] for item in contents if item["type"] == "image_url")
        assert base64.b64decode(url.split(",", 1)[1]) == (run_dir / task.image_path).read_bytes()
        assert prediction.provenance["image_sha256"] == task.image_sha256
        assert prediction.provenance["prompt_sha256"] == hashlib.sha256(prompt.encode()).hexdigest()
        serialized = json.dumps(payload)
        assert all(text not in serialized for text in (PRIVATE_CANARY, "reference_answer", "oracle_inputs", "private/mask.png", "fixture-"))
        assert prediction.provenance["transport_attempts"] == 1
        if provider_id == "openai":
            assert payload["max_completion_tokens"] == 300 and payload["reasoning_effort"] == "none"
            assert "temperature" not in payload and "max_tokens" not in payload
            assert "provider" not in payload
        elif provider_id == "openrouter":
            assert payload["max_tokens"] == 300 and payload["temperature"] == 0
            assert payload["provider"]["allow_fallbacks"] is False
        elif provider_id == "groq":
            assert payload["max_completion_tokens"] == 300 and payload["reasoning_effort"] == "none"
            assert payload["temperature"] == 0 and payload["service_tier"] == "on_demand"
            assert "provider" not in payload and "max_tokens" not in payload
            assert "HTTP-Referer" not in call["headers"] and "X-Title" not in call["headers"]
        else:
            assert payload["max_completion_tokens"] == 1500 and payload["reasoning_effort"] == "none"
            assert payload["temperature"] == 0
            assert "provider" not in payload and "max_tokens" not in payload
            assert "HTTP-Referer" not in call["headers"] and "X-Title" not in call["headers"]
    assert all(message == messages[0] for message in messages)
    assert all(summary.correct_count == summary.successful_requests == 1 for summary in summaries)


@pytest.mark.parametrize("provider_id", PROVIDERS)
def test_returned_identity_and_request_hashes_survive_storage(public_scene, offline_http, provider_id, tmp_path):
    reported = f"{provider_id}-model-snapshot-2026-11-24"
    offline_http["responses"].append(completion(model=reported))
    summary, predictions = evaluate(provider_id, public_scene, key="fixture-credential")
    storage = BenchmarkStorage(db_path=tmp_path / "identity.sqlite", data_dir=tmp_path / "saved")
    storage.save_evaluation(summary, predictions)
    restarted = BenchmarkStorage(db_path=storage.db_path, data_dir=storage.data_dir)
    for persisted in (restarted.get_evaluation(summary.evaluation_id), restarted.list_evaluations_for_run(summary.run_id)[0]):
        assert persisted["model_id"] == PROVIDERS[provider_id][2]
        assert persisted["provider_id"] == provider_id and persisted["is_mock"] is False
        assert persisted["provenance"]["returned_model_ids"] == [reported]
        assert "fixture-credential" not in json.dumps(persisted)
    prediction = restarted.get_evaluation(summary.evaluation_id)["predictions"][0]
    assert prediction["provenance"]["returned_model_id"] == reported
    assert prediction["model_id"] == PROVIDERS[provider_id][2]
    assert prediction["provenance"]["image_sha256"] == public_scene[1].image_sha256


@pytest.mark.parametrize("provider_id", PROVIDERS)
@pytest.mark.parametrize("failure,category", [
    (401, "authentication"), (403, "authentication"), (429, "rate_limit"), (500, "http_error"),
    ("malformed", "invalid_response"), ("nontext", "invalid_response"),
    ("empty", "invalid_response"), ("timeout", "timeout"),
])
def test_transport_failure_is_unscored_single_attempt_without_fallback(public_scene, offline_http, provider_id, failure, category, tmp_path):
    response = (httpx.Response(failure, text=PRIVATE_CANARY) if isinstance(failure, int) else
        httpx.Response(200, text="invalid-json") if failure == "malformed" else
        completion(text=[{"text": PRIVATE_CANARY}]) if failure == "nontext" else
        completion(text="  ") if failure == "empty" else httpx.ReadTimeout(PRIVATE_CANARY))
    offline_http["responses"].append(response)
    summary, predictions = evaluate(provider_id, public_scene, key="fixture-credential")
    assert len(offline_http["calls"]) == 1
    assert offline_http["calls"][0]["url"] == PROVIDERS[provider_id][1]
    prediction = predictions[0]
    assert prediction.status == "failed" and prediction.correct is None
    assert prediction.error_category == category
    assert prediction.provenance["transport_attempts"] == 1
    assert summary.failed_requests == 1 and summary.successful_requests == summary.incorrect_count == 0
    assert summary.accuracy is None and summary.evaluation_mode == "unverified"
    storage = BenchmarkStorage(db_path=tmp_path / "failure.sqlite", data_dir=tmp_path / "saved")
    storage.save_evaluation(summary, predictions, status="failed")
    persisted = storage.get_evaluation(summary.evaluation_id)
    assert persisted["predictions"][0]["correct"] is None
    assert persisted["predictions"][0]["error_category"] == category
    assert all(canary not in json.dumps(persisted) for canary in (PRIVATE_CANARY, "fixture-credential"))


@pytest.mark.parametrize("provider_id", PROVIDERS)
def test_missing_provider_key_cannot_borrow_other_provider_credential(public_scene, offline_http, monkeypatch, provider_id):
    other = "openrouter" if provider_id == "openai" else "openai"
    monkeypatch.setenv(PROVIDERS[other][3], "other-provider-private-credential")
    summary, predictions = evaluate(provider_id, public_scene)
    assert offline_http["calls"] == []
    assert predictions[0].status == "failed" and predictions[0].correct is None
    assert predictions[0].error_category == "authentication"
    assert predictions[0].provenance["transport_attempts"] == 0
    assert summary.accuracy is None


@pytest.mark.parametrize("provider_id", PROVIDERS)
@pytest.mark.parametrize("reported", [None, {"secret": PRIVATE_CANARY}, "  ", "fixture-credential"])
def test_invalid_or_credential_echo_model_identity_is_not_persisted(public_scene, offline_http, provider_id, reported):
    offline_http["responses"].append(completion(model=reported))
    summary, predictions = evaluate(provider_id, public_scene, key="fixture-credential")
    assert "returned_model_id" not in predictions[0].provenance
    assert summary.provenance["returned_model_ids"] == []
    assert predictions[0].model_id == PROVIDERS[provider_id][2]
    assert PRIVATE_CANARY not in predictions[0].model_dump_json()
    assert "fixture-credential" not in predictions[0].model_dump_json()


@pytest.mark.parametrize("provider_id", PROVIDERS)
def test_partial_real_transport_fixture_keeps_successes_and_failed_requests_separate(public_scene, offline_http, provider_id, tmp_path):
    run_dir, task, answer = public_scene
    tasks = [task.model_copy(update={"task_id": f"fixture-{index}"}) for index in range(3)]
    answers = {item.task_id: answer.model_copy(update={"task_id": item.task_id}) for item in tasks}
    offline_http["responses"].extend([completion(), httpx.Response(429, text=PRIVATE_CANARY), completion(text="Beta")])
    provider = getattr(engine, PROVIDERS[provider_id][0])(model_id=PROVIDERS[provider_id][2], api_key="fixture-credential")
    summary, predictions = asyncio.run(engine.MultimodalEvaluator(provider).evaluate_batch(
        "partial-fixture", task.run_id, tasks, answers, run_dir))
    assert len(offline_http["calls"]) == 3
    assert summary.accuracy == 0.5
    assert (summary.successful_requests, summary.failed_requests, summary.correct_count, summary.incorrect_count) == (2, 1, 1, 1)
    storage = BenchmarkStorage(db_path=tmp_path / "partial.sqlite", data_dir=tmp_path / "saved")
    storage.save_evaluation(summary, predictions, status="partial")
    persisted = storage.get_evaluation(summary.evaluation_id)
    assert persisted["status"] == "partial"
    assert [item["correct"] for item in persisted["predictions"]] == [True, None, False]
    assert persisted["incorrect_count"] == 1


@pytest.fixture
def readiness_api(public_scene, tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from services.api.config import settings
    from services.api.routers import evaluations, health

    run_dir, task, answer = public_scene
    storage = BenchmarkStorage(db_path=tmp_path / "api.sqlite", data_dir=run_dir.parents[1])
    storage.save_run(RunManifest(run_id=task.run_id, total_generated=1, total_accepted=1,
                                config={"family": task.family, "seed": 42}), [task], [answer], [])
    monkeypatch.setattr(evaluations, "storage", storage)
    monkeypatch.setattr(settings, "reviewer_api_key", "fixture-reviewer-credential-7cf1")
    monkeypatch.setattr(settings, "app_env", "test-readiness-fixture")
    app = FastAPI()
    app.include_router(evaluations.router)
    app.include_router(health.router)
    with TestClient(app) as client:
        yield client, storage


@pytest.mark.parametrize("provider_id", PROVIDERS)
@pytest.mark.parametrize("credential", [None, "wrong-reviewer-credential", "fixture-reviewer-credential-7cf1"])
def test_api_server_credentials_remain_blocked_without_both_auth_and_key(readiness_api, offline_http, monkeypatch, provider_id, credential):
    client, storage = readiness_api
    # Even a key for the other transport must not fund this request.
    other = "openrouter" if provider_id == "openai" else "openai"
    monkeypatch.setenv(PROVIDERS[other][3], "other-provider-private-credential")
    response = client.post("/api/v1/runs/readiness/evaluations", json={"provider": provider_id},
        headers={"X-Reviewer-Key": credential} if credential else {})
    assert response.status_code == (400 if credential == "fixture-reviewer-credential-7cf1" else 403)
    assert offline_http["calls"] == []
    assert storage.list_evaluations_for_run("readiness") == []
    assert "other-provider-private-credential" not in response.text


@pytest.mark.parametrize("provider_id", PROVIDERS)
def test_api_own_key_selects_one_transport_without_reviewer_or_fallback(readiness_api, offline_http, provider_id):
    client, storage = readiness_api
    offline_http["responses"].append(completion(model=f"{provider_id}-reported-model"))
    response = client.post("/api/v1/runs/readiness/evaluations", json={
        "provider": provider_id, "api_key": f"own-{provider_id}-fixture-key"})
    assert response.status_code == 200, response.text
    assert len(offline_http["calls"]) == 1
    assert offline_http["calls"][0]["url"] == PROVIDERS[provider_id][1]
    assert offline_http["calls"][0]["headers"]["Authorization"] == f"Bearer own-{provider_id}-fixture-key"
    result = response.json()
    assert result["summary"]["model_id"] == PROVIDERS[provider_id][2]
    persisted = storage.get_evaluation(result["evaluation_id"])
    assert persisted["provider_id"] == provider_id
    assert f"own-{provider_id}-fixture-key" not in json.dumps(persisted)


@pytest.mark.parametrize("provider_id", PROVIDERS)
@pytest.mark.parametrize("credential", [None, "wrong-reviewer-credential"])
def test_configured_server_key_still_requires_reviewer_authorization(readiness_api, offline_http, monkeypatch, provider_id, credential):
    client, storage = readiness_api
    monkeypatch.setenv(PROVIDERS[provider_id][3], "configured-server-secret")
    response = client.post("/api/v1/runs/readiness/evaluations", json={"provider": provider_id},
        headers={"X-Reviewer-Key": credential} if credential else {})
    assert response.status_code == 403
    assert offline_http["calls"] == []
    assert storage.list_evaluations_for_run("readiness") == []
    assert "configured-server-secret" not in response.text


@pytest.mark.parametrize("provider_id", PROVIDERS)
def test_authorized_server_request_uses_only_its_provider_credential(readiness_api, offline_http, monkeypatch, provider_id):
    client, _ = readiness_api
    for provider, values in PROVIDERS.items():
        monkeypatch.setenv(values[3], f"configured-{provider}-secret")
    offline_http["responses"].append(completion())
    response = client.post("/api/v1/runs/readiness/evaluations", json={"provider": provider_id},
        headers={"X-Reviewer-Key": "fixture-reviewer-credential-7cf1"})
    assert response.status_code == 200, response.text
    assert len(offline_http["calls"]) == 1
    assert offline_http["calls"][0]["url"] == PROVIDERS[provider_id][1]
    assert offline_http["calls"][0]["headers"]["Authorization"] == f"Bearer configured-{provider_id}-secret"


@pytest.mark.parametrize("configured_provider", [None, *PROVIDERS])
def test_health_reports_configuration_only_and_never_credentials(readiness_api, offline_http, monkeypatch, configured_provider):
    client, _ = readiness_api
    if configured_provider:
        monkeypatch.setenv(PROVIDERS[configured_provider][3], "health-secret-canary")
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["app_env"] == "test-readiness-fixture"
    providers = {item["provider_id"]: item for item in data["providers"]}
    for provider_id in PROVIDERS:
        assert providers[provider_id]["configured"] is (provider_id == configured_provider)
        assert providers[provider_id]["default_model_id"] == PROVIDERS[provider_id][2]
    assert offline_http["calls"] == []
    serialized = json.dumps(data).lower()
    assert all(value not in serialized for value in ("health-secret-canary", "fixture-reviewer-credential", '"online": true', "production-ready"))


def test_gemini_pro_uses_low_reasoning_effort_while_flash_disables_thinking(public_scene, offline_http):
    run_dir, task, answer = public_scene
    for model_id, expected_effort in [("gemini-2.5-flash-lite", "none"), ("gemini-2.5-pro", "low")]:
        offline_http["responses"].append(completion())
        provider = engine.GeminiVisionProvider(model_id=model_id, api_key="fixture-gemini")
        summary, _ = asyncio.run(engine.MultimodalEvaluator(provider).evaluate_batch(
            f"gemini-{model_id}", task.run_id, [task], {task.task_id: answer}, run_dir))
        assert summary.correct_count == 1
        assert offline_http["calls"][-1]["json"]["reasoning_effort"] == expected_effort
        assert offline_http["calls"][-1]["json"]["max_completion_tokens"] == 1500


def test_gemini_ai_studio_aq_auth_key_routes_to_native_generate_content(public_scene, offline_http):
    run_dir, task, answer = public_scene
    offline_http["responses"].append(httpx.Response(200, json={
        "modelVersion": "gemini-2.5-pro-001",
        "candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"thought": True, "text": "thinking..."},
            {"text": "Alpha"},
        ]}}],
        "usageMetadata": {"totalTokenCount": 42},
    }))
    provider = engine.GeminiVisionProvider(model_id="gemini-2.5-pro", api_key="AQ.fixture-aistudio-auth-key")
    summary, predictions = asyncio.run(engine.MultimodalEvaluator(provider).evaluate_batch(
        "gemini-aq", task.run_id, [task], {task.task_id: answer}, run_dir))
    assert summary.correct_count == 1
    assert predictions[0].tokens == 42
    assert predictions[0].provenance["returned_model_id"] == "gemini-2.5-pro-001"
    call = offline_http["calls"][-1]
    assert call["url"] == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent"
    assert call["headers"]["x-goog-api-key"] == "AQ.fixture-aistudio-auth-key"
    assert "Authorization" not in call["headers"]
    assert call["json"]["generationConfig"]["thinkingConfig"]["thinkingBudget"] == 1024
    assert "private/mask.png" not in json.dumps(call)
