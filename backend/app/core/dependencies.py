import time
from collections import defaultdict
from threading import Lock
from typing import Generator, Optional

from fastapi import Header, HTTPException, Request, status

from app.core.config import settings
from app.core.database import SessionLocal


def get_db() -> Generator:
    """
    Dependency injector for SQLAlchemy database sessions.
    Ensures sessions are closed after the request completes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> str:
    """
    Enforces API key authentication on administrative/sensitive REST endpoints.
    Accepts key ONLY from the 'X-API-Key' HTTP header.
    Query-parameter authentication is strictly prohibited on REST routes.
    """
    if not x_api_key or x_api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Provide valid 'X-API-Key' header.",
            headers={"WWW-Authenticate": "ApiKey"}
        )
    return x_api_key


# In-memory sliding window rate limiter per client IP for upload endpoints
_rate_limit_lock = Lock()
_upload_timestamps_by_ip: dict[str, list[float]] = defaultdict(list)


def check_upload_rate_limit(request: Request):
    """
    Enforces basic per-IP sliding window rate limiting on file upload endpoints.
    Allows up to settings.RATE_LIMIT_UPLOAD_PER_MINUTE uploads per 60-second window.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    now = time.time()
    window_seconds = 60.0

    with _rate_limit_lock:
        recent = [t for t in _upload_timestamps_by_ip[client_ip] if now - t < window_seconds]
        if len(recent) >= settings.RATE_LIMIT_UPLOAD_PER_MINUTE:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Upload rate limit exceeded. Maximum {settings.RATE_LIMIT_UPLOAD_PER_MINUTE} "
                    f"uploads per minute per client IP. Please retry shortly."
                )
            )
        recent.append(now)
        _upload_timestamps_by_ip[client_ip] = recent


def reset_rate_limit_state():
    """Helper to clear rate limit tracker between unit tests."""
    with _rate_limit_lock:
        _upload_timestamps_by_ip.clear()

