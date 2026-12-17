"""Estado público mínimo del sistema (lo consume la pantalla de inicio del frontend)."""

from typing import Literal

from fastapi import APIRouter, Request
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.schemas.common import SystemStatus

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=SystemStatus, summary="Versión y conectividad (público)")
def system_status(request: Request) -> SystemStatus:
    engine: Engine = request.app.state.engine
    database: Literal["ok", "unavailable"]
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "unavailable"
    return SystemStatus(service="ipuc-api", version=request.app.version, database=database)
