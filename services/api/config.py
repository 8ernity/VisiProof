"""API Server Configuration and Environment Settings."""

import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Settings(BaseModel):
    app_env: str = os.getenv("APP_ENV", "development")
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    web_origin: str = os.getenv("WEB_ORIGIN", "http://localhost:3000")
    allowed_origins: str = os.getenv("ALLOWED_ORIGINS", "")
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data")).resolve()
    db_path: Path = Path(os.getenv("DB_PATH", "./data/benchmark.db")).resolve()
    max_tasks_per_run: int = int(os.getenv("MAX_TASKS_PER_RUN", "100"))
    max_concurrent_generation_jobs: int = int(os.getenv("MAX_CONCURRENT_GENERATION_JOBS", "2"))
    generation_timeout_seconds: float = float(os.getenv("GENERATION_TIMEOUT_SECONDS", "180"))
    max_disk_runs: int = int(os.getenv("MAX_DISK_RUNS", "500"))
    max_storage_bytes: int = int(os.getenv("MAX_STORAGE_BYTES", str(2 * 1024 * 1024 * 1024)))
    min_free_disk_bytes: int = int(os.getenv("MIN_FREE_DISK_BYTES", str(50 * 1024 * 1024)))
    max_concurrent_exports: int = int(os.getenv("MAX_CONCURRENT_EXPORTS", "4"))
    max_export_archive_bytes: int = int(os.getenv("MAX_EXPORT_ARCHIVE_BYTES", str(250 * 1024 * 1024)))
    max_concurrent_live_evaluations: int = int(os.getenv("MAX_CONCURRENT_LIVE_EVALUATIONS", "2"))
    max_live_tasks_per_evaluation: int = int(os.getenv("MAX_LIVE_TASKS_PER_EVALUATION", "100"))
    max_live_requests_per_window: int = int(os.getenv("MAX_LIVE_REQUESTS_PER_WINDOW", "200"))
    live_rate_window_seconds: int = int(os.getenv("LIVE_RATE_WINDOW_SECONDS", "3600"))
    max_live_tokens_budget: int = int(os.getenv("MAX_LIVE_TOKENS_BUDGET", "500000"))
    max_evaluation_duration_seconds: float = float(os.getenv("MAX_EVALUATION_DURATION_SECONDS", "600"))
    require_auth_for_generation: Optional[bool] = None
    require_auth_for_evaluations: Optional[bool] = None
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    reviewer_api_key: str = os.getenv("REVIEWER_API_KEY", "")

    def is_production(self) -> bool:
        return self.app_env.lower() in ("production", "prod")

    def requires_generation_auth(self) -> bool:
        if self.require_auth_for_generation is not None:
            return self.require_auth_for_generation
        return _env_bool("REQUIRE_AUTH_FOR_GENERATION", self.is_production())

    def requires_evaluation_auth(self) -> bool:
        if self.require_auth_for_evaluations is not None:
            return self.require_auth_for_evaluations
        return _env_bool("REQUIRE_AUTH_FOR_EVALUATIONS", self.is_production())

    def cors_origins(self) -> list[str]:
        origins = {
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            f"http://localhost:{self.api_port}",
            f"http://127.0.0.1:{self.api_port}",
        }
        if self.web_origin.strip():
            origins.add(self.web_origin.strip().rstrip("/"))
        for extra in self.allowed_origins.split(","):
            item = extra.strip().rstrip("/")
            if item:
                origins.add(item)
        return sorted(origins)

    def validate_security(self) -> None:
        """Enforce strict security requirements on application startup.

        In production, a strong reviewer secret key is strictly mandatory.
        Default, predictable, or weak credentials cause immediate failure.
        """
        is_prod = self.app_env.lower() in ("production", "prod")
        key = self.reviewer_api_key.strip()

        # Reject any known predictable or weak credentials in all environments
        blacklisted_keys = {
            "reviewer_dev_key_2026",
            "vtf-reviewer-secret-key-2026",
            "admin",
            "password",
            "secret",
            "12345678",
        }
        if key and key.lower() in blacklisted_keys:
            raise RuntimeError(
                f"FATAL SECURITY ERROR: Configured REVIEWER_API_KEY is a known predictable secret. "
                "You must configure a strong, random secret key via the REVIEWER_API_KEY environment variable."
            )

        if is_prod:
            if not key or len(key) < 16:
                raise RuntimeError(
                    "FATAL SECURITY ERROR: In production mode, REVIEWER_API_KEY environment variable must be "
                    "configured with a strong secret key (at least 16 characters). "
                    "Startup aborted to prevent unauthorized access."
                )


settings = Settings()
