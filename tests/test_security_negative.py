"""Security and Negative Verification Tests."""

import io
import json
import zipfile
import pytest
from fastapi.testclient import TestClient
from services.api.config import settings
from services.api.main import app

client = TestClient(app)


def test_path_traversal_in_image_stream_blocked():
    """Negative test: Path traversal attempts must be strictly blocked."""
    resp1 = client.get("/api/v1/runs/test_run/images/..%2f..%2f..%2fwindows%2fwin.ini")
    assert resp1.status_code in (400, 403, 404)

    resp2 = client.get("/api/v1/runs/..%2f..%2f/images/sample")
    assert resp2.status_code in (400, 403, 404)


def test_oversized_generation_count_rejected():
    """Negative test: Generation count exceeding quota (100) must be rejected."""
    spec = {
        "family": "gauges",
        "task_types": [],
        "difficulty_levels": [1],
        "count": 500,  # Limit is 100
        "seed": 42,
    }
    resp = client.post("/api/v1/runs", json=spec)
    assert resp.status_code in (400, 422)


def test_unsupported_family_rejected():
    """Negative test: Unknown or arbitrary family must be rejected."""
    spec = {
        "family": "arbitrary_untrusted_family",
        "difficulty_levels": [1],
        "count": 5,
        "seed": 42,
    }
    resp = client.post("/api/v1/runs", json=spec)
    assert resp.status_code in (400, 422)


def test_unsupported_task_type_rejected():
    """Negative test: Unsupported task type for a family must be rejected."""
    spec = {
        "family": "gauges",
        "task_types": ["invalid_gauge_operation"],
        "difficulty_levels": [1],
        "count": 5,
        "seed": 42,
    }
    resp = client.post("/api/v1/runs", json=spec)
    assert resp.status_code in (400, 422)


def test_unauthenticated_reviewer_endpoint_rejected():
    """Negative security test: Unauthenticated callers must NOT obtain privileged answer keys."""
    # First create a run
    spec = {
        "family": "gauges",
        "task_types": [],
        "difficulty_levels": [1],
        "count": 2,
        "seed": 99,
    }
    create_resp = client.post("/api/v1/runs", json=spec)
    assert create_resp.status_code == 200
    run_id = create_resp.json()["run_id"]

    tasks_resp = client.get(f"/api/v1/runs/{run_id}/tasks")
    task_id = tasks_resp.json()[0]["task_id"]

    # 1. Unauthenticated request to reviewer endpoint -> 401 Unauthorized
    unauth_resp = client.get(f"/api/v1/runs/{run_id}/tasks/{task_id}")
    assert unauth_resp.status_code == 401, "Unauthenticated request to reviewer endpoint must be rejected with 401"

    # 2. Invalid credentials -> 403 Forbidden
    invalid_resp = client.get(
        f"/api/v1/runs/{run_id}/tasks/{task_id}",
        headers={"X-Reviewer-Key": "wrong-secret-key"}
    )
    assert invalid_resp.status_code == 403, "Invalid credentials must be rejected with 403"

    # 3. Valid reviewer credentials -> 200 OK with privileged data
    valid_resp = client.get(
        f"/api/v1/runs/{run_id}/tasks/{task_id}",
        headers={"X-Reviewer-Key": settings.reviewer_api_key}
    )
    assert valid_resp.status_code == 200
    assert valid_resp.json()["reviewer_answer_key"] is not None
    assert "reference_answer" in valid_resp.json()["reviewer_answer_key"]

    # 4. Public endpoint without auth -> returns 200 with NO answer key
    public_resp = client.get(f"/api/v1/runs/{run_id}/tasks/{task_id}/public")
    assert public_resp.status_code == 200
    assert public_resp.json()["reviewer_answer_key"] is None


