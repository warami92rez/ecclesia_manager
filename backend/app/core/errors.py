"""Errores de aplicación y respuestas ``application/problem+json`` (RFC 9457).

Nunca se devuelven trazas, SQL ni valores enviados por el cliente.
"""

from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

PROBLEM_JSON = "application/problem+json"
log = get_logger(__name__)


class AppError(Exception):
    """Error de negocio con código estable para el cliente."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        title: str,
        detail: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail or title)
        self.status_code = status_code
        self.code = code
        self.title = title
        self.detail = detail
        self.headers = headers


def get_request_id(request: Request) -> str | None:
    value = request.scope.get("request_id")
    return value if isinstance(value, str) else None


def problem_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    title: str,
    detail: str | None = None,
    extra: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status_code,
        "code": code,
        "instance": request.url.path,
    }
    if detail is not None:
        body["detail"] = detail
    request_id = get_request_id(request)
    if request_id is not None:
        body["request_id"] = request_id
    if extra:
        body.update(extra)
    response_headers = dict(headers or {})
    if request_id:
        response_headers["X-Request-ID"] = request_id
    return JSONResponse(
        body, status_code=status_code, media_type=PROBLEM_JSON, headers=response_headers or None
    )


async def _handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    exc = cast(AppError, exc)
    return problem_response(
        request,
        status_code=exc.status_code,
        code=exc.code,
        title=exc.title,
        detail=exc.detail,
        headers=exc.headers,
    )


async def _handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    exc = cast(StarletteHTTPException, exc)
    titles = {
        400: "Solicitud inválida",
        401: "No autenticado",
        403: "Acceso denegado",
        404: "Recurso no encontrado",
        405: "Método no permitido",
        409: "Conflicto",
        429: "Demasiadas solicitudes",
    }
    return problem_response(
        request,
        status_code=exc.status_code,
        code=f"http_{exc.status_code}",
        title=titles.get(exc.status_code, "Error"),
    )


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    exc = cast(RequestValidationError, exc)
    # Solo ubicación, mensaje y tipo: nunca el valor recibido (podría contener datos sensibles).
    errors = [
        {"loc": [str(p) for p in e["loc"]], "msg": e["msg"], "type": e["type"]}
        for e in exc.errors()
    ]
    return problem_response(
        request,
        status_code=422,
        code="validation_error",
        title="Datos inválidos",
        extra={"errors": errors},
    )


async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.error(
        "request.unhandled_exception",
        exc_info=exc,
        request_id=get_request_id(request),
        path=request.url.path,
    )
    return problem_response(
        request, status_code=500, code="internal_error", title="Error interno del servidor"
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(Exception, _handle_unexpected)
