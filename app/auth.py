"""Optional shared-secret auth: set API_TOKEN in .env to require it on /api/*.

Health stays open for uptime checks. This is intentionally simple — add a real
identity provider before exposing the API beyond localhost.
"""
from __future__ import annotations

from fastapi import Header, HTTPException

from app.config import get_settings


def require_token(x_api_token: str = Header(default="")) -> None:
    settings = get_settings()
    if settings.api_token and x_api_token != settings.api_token:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing X-API-Token header",
        )
