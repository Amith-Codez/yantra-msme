"""Request body size limit middleware returning 413 JSON error envelope."""

from fastapi import status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.errors import error_envelope


class BodyLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests whose payload exceeds max_bytes with HTTP 413."""

    def __init__(self, app: ASGIApp, max_bytes: int = 65536) -> None:
        """Initialize middleware with byte limit."""
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Validate Content-Length and buffered request body size."""
        raw_len = request.headers.get("content-length")
        if raw_len is not None:
            try:
                if int(raw_len) > self.max_bytes:
                    return _too_large_response()
            except ValueError:
                return _too_large_response()
        body = await request.body()
        if len(body) > self.max_bytes:
            return _too_large_response()
        return await call_next(request)


def _too_large_response() -> JSONResponse:
    """Build standard 413 error envelope."""
    return JSONResponse(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        content=error_envelope("payload_too_large", "Request body exceeds 64 KB limit."),
    )
