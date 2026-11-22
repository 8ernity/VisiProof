"""API Security & Reviewer Authorization Dependencies."""

import hmac
from typing import Optional
from fastapi import Header, HTTPException, status
from services.api.config import settings

BLACKLISTED_KEYS = {
    "reviewer_dev_key_2026",
    "vtf-reviewer-secret-key-2026",
    "admin",
    "password",
    "secret",
    "12345678",
}


def check_reviewer_credentials(
    x_reviewer_key: Optional[str] = None,
    authorization: Optional[str] = None,
) -> bool:
    """Validate reviewer secret key against configured system secret via headers only.

    CRITICAL SECURITY REQUIREMENTS:
    1. Authentication credentials in URL query parameters are strictly forbidden.
    2. Comparison must be performed using constant-time comparison to prevent timing attacks.
    3. Known predictable keys are rejected immediately.
    4. If no server key is configured, all authorization attempts fail closed.
    """
    target_key = settings.reviewer_api_key.strip()
    if not target_key:
        return False

    if target_key.lower() in BLACKLISTED_KEYS:
        return False

    candidate_key = None
    if x_reviewer_key:
        candidate_key = x_reviewer_key.strip()
    elif authorization:
        parts = authorization.strip().split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            candidate_key = parts[1].strip()
        else:
            candidate_key = authorization.strip()

    if not candidate_key:
        return False

    if candidate_key.lower() in BLACKLISTED_KEYS:
        return False

    # Constant-time comparison
    return hmac.compare_digest(candidate_key, target_key)


def require_reviewer_auth(
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> str:
    """Enforce server-side administrative/reviewer authorization for privileged operations.

    Raises:
        HTTPException 401 if credentials are missing.
        HTTPException 403 if credentials are invalid or rejected.
    """
    if not x_reviewer_key and not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Reviewer authorization required. Provide 'X-Reviewer-Key' or 'Authorization: Bearer <key>'.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not check_reviewer_credentials(x_reviewer_key, authorization):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid reviewer authorization credentials.",
        )

    return "authorized_reviewer"


def optional_reviewer_auth(
    x_reviewer_key: Optional[str] = Header(None, alias="X-Reviewer-Key"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> bool:
    """Return True if valid reviewer credentials are provided, False otherwise."""
    return check_reviewer_credentials(x_reviewer_key, authorization)
