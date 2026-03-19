"""
FastAPI application entry point.

Responsibilities:
- Configure structured logging for the entire application.
- Create database tables on startup via the async lifespan context.
- Mount the address router and request-logging middleware.
- Register global exception handlers for consistent error responses.
- Expose the interactive Swagger UI at ``/docs``.
"""

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import engine
from app.exceptions import AddressNotFoundError
from app.middleware import RequestIdFilter, RequestLoggingMiddleware
from app.models import Base
from app.routers import addresses

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------


def _configure_logging() -> None:
    """Set up an industry-standard, human-readable text logging format.

    Format: ``TIMESTAMP | LEVEL | REQUEST_ID | LOGGER | MESSAGE``

    - Uses the level from ``settings.LOG_LEVEL``.
    - Writes to **stdout** so container runtimes / process managers capture it.
    - Includes a request ID placeholder populated by ``RequestIdFilter``
      from the middleware layer — every log line emitted within a request
      context will carry the same correlation ID.
    """
    log_format = (
        "%(asctime)s | %(levelname)-8s | %(request_id)-8s | %(name)-30s | %(message)s"
    )

    # Create a handler that writes to stdout, with the request ID filter
    # attached directly to the handler so every record it processes gets
    # a request_id attribute regardless of which logger emitted it.
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S"))
    handler.addFilter(RequestIdFilter())

    # Clear any pre-existing handlers on the root logger (avoids duplicates
    # when uvicorn reload is active) and install our handler.
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(settings.LOG_LEVEL.upper())
    root_logger.addHandler(handler)

    # Override uvicorn loggers so they propagate through our root handler
    # rather than using their own default formatters.
    for uvi_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvi_logger = logging.getLogger(uvi_name)
        uvi_logger.handlers.clear()
        uvi_logger.propagate = True

    # Quieten noisy third-party loggers.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


_configure_logging()

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lifespan – startup / shutdown
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler.

    **Startup**: creates all database tables if they do not yet exist.
    **Shutdown**: disposes of the database engine connection pool.
    """
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)

    # Create tables.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured at %s", settings.DATABASE_URL)

    yield  # ← Application is running.

    # Shutdown.
    await engine.dispose()
    logger.info("Database engine disposed – shutdown complete")


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "A RESTful address book API.  "
        "Supports CRUD operations on addresses with geographic coordinates "
        "and proximity-based search."
    ),
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Middleware (order matters — outermost first)
# ---------------------------------------------------------------------------

app.add_middleware(RequestLoggingMiddleware)


# ---------------------------------------------------------------------------
# Global exception handlers
# ---------------------------------------------------------------------------


@app.exception_handler(AddressNotFoundError)
async def address_not_found_handler(
    request: Request, exc: AddressNotFoundError
) -> JSONResponse:
    """Return a 404 response when a requested address does not exist."""
    logger.warning("Address not found: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": str(exc),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return a cleaner 422 response and log the validation failure."""
    logger.warning(
        "Validation error on %s %s: %s",
        request.method,
        request.url.path,
        exc.errors(),
    )
    # Strip the 'ctx' key which can contain non-JSON-serializable objects
    # (e.g. ValueError instances embedded by Pydantic validators).
    safe_errors = [
        {k: v for k, v in err.items() if k != "ctx"}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "detail": "Validation failed",
            "errors": safe_errors,
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Catch-all for unhandled exceptions – log the full traceback and return 500.

    Never exposes internal details to the client.
    """
    logger.exception(
        "Unhandled exception on %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


# ---------------------------------------------------------------------------
# Mount routers
# ---------------------------------------------------------------------------

app.include_router(addresses.router)


# ---------------------------------------------------------------------------
# Health check (optional convenience endpoint)
# ---------------------------------------------------------------------------


@app.get("/health", tags=["Health"], summary="Health check")
async def health_check():
    """Simple liveness probe."""
    return {"status": "healthy"}
