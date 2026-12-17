"""Punto de entrada de la API: ``uvicorn app.main:create_app --factory``."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import api_router
from app.api.v1 import health as health_routes
from app.core.config import Settings, get_settings
from app.core.db import create_db_engine, create_session_factory
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.core.security import PasswordService

APP_VERSION = "0.2.0"
log = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(settings)
        app.state.settings = settings
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.passwords = PasswordService(settings)
        log.info("api.started", environment=settings.environment, version=APP_VERSION)
        try:
            yield
        finally:
            engine.dispose()
            log.info("api.stopped")

    app = FastAPI(
        title="IPUC Barrios Unidos — API",
        version=APP_VERSION,
        description="API REST de la plataforma de gestión eclesial (multi-tenant).",
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs" if settings.docs_enabled else None,
        redoc_url=None,
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)
    app.include_router(health_routes.router)
    app.include_router(api_router)
    return app
