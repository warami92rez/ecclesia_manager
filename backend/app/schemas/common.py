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


ALLOWED_OFFSETS = (
    0,
    1,
    7,
    14,
    30,
)  # días de anticipación de un recordatorio (reminder_rules.offset_days)


def clean_offsets(values: list[int]) -> list[int]:
    """Valida que las anticipaciones sean del conjunto permitido; sin repetidos, de mayor a menor."""
    bad = sorted(set(values) - set(ALLOWED_OFFSETS))
    if bad:
        raise ValueError(f"Anticipación no permitida: {bad}. Use {list(ALLOWED_OFFSETS)} días.")
    return sorted(set(values), reverse=True)
