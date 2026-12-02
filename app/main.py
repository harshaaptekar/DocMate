"""App factory: wires settings, resources, middleware and routers.

Run locally:  uvicorn app.main:app --reload
On AWS, Lambda Web Adapter runs the same command inside the container image.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware

from app.api.errors import register_error_handlers
from app.api.rest import router as rest_router
from app.api.rest.health import HEALTH_PATHS
from app.middleware import (
    AccessLogMiddleware,
    RateLimitMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
    UnhandledErrorMiddleware,
)
from app.resources import Resources
from app.shared.config import Settings, get_settings
from app.shared.logging import configure_logging


def build_middleware(settings: Settings, resources: Resources) -> list[Middleware]:
    """Listed outermost first. See docs/lld.md §2 for why this order."""
    return [
        Middleware(RequestIdMiddleware),
        Middleware(AccessLogMiddleware),
        Middleware(SecurityHeadersMiddleware, hsts=settings.is_prod),
        Middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID"],
            expose_headers=["X-Request-ID", "Retry-After", "RateLimit-Remaining"],
        ),
        Middleware(UnhandledErrorMiddleware),
        Middleware(RateLimitMiddleware, limiter=resources.rate_limiter, exempt_paths=HEALTH_PATHS),
    ]


def create_app(settings: Settings | None = None, resources: Resources | None = None) -> FastAPI:
    settings = settings or get_settings()
    resources = resources or Resources.from_settings(settings)
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await resources.close()

    app = FastAPI(
        title="DocMate API",
        version="0.1.0",
        lifespan=lifespan,
        middleware=build_middleware(settings, resources),
        docs_url=None if settings.is_prod else "/docs",
        redoc_url=None,
    )
    app.state.resources = resources
    register_error_handlers(app)
    app.include_router(rest_router)
    return app


app = create_app()