def test_unauthorized_answer_key_export_rejected():
    """Negative security test: Exporting with include_answer_key=true without auth must return 403."""
    spec = {
        "family": "charts",
        "task_types": [],
        "difficulty_levels": [2],
        "count": 2,
        "seed": 77,
    }
    create_resp = client.post("/api/v1/runs", json=spec)
    run_id = create_resp.json()["run_id"]

    # 1. include_answer_key=true without reviewer auth -> 403 Forbidden
    unauth_export = client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=true")
    assert unauth_export.status_code == 403, "Unauthenticated answer key export must return 403 Forbidden"

    # 2. include_answer_key=true with valid reviewer key -> 200 OK
    auth_export = client.get(
        f"/api/v1/runs/{run_id}/export?include_answer_key=true",
        headers={"X-Reviewer-Key": settings.reviewer_api_key}
    )
    assert auth_export.status_code == 200

    # 3. Default public export (include_answer_key=false) without auth -> 200 OK
    public_export = client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=false")
    assert public_export.status_code == 200
    # Verify public export ZIP contains zero answer keys
    with zipfile.ZipFile(io.BytesIO(public_export.content)) as zf:
        namelist = zf.namelist()
        assert "answer_key.jsonl" not in namelist
        assert "answer_key.parquet" not in namelist


def test_arbitrary_code_execution_unreachable():
    """Negative test: Ensure no route executes arbitrary python code."""
    resp = client.post("/api/v1/execute_code", json={"code": "import os; os.system('calc')"})
    assert resp.status_code in (404, 405)

    resp_py = client.post("/api/v1/run_python", json={"code": "print(1)"})
    assert resp_py.status_code in (404, 405)


def test_production_startup_fails_without_strong_key():
    """Negative security test: In production, missing or weak reviewer key must fail startup."""
    from services.api.config import Settings

    # 1. Missing / empty key in production
    s1 = Settings(app_env="production", reviewer_api_key="")
    with pytest.raises(RuntimeError, match="FATAL SECURITY ERROR"):
        s1.validate_security()

    # 2. Weak / short key in production (< 16 chars)
    s2 = Settings(app_env="production", reviewer_api_key="shortkey")
    with pytest.raises(RuntimeError, match="FATAL SECURITY ERROR"):
        s2.validate_security()

    # 3. Hardcoded old default key in production
    s3 = Settings(app_env="production", reviewer_api_key="vtf-reviewer-secret-key-2026")
    with pytest.raises(RuntimeError, match="FATAL SECURITY ERROR"):
        s3.validate_security()

    # 4. Strong key in production -> passes
    s4 = Settings(app_env="production", reviewer_api_key="a-very-strong-production-key-2026-secure")
    s4.validate_security()


def test_query_parameter_reviewer_credentials_rejected():
    """Negative security test: Passing reviewer key in URL query params must NOT authenticate."""
    spec = {
        "family": "gauges",
        "task_types": [],
        "difficulty_levels": [1],
        "count": 2,
        "seed": 88,
    }
    create_resp = client.post("/api/v1/runs", json=spec)
    run_id = create_resp.json()["run_id"]

    # Passing reviewer key via ?key= in query string must return 403 Forbidden
    resp = client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=true&key={settings.reviewer_api_key}")
    assert resp.status_code == 403, "URL query parameter credentials must be rejected with 403"


def test_server_funded_evaluation_unauthorized_rejected():
    """Negative security test: Unauthenticated calls attempting to use server-funded OpenRouter API key must fail."""
    spec = {
        "family": "gauges",
        "task_types": [],
        "difficulty_levels": [1],
        "count": 2,
        "seed": 91,
    }
    create_resp = client.post("/api/v1/runs", json=spec)
    run_id = create_resp.json()["run_id"]

    # Provider openrouter without api_key and without reviewer auth -> 403 Forbidden
    eval_req = {
        "model_id": "google/gemini-2.0-flash-001",
        "provider": "openrouter",
        "sample_size": 2,
    }
    unauth_eval = client.post(f"/api/v1/runs/{run_id}/evaluations", json=eval_req)
    assert unauth_eval.status_code == 403, "Server-funded OpenRouter evaluation must be rejected with 403 when unauthenticated"


