"""Per-IP sliding-window rate limiter for API routes."""

import time
from collections import deque
from collections.abc import Callable

from fastapi import status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.errors import error_envelope

_API_PREFIX = "/api/"
_MAX_TRACKED_IPS = 4096


class SlidingWindowRateLimiter:
    """In-memory per-key sliding-window request rate limiter."""

    def __init__(
        self,
        max_requests: int = 120,
        window_seconds: int = 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Initialize rate limiter with window bounds and clock."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        """Record a request for key and return True if within rate limit."""
        now = self._clock()
        cutoff = now - self.window_seconds
        if len(self._hits) > _MAX_TRACKED_IPS:
            self._prune(cutoff)
        bucket = self._hits.setdefault(key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True

    def _prune(self, cutoff: float) -> None:
        """Remove expired keys to bound memory usage."""
        stale = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
        for k in stale:
            del self._hits[k]


def _client_ip(request: Request) -> str:
    """Extract client IP address safely without trusting spoofed headers."""
    return request.client.host if request.client is not None else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply per-IP sliding-window rate limiting to /api/* endpoints."""

    def __init__(self, app: ASGIApp, limiter: SlidingWindowRateLimiter) -> None:
        """Initialize middleware with a SlidingWindowRateLimiter."""
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Reject requests exceeding the per-IP limit with 429 JSON error."""
        if request.url.path.startswith(_API_PREFIX) and not self.limiter.allow(_client_ip(request)):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=error_envelope(
                    "rate_limit_exceeded", "Rate limit exceeded. Try again soon."
                ),
            )
        return await call_next(request)
