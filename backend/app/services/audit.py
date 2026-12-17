"""Auditoría append-only (ADR-0014). Se invoca desde servicios, en la misma transacción que el cambio."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog

# Claves que nunca deben terminar en la bitácora, ni siquiera por descuido de quien llama.
_FORBIDDEN_KEY_PARTS = ("password", "token", "secret", "hash", "contrasena", "cookie")


def _check_metadata(metadata: dict[str, Any]) -> None:
    for key in metadata:
        lowered = key.lower()
        if any(part in lowered for part in _FORBIDDEN_KEY_PARTS):
            raise ValueError(f"La clave de auditoría '{key}' podría contener un secreto")


class AuditService:
    def __init__(self, session: Session) -> None:
        self._s = session

    def record(
        self,
        *,
        organization_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID | None = None,
        metadata: dict[str, Any] | None = None,
        ip: str | None = None,
        request_id: str | None = None,
    ) -> None:
        """Requiere que el contexto de tenant de la transacción sea ``organization_id`` (RLS lo verifica)."""
        metadata = metadata or {}
        _check_metadata(metadata)
        self._s.add(
            AuditLog(
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                metadata_=metadata,
                ip=ip,
                request_id=request_id,
            )
        )
        self._s.flush()