def test_no_hardcoded_reviewer_key_in_frontend_source():
    """Verify that the frontend codebase does not leak default reviewer keys."""
    from pathlib import Path
    web_dir = Path("apps/web")
    leaked_files = []
    forbidden_patterns = ["vtf-reviewer-secret-key-2026", "REVIEWER_DEV_KEY_2026"]
    for folder in ["app", "components", "lib"]:
        sub = web_dir / folder
        if not sub.exists():
            continue
        for p in sub.rglob("*.*"):
            if p.suffix in (".ts", ".tsx", ".js", ".jsx", ".json"):
                text = p.read_text(encoding="utf-8", errors="ignore")
                for pat in forbidden_patterns:
                    if pat in text:
                        leaked_files.append((str(p), pat))
    assert not leaked_files, f"Hardcoded reviewer key found in frontend files: {leaked_files}"


def test_public_export_sanitization_jsonl_and_parquet():
    """Verify that both JSONL and Parquet public exports contain ZERO answer keys and sanitized validation logs."""
    import pandas as pd
    spec = {
        "family": "synthetic_charts",
        "task_types": ["count_rows"],
        "difficulty_levels": [1],
        "count": 2,
        "seed": 105,
    }
    create_resp = client.post("/api/v1/runs", json=spec)
    assert create_resp.status_code == 200
    run_id = create_resp.json()["run_id"]

    # 1. JSONL Public Export
    resp_jsonl = client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=false&format=jsonl")
    assert resp_jsonl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(resp_jsonl.content)) as zf:
        namelist = zf.namelist()
        assert "answer_key.jsonl" not in namelist
        val_content = zf.read("validation.jsonl").decode("utf-8")
        assert "oracle_inputs" not in val_content
        assert "reference_answer" not in val_content

    # 2. Parquet Public Export
    resp_parquet = client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=false&format=parquet")
    assert resp_parquet.status_code == 200
    with zipfile.ZipFile(io.BytesIO(resp_parquet.content)) as zf:
        namelist = zf.namelist()
        assert "answer_key.parquet" not in namelist
        assert "tasks.parquet" in namelist
        assert "validation.parquet" in namelist

        tasks_df = pd.read_parquet(io.BytesIO(zf.read("tasks.parquet")))
        assert len(tasks_df) == 2
        assert "reference_answer" not in tasks_df.columns
        assert "oracle_inputs" not in tasks_df.columns

        val_df = pd.read_parquet(io.BytesIO(zf.read("validation.parquet")))
        assert len(val_df) == 2
        for _, row in val_df.iterrows():
            checks_raw = row.get("checks", "")
            assert "reference_answer" not in str(checks_raw)


def test_blacklisted_dev_key_rejected():
    """Negative security test: Default predictable reviewer keys must fail authentication."""
    resp = client.get("/api/v1/runs", headers={"X-Reviewer-Key": "REVIEWER_DEV_KEY_2026"})
    # Even if sent, checking credentials against blacklisted key must return 403 Forbidden
    from services.api.dependencies import check_reviewer_credentials
    assert not check_reviewer_credentials("REVIEWER_DEV_KEY_2026"), "Default key must be blacklisted"
    assert not check_reviewer_credentials("vtf-reviewer-secret-key-2026"), "Default key must be blacklisted"


