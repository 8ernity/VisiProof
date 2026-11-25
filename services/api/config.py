"""API Server Configuration and Environment Settings."""

import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    app_env: str = os.getenv("APP_ENV", "development")
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    web_origin: str = os.getenv("WEB_ORIGIN", "http://localhost:3000")
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data")).resolve()
    db_path: Path = Path(os.getenv("DB_PATH", "./data/benchmark.db")).resolve()
    max_tasks_per_run: int = int(os.getenv("MAX_TASKS_PER_RUN", "100"))
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    reviewer_api_key: str = os.getenv("REVIEWER_API_KEY", "")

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
