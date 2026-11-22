"""Tests for FastAPI endpoints."""

from fastapi.testclient import TestClient
from services.api.config import settings
from services.api.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "gauges" in data["supported_families"]


def test_families_endpoint():
    resp = client.get("/api/v1/families")
    assert resp.status_code == 200
    families = resp.json()
    family_ids = [f["id"] for f in families]
    assert "gauges" in family_ids
    assert "charts" in family_ids
    assert "synthetic_charts" in family_ids
    assert "combined" in family_ids


def test_create_and_browse_run():
    # 1. Create run
    spec = {
        "family": "gauges",
        "task_types": ["minimum_scale_value"],
        "difficulty_levels": [1, 2],
        "count": 4,
        "seed": 42,
        "output_format": "jsonl",
    }
    resp = client.post("/api/v1/runs", json=spec)
    assert resp.status_code == 200
    data = resp.json()
    run_id = data["run_id"]
    assert data["status"] == "completed"

    # 2. Get run summary
    resp_run = client.get(f"/api/v1/runs/{run_id}")
    assert resp_run.status_code == 200
    assert resp_run.json()["total_generated"] == 4

    # 3. Get public tasks
    resp_tasks = client.get(f"/api/v1/runs/{run_id}/tasks")
    assert resp_tasks.status_code == 200
    tasks = resp_tasks.json()
    assert len(tasks) == 4
    for t in tasks:
        assert "reference_answer" not in t, "Public tasks endpoint MUST NOT leak reference answer!"

    # 4. Reviewer endpoint with authorized reviewer credentials
    task_id = tasks[0]["task_id"]
    resp_rev = client.get(
        f"/api/v1/runs/{run_id}/tasks/{task_id}",
        headers={"X-Reviewer-Key": settings.reviewer_api_key}
    )
    assert resp_rev.status_code == 200
    rev_data = resp_rev.json()
    assert "reviewer_answer_key" in rev_data
    assert rev_data["reviewer_answer_key"]["reference_answer"] is not None

    # 5. Export dataset ZIP (public default)
    resp_exp = client.get(f"/api/v1/runs/{run_id}/export")
    assert resp_exp.status_code == 200
    assert resp_exp.headers["content-type"] == "application/zip"
    assert len(resp_exp.content) > 1000

    # 6. Run evaluation
    eval_payload = {
        "model_id": "mock_vision_v1",
        "provider": "mock",
    }
    resp_eval = client.post(f"/api/v1/runs/{run_id}/evaluations", json=eval_payload)
    assert resp_eval.status_code == 200
    eval_id = resp_eval.json()["evaluation_id"]

    # 7. Get evaluation details
    resp_eval_det = client.get(f"/api/v1/evaluations/{eval_id}")
    assert resp_eval_det.status_code == 200
    assert resp_eval_det.json()["evaluated_tasks"] == 4


def test_combined_family_respects_task_types():
    """Verify that combined family generation with specific task_types only creates matching families."""
    spec = {
        "family": "combined",
        "task_types": ["order_statistic_label"],  # Only bar charts
        "difficulty_levels": [1, 2],
        "count": 4,
        "seed": 99,
    }
    resp = client.post("/api/v1/runs", json=spec)
    assert resp.status_code == 200
    run_id = resp.json()["run_id"]

    tasks_resp = client.get(f"/api/v1/runs/{run_id}/tasks")
    tasks = tasks_resp.json()
    assert len(tasks) == 4
    families = {t["family"] for t in tasks}
    assert families == {"charts"}, f"Expected only 'charts', got {families}"
