"""Reloj único de la aplicación (se sustituye en pruebas)."""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC)
