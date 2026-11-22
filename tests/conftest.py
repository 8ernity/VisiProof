"""Pytest test suite configuration and test fixtures."""

import os
import pytest

TEST_REVIEWER_KEY = "test-strong-reviewer-key-987654321"
os.environ["REVIEWER_API_KEY"] = TEST_REVIEWER_KEY
os.environ["APP_ENV"] = "test"

from services.api.config import settings
settings.reviewer_api_key = TEST_REVIEWER_KEY
settings.app_env = "test"