def test_resource_exhaustion_dimensions_rejected():
    """Negative security test: Negative dimensions, excessive resolutions, or impossible defect counts must be rejected."""
    # 1. 20000x20000 resolution attempt -> 422 Unprocessable Entity
    resp1 = client.post("/api/v1/runs", json={
        "family": "manufacturing_defects",
        "count": 2,
        "defect_options": {"resolution": [20000, 20000]}
    })
    assert resp1.status_code == 422, "20,000x20,000 image request must be rejected"

    # 2. Negative dimensions -> 422
    resp2 = client.post("/api/v1/runs", json={
        "family": "manufacturing_defects",
        "count": 2,
        "defect_options": {"resolution": [-512, 512]}
    })
    assert resp2.status_code == 422, "Negative resolution must be rejected"

    # 3. max_instances < min_instances -> 422
    resp3 = client.post("/api/v1/runs", json={
        "family": "manufacturing_defects",
        "count": 2,
        "defect_options": {"min_instances": 5, "max_instances": 2}
    })
    assert resp3.status_code == 422, "max_instances < min_instances must be rejected"

    # 4. Unsupported defect class -> 422
    resp4 = client.post("/api/v1/runs", json={
        "family": "manufacturing_defects",
        "count": 2,
        "defect_options": {"classes": ["arbitrary_unknown_defect_class"]}
    })
    assert resp4.status_code == 422, "Unsupported defect class must be rejected"


def test_evidence_refs_leakage_prevented_in_public_export():
    """Security verification: Public task records must have empty evidence_refs to prevent instance count leakage."""
    spec = {
        "family": "charts",
        "task_types": ["order_statistic_label"],
        "difficulty_levels": [1],
        "count": 2,
        "seed": 77,
    }
    create_resp = client.post("/api/v1/runs", json=spec)
    assert create_resp.status_code == 200
    run_id = create_resp.json()["run_id"]

    # Check public task records endpoint
    tasks_resp = client.get(f"/api/v1/runs/{run_id}/tasks")
    assert tasks_resp.status_code == 200
    for task in tasks_resp.json():
        assert task.get("evidence_refs") == [], "Public tasks must not contain evidence_refs revealing defect counts"

    # Check public ZIP export
    export_resp = client.get(f"/api/v1/runs/{run_id}/export?include_answer_key=false&format=jsonl")
    assert export_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(export_resp.content)) as zf:
        content = zf.read("tasks.jsonl").decode("utf-8").strip()
        assert len(content) > 0, "Exported tasks.jsonl must not be empty"
        for line in content.split("\n"):
            if line.strip():
                t = json.loads(line.strip())
                assert t.get("evidence_refs") == [], "Public tasks.jsonl must not contain evidence_refs revealing defect counts"


def test_read_only_run_dir_lookup_has_no_filesystem_side_effects(tmp_path):
    """Phase 8.2: get_run_dir default lookup and unknown API lookups must NOT create directories."""
    from packages.benchmark.storage import BenchmarkStorage

    store = BenchmarkStorage(db_path=tmp_path / "db.sqlite", data_dir=tmp_path / "data")
    unknown_dir = store.get_run_dir("unknown_run_id_999")
    assert not unknown_dir.exists()

    with pytest.raises(ValueError):
        store.get_run_dir("../escape_attempt")
    with pytest.raises(ValueError):
        store.get_run_dir("bad/run")

    resp = client.get("/api/v1/runs/nonexistent_probe_run/images/task_1")
    assert resp.status_code == 404
    assert not (settings.data_dir / "runs" / "nonexistent_probe_run").exists()


def test_generation_auth_concurrency_timeout_and_quota_enforced(monkeypatch):
    """Phase 5: enforce generation auth when configured, concurrent job cap (429), and storage quota (507)."""
    from services.api.routers import runs as runs_router

    # 1. Production / auth-required generation rejects unauthenticated or invalid credentials
    monkeypatch.setattr(settings, "require_auth_for_generation", True)
    unauth = client.post("/api/v1/runs", json={"family": "gauges", "difficulty_levels": [1], "count": 1})
    assert unauth.status_code == 401
    bad_auth = client.post(
        "/api/v1/runs",
        json={"family": "gauges", "difficulty_levels": [1], "count": 1},
        headers={"X-Reviewer-Key": "wrong-key"},
    )
    assert bad_auth.status_code == 403

    # 2. Exceeding concurrent generation cap returns 429
    monkeypatch.setattr(settings, "require_auth_for_generation", False)
    monkeypatch.setattr(runs_router, "_active_generation_jobs", settings.max_concurrent_generation_jobs)
    busy = client.post("/api/v1/runs", json={"family": "gauges", "difficulty_levels": [1], "count": 1})
    assert busy.status_code == 429

    # 3. Storage quota / disk bound exceeded returns 507
    monkeypatch.setattr(runs_router, "_active_generation_jobs", 0)
    monkeypatch.setattr(settings, "max_disk_runs", 0)
    quota = client.post("/api/v1/runs", json={"family": "gauges", "difficulty_levels": [1], "count": 1})
    assert quota.status_code == 507


