"""Health checks para Railway/Docker (sin autenticación, sin información sensible)."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.db import fetch_database_role
from app.core.errors import PROBLEM_JSON, problem_response
from app.core.logging import get_logger
from app.schemas.common import LiveStatus, Problem, ReadyChecks, ReadyStatus

router = APIRouter(tags=["health"])
log = get_logger(__name__)


@router.get("/health/live", response_model=LiveStatus, summary="El proceso responde")
def live() -> LiveStatus:
    return LiveStatus(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadyStatus,
    responses={503: {"model": Problem, "content": {PROBLEM_JSON: {}}}},
    summary="Listo para recibir tráfico (BD accesible y rol de BD seguro)",
)
def ready(request: Request) -> ReadyStatus | JSONResponse:
    engine: Engine = request.app.state.engine
    settings: Settings = request.app.state.settings
    try:
        with engine.connect() as connection:
            role = fetch_database_role(connection)
    except SQLAlchemyError:
        log.warning("health.ready.database_unavailable")
        return problem_response(
            request,
            status_code=503,
            code="database_unavailable",
            title="Base de datos no disponible",
        )

    if settings.enforce_safe_db_role and not role.is_safe:
        # RLS no protegería nada con este rol: no se debe recibir tráfico (ADR-0004).
        log.error("health.ready.unsafe_database_role", role=role.name)
        return problem_response(
            request,
            status_code=503,
            code="unsafe_database_role",
            title="El rol de base de datos ignora Row-Level Security",
        )

    return ReadyStatus(
        status="ready",
        checks=ReadyChecks(
            database="ok",
            database_role="ok" if settings.enforce_safe_db_role else "unchecked",
        ),
    )
