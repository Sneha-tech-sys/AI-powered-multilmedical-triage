"""Fixed-window rate limiting shared by all workers through Redis, with an in-process fallback.

Used to stop password guessing on login, account spam on register, and LLM cost abuse on chat and
report analysis. Keys are per user when logged in, otherwise per client IP.
"""
from __future__ import annotations

import threading
import time

from fastapi import HTTPException, Request, status

from app.config import get_settings

_local_guard = threading.Lock()
_local_windows: dict[str, tuple[float, int]] = {}
_LOCAL_MAX_KEYS = 50_000


def client_ip(request: Request) -> str:
    """Client address, honouring PROXY_HOPS trusted reverse proxies that append to X-Forwarded-For."""
    settings = get_settings()
    if settings.CLIENT_IP_HEADER:
        cdn_ip = request.headers.get(settings.CLIENT_IP_HEADER, "").strip()
        if cdn_ip:
            return cdn_ip
    hops = settings.PROXY_HOPS
    if hops > 0:
        forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(forwarded) >= hops:
            # Entries left of what our own proxies appended are client-controlled and can be forged.
            return forwarded[-hops]
    return request.client.host if request.client else "unknown"


def _hit_local(key: str, window_seconds: int) -> int:
    now = time.time()
    with _local_guard:
        if len(_local_windows) > _LOCAL_MAX_KEYS:
            for k in [k for k, (exp, _) in _local_windows.items() if exp <= now]:
                _local_windows.pop(k, None)
        expires, count = _local_windows.get(key, (0.0, 0))
        if expires <= now:
            expires, count = now + window_seconds, 0
        count += 1
        _local_windows[key] = (expires, count)
        return count


def _hit(key: str, window_seconds: int) -> int:
    from app.services.booking_service import get_redis_client  # local import: avoids an import cycle

    client = get_redis_client()
    if client is not None:
        try:
            pipe = client.pipeline()
            pipe.incr(key)
            pipe.expire(key, window_seconds)  # key already carries the window index
            count, _ = pipe.execute()
            return int(count)
        except Exception:
            pass
    return _hit_local(key, window_seconds)


def check_rate_limit(scope: str, identity: str, limit: int, window_seconds: int) -> None:
    """Raise 429 once `identity` has made more than `limit` calls to `scope` in the current window."""
    if not get_settings().RATE_LIMIT_ENABLED:
        return
    window = int(time.time() // window_seconds)
    count = _hit(f"ratelimit:{scope}:{identity}:{window}", window_seconds)
    if count > limit:
        retry_after = window_seconds - int(time.time() % window_seconds)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
            headers={"Retry-After": str(max(retry_after, 1))},
        )


def rate_limit(scope: str, limit: int, window_seconds: int):
    """FastAPI dependency limiting calls per client IP."""

    def _dependency(request: Request) -> None:
        check_rate_limit(scope, client_ip(request), limit, window_seconds)

    return _dependency


def reset_local_rate_limits() -> None:
    """Test helper."""
    with _local_guard:
        _local_windows.clear()
