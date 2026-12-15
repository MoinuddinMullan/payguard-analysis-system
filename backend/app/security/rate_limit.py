"""In-memory sliding-window rate limiter (single-process; Master Prompt §6.2)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.config import get_settings
from app.utils.errors import RateLimitedError


class SlidingWindowRateLimiter:
    """Thread-safe per-process sliding window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str, max_attempts: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._events[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_attempts:
                retry_after = max(1, int(q[0] + window_seconds - now) + 1)
                raise RateLimitedError(retry_after)
            q.append(now)

    def reset(self, prefix: str | None = None) -> None:
        with self._lock:
            if prefix is None:
                self._events.clear()
            else:
                for k in [key for key in self._events if key.startswith(prefix)]:
                    del self._events[k]


rate_limiter = SlidingWindowRateLimiter()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check_login_rate_limit(request: Request, identifier: str) -> None:
    settings = get_settings()
    ip = client_ip(request)
    norm_id = identifier.strip().lower()
    key = f"login:{ip}:{norm_id}"
    rate_limiter.check_and_record(
        key,
        max_attempts=settings.LOGIN_RATE_LIMIT_ATTEMPTS,
        window_seconds=settings.LOGIN_RATE_LIMIT_WINDOW_MINUTES * 60,
    )


def check_register_rate_limit(request: Request) -> None:
    settings = get_settings()
    ip = client_ip(request)
    key = f"register:{ip}"
    rate_limiter.check_and_record(
        key,
        max_attempts=settings.REGISTER_RATE_LIMIT_ATTEMPTS,
        window_seconds=settings.REGISTER_RATE_LIMIT_WINDOW_MINUTES * 60,
    )


def limit_endpoint(bucket: str, max_attempts: int, window_seconds: int):
    def _dep(request: Request) -> None:
        key = f"{bucket}:{client_ip(request)}"
        rate_limiter.check_and_record(key, max_attempts=max_attempts, window_seconds=window_seconds)

    return _dep
