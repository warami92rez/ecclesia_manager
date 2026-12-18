"""Dinero en la API (ADR-0011): decimales como **texto** («1250000.00»); el cliente formatea y nunca calcula."""

from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from pydantic import BeforeValidator, Field, PlainSerializer, WithJsonSchema


def _only_text(value: Any) -> Any:
    """Se aceptan solo cadenas decimales: un número JSON (coma flotante) podría perder centavos."""
    if isinstance(value, str):
        try:
            parsed = Decimal(value.strip())
        except InvalidOperation:
            raise ValueError("Importe no válido.") from None
        if not parsed.is_finite():
            raise ValueError("Importe no válido.")
        return parsed
    raise ValueError("El importe debe enviarse como texto, por ejemplo «1250000.00».")


def _as_text(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01")), "f")


_TEXT_SCHEMA = {
    "type": "string",
    "pattern": r"^\d{1,12}(\.\d{1,2})?$",
    "examples": ["1250000.00"],
}

# Importe estrictamente positivo con hasta 2 decimales y 12 enteros (NUMERIC(14,2)).
Money = Annotated[
    Decimal,
    BeforeValidator(_only_text),
    Field(gt=0, max_digits=14, decimal_places=2),
    PlainSerializer(_as_text, return_type=str, when_used="json"),
    WithJsonSchema(_TEXT_SCHEMA),
]
# Importe que puede ser cero (p. ej. meta de un proyecto).
MoneyOrZero = Annotated[
    Decimal,
    BeforeValidator(_only_text),
    Field(ge=0, max_digits=14, decimal_places=2),
    PlainSerializer(_as_text, return_type=str, when_used="json"),
    WithJsonSchema(_TEXT_SCHEMA),
]
# Importe de salida (sin restricciones de entrada).
MoneyOut = Annotated[
    Decimal,
    PlainSerializer(_as_text, return_type=str, when_used="json"),
    WithJsonSchema(_TEXT_SCHEMA),
]