def test_export_file_backed_size_limit_enforced(tmp_path):
    """Phase 8.1: file-backed ZIP exporter respects max_archive_bytes without leaking temp files."""
    from packages.benchmark.exporter import DatasetExporter
    from packages.benchmark.orchestrator import BenchmarkOrchestrator
    from packages.benchmark.schemas import GenerationSpec
    from packages.benchmark.storage import BenchmarkStorage

    store = BenchmarkStorage(db_path=tmp_path / "exp.db", data_dir=tmp_path / "exp_data")
    manifest = BenchmarkOrchestrator(store).generate_run(
        GenerationSpec(family="charts", task_types=["order_statistic_label"], difficulty_levels=[1], count=2, seed=11),
        run_id="run_size_check",
    )
    run_dir = store.get_run_dir(manifest.run_id)
    with pytest.raises(ValueError, match="maximum size"):
        DatasetExporter.create_export_zip(run_dir, max_archive_bytes=10)


def test_live_evaluation_auth_and_budget_limits_enforced(monkeypatch):
    """Phase 6: production evaluation auth and configurable live task/rate/token caps fail closed."""
    spec = {"family": "charts", "task_types": ["order_statistic_label"], "difficulty_levels": [1], "count": 2, "seed": 21}
    create_resp = client.post("/api/v1/runs", json=spec)
    assert create_resp.status_code == 200
    run_id = create_resp.json()["run_id"]

    # 1. Production evaluation auth protects evaluation endpoints
    monkeypatch.setattr(settings, "require_auth_for_evaluations", True)
    assert client.get(f"/api/v1/runs/{run_id}/evaluations").status_code == 401
    assert client.post(f"/api/v1/runs/{run_id}/evaluations", json={"provider": "mock"}).status_code == 401
    assert client.get(f"/api/v1/runs/{run_id}/evaluations", headers={"X-Reviewer-Key": "bad"}).status_code == 403

    # 2. Live task cap / rate limit / token budget enforced before provider dispatch
    monkeypatch.setattr(settings, "require_auth_for_evaluations", False)
    monkeypatch.setattr(settings, "max_live_tasks_per_evaluation", 1)
    cap_resp = client.post(
        f"/api/v1/runs/{run_id}/evaluations",
        json={"provider": "groq", "api_key": "gsk_test_dummy", "sample_size": 2},
    )
    assert cap_resp.status_code == 400

    monkeypatch.setattr(settings, "max_live_tasks_per_evaluation", 100)
    from services.api.routers import evaluations as eval_router
    monkeypatch.setattr(eval_router.storage, "recent_live_usage", lambda window: {"requests": 200, "tokens": 100})
    rate_resp = client.post(
        f"/api/v1/runs/{run_id}/evaluations",
        json={"provider": "groq", "api_key": "gsk_test_dummy", "sample_size": 2},
    )
    assert rate_resp.status_code == 429

    monkeypatch.setattr(eval_router.storage, "recent_live_usage", lambda window: {"requests": 1, "tokens": 999999})
    tok_resp = client.post(
        f"/api/v1/runs/{run_id}/evaluations",
        json={"provider": "groq", "api_key": "gsk_test_dummy", "sample_size": 2},
    )
    assert tok_resp.status_code == 429

