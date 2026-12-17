"""Esquemas compartidos de la API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Problem(BaseModel):
    """Cuerpo de error ``application/problem+json`` (RFC 9457)."""

    type: str = "about:blank"
    title: str
    status: int
    code: str = Field(description="Código estable, apto para lógica de cliente.")
    detail: str | None = None
    instance: str | None = None
    request_id: str | None = None


class LiveStatus(BaseModel):
    status: Literal["ok"]


class ReadyChecks(BaseModel):
    database: Literal["ok"]
    database_role: Literal["ok", "unchecked"]


class ReadyStatus(BaseModel):
    status: Literal["ready"]
    checks: ReadyChecks


class SystemStatus(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"service": "ipuc-api"}]})

    service: str
    version: str
    database: Literal["ok", "unavailable"]
