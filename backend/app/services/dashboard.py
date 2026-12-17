"""Resumen del panel de inicio.

Cada widget declara el permiso que lo habilita y la función que lo calcula. Hoy ningún módulo de negocio
existe, así que todos devuelven ``unavailable`` (nunca cifras de relleno). Cuando llegue un módulo (fases 4 a 6)
se sustituye su ``provider`` por una consulta real sin tocar el contrato ni el frontend.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.errors import AppError
from app.core.permissions import Permission
from app.repositories.organizations import OrganizationRepository
from app.schemas.dashboard import DashboardSummary, DashboardWidget, WidgetKey

Provider = Callable[[Session, uuid.UUID], DashboardWidget]


def _unavailable(key: WidgetKey) -> Provider:
    def provider(_session: Session, _organization_id: uuid.UUID) -> DashboardWidget:
        return DashboardWidget(key=key, state="unavailable", count=0, items=[])

    return provider


@dataclass(frozen=True)
class WidgetSpec:
    key: WidgetKey
    # El usuario ve el widget si tiene AL MENOS UNO de estos permisos.
    any_of: frozenset[Permission]
    provider: Provider


P = Permission

# Orden de presentación. Permisos según la matriz de docs/01-analisis-producto.md §1.3.
WIDGETS: tuple[WidgetSpec, ...] = (
    WidgetSpec(
        WidgetKey.UPCOMING_EVENTS,
        frozenset({P.EVENTS_READ}),
        _unavailable(WidgetKey.UPCOMING_EVENTS),
    ),
    WidgetSpec(
        WidgetKey.SPECIAL_DATES, frozenset({P.PASTORAL_READ}), _unavailable(WidgetKey.SPECIAL_DATES)
    ),
    WidgetSpec(
        WidgetKey.TASKS, frozenset({P.TASKS_READ, P.TASKS_READ_OWN}), _unavailable(WidgetKey.TASKS)
    ),
    WidgetSpec(WidgetKey.PROJECTS, frozenset({P.PROJECTS_READ}), _unavailable(WidgetKey.PROJECTS)),
    WidgetSpec(
        WidgetKey.DUE_COMMITMENTS,
        frozenset({P.FINANCE_READ}),
        _unavailable(WidgetKey.DUE_COMMITMENTS),
    ),
    WidgetSpec(
        WidgetKey.PENDING_UTILITIES,
        frozenset({P.SECRETARIA_READ}),
        _unavailable(WidgetKey.PENDING_UTILITIES),
    ),
    WidgetSpec(
        WidgetKey.RECENT_ACTIVITY,
        frozenset({P.AUDIT_READ}),
        _unavailable(WidgetKey.RECENT_ACTIVITY),
    ),
)


class DashboardService:
    def __init__(self, session: Session) -> None:
        self._s = session
        self._orgs = OrganizationRepository(session)

    def summary(self, ctx: AuthContext) -> DashboardSummary:
        organization_id = ctx.organization_id
        if organization_id is None:  # require_permission ya lo impide; defensa en profundidad
            raise AppError(
                status_code=403, code="organization_required", title="Seleccione una iglesia"
            )
        timezone = self._orgs.timezone_of(organization_id)
        if timezone is None:
            raise AppError(
                status_code=404, code="organization_not_found", title="Iglesia no encontrada"
            )
        widgets = [
            spec.provider(self._s, organization_id)
            for spec in WIDGETS
            if spec.any_of & ctx.permissions
        ]
        return DashboardSummary(generated_at=utcnow(), timezone=timezone, widgets=widgets)
