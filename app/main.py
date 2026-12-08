"""FastAPI application factory, middleware wiring, and static asset mount."""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from app.adapters.data_loader import load_knowledge_base
from app.api.deps import get_app_settings
from app.api.routes_explain import router as explain_router
from app.api.routes_health import router as health_router
from app.api.routes_machines import router as machines_router
from app.api.routes_plan import router as plan_router
from app.api.routes_voice import router as voice_router
from app.api.routes_workorder import router as workorder_router
from app.config import Settings, get_settings
from app.errors import register_exception_handlers
from app.security.body_limit import BodyLimitMiddleware
from app.security.headers import SecurityHeadersMiddleware
from app.security.ratelimit import RateLimitMiddleware, SlidingWindowRateLimiter

PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
_NO_CACHE_FILES = frozenset({"index.html", "sw.js"})
_GZIP_MIN_BYTES = 500


class CachedStaticFiles(StaticFiles):
    """StaticFiles mount applying no-cache to HTML/SW and 1h max-age to assets."""

    def __init__(self, directory: str, max_age: int) -> None:
        """Initialize static files mount with asset cache max-age."""
        super().__init__(directory=directory, html=True)
        self._max_age = max_age

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Serve static response with path-appropriate Cache-Control header."""
        response = await super().get_response(path, scope)
        filename = Path(path).name or "index.html"
        if filename in _NO_CACHE_FILES or path in ("", "."):
            response.headers["Cache-Control"] = "no-cache"
        else:
            response.headers["Cache-Control"] = f"public, max-age={self._max_age}"
        return response


def _configure_logging(level_name: str) -> None:
    """Configure structured root logging level."""
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def _add_middleware_and_routes(application: FastAPI, cfg: Settings) -> None:
    """Register security, compression, body-limit, rate-limit middleware and API routers."""
    limiter = SlidingWindowRateLimiter(cfg.rate_limit_requests, cfg.rate_limit_window_seconds)
    application.add_middleware(GZipMiddleware, minimum_size=_GZIP_MIN_BYTES)
    application.add_middleware(BodyLimitMiddleware, max_bytes=cfg.max_body_bytes)
    application.add_middleware(RateLimitMiddleware, limiter=limiter)
    application.add_middleware(SecurityHeadersMiddleware)
    routers = (health_router, machines_router, plan_router, workorder_router, voice_router)
    for router in (*routers, explain_router):
        application.include_router(router)


def create_app(settings: Settings | None = None, public_dir: Path = PUBLIC_DIR) -> FastAPI:
    """Create and configure the Yantra FastAPI application."""
    cfg = settings if settings is not None else get_settings()
    _configure_logging(cfg.log_level)
    load_knowledge_base()
    application = FastAPI(title="Yantra API", version=cfg.app_version)
    if settings is not None:
        application.dependency_overrides[get_app_settings] = lambda: cfg
    register_exception_handlers(application)
    _add_middleware_and_routes(application, cfg)
    if public_dir.exists():
        static = CachedStaticFiles(str(public_dir), cfg.static_cache_max_age_seconds)
        application.mount("/", static, name="static")
    return application


app = create_app()
