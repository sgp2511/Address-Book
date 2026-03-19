"""
ASGI middleware for request lifecycle logging.

Provides:
- **Request ID**: A unique UUID4 per request, injected into the log context
  via a ``contextvars.ContextVar`` and a custom ``logging.Filter``.  Every
  log line emitted while handling a request will contain this ID.
- **Request logging**: Logs method, path, status code, and duration (ms) on
  every completed request at INFO level.
"""

import logging
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("app.access")

# ---------------------------------------------------------------------------
# Context-variable for the current request ID
# ---------------------------------------------------------------------------
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    """Inject the current request ID into every log record.

    Attach this filter to the root logger so all handlers automatically
    include ``%(request_id)s`` in their output.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get("-")  # type: ignore[attr-defined]
        return True


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every HTTP request with a unique request ID and timing."""

    async def dispatch(self, request: Request, call_next) -> Response:  # noqa: ANN001
        # Generate and store a short request ID (first 8 chars of a UUID4).
        rid = uuid.uuid4().hex[:8]
        request_id_ctx.set(rid)

        # Attach to request state so exception handlers can access it too.
        request.state.request_id = rid

        start = time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000

        logger.info(
            "%s %s → %d (%.1fms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )

        # Echo the request ID back to the client for easier debugging.
        response.headers["X-Request-ID"] = rid
        return response
