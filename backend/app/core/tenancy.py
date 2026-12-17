"""Contexto de tenant por transacción (ADR-0004).

``set_config(..., true)`` limita el valor a la transacción en curso: al hacer COMMIT/ROLLBACK desaparece y la
conexión vuelve al pool limpia. Sin contexto, ``app_current_org()`` es NULL y RLS no devuelve filas.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class TenantContext:
    organization_id: uuid.UUID | None
    user_id: uuid.UUID | None


def apply_tenant_context(
    session: Session, *, organization_id: uuid.UUID | None, user_id: uuid.UUID | None
) -> None:
    """Fija ``app.current_org`` y ``app.current_user`` para la transacción actual de ``session``."""
    session.execute(
        text(
            "SELECT set_config('app.current_org', :org, true), set_config('app.current_user', :usr, true)"
        ),
        {
            "org": str(organization_id) if organization_id else "",
            "usr": str(user_id) if user_id else "",
        },
    )
