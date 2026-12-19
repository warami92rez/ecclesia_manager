"""Resumen del panel de inicio.

Cada widget declara el permiso que lo habilita y la función que lo calcula. Los módulos que ya existen (calendario,
familia pastoral y tareas de la Fase 4; proyectos, finanzas y Secretaría de la Fase 5) consultan datos reales:
``empty`` si no hay registros, ``ready`` si los hay. La actividad reciente (Fase 6) sale de la
bitácora de auditoría. Un módulo que aún no existiera devolvería ``unavailable`` (nunca cifras de relleno).
"""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.errors import AppError
from app.core.permissions import Permission
from app.repositories.organizations import OrganizationRepository
from app.schemas.dashboard import DashboardItem, DashboardSummary, DashboardWidget, WidgetKey
from app.services.admin import AdminService
from app.services.bills import BillService
from app.services.calendar import CalendarService
from app.services.finance import FinanceService
from app.services.pastoral import PastoralService
from app.services.projects import ProjectService
from app.services.tasks import TaskService

UPCOMING_EVENT_DAYS = 14
UPCOMING_SPECIAL_DAYS = 30
MAX_ITEMS = 10
DUE_WINDOW_DAYS = (
    30  # compromisos y facturas: los vencidos y los que vencen en los próximos 30 días
)

_PROJECT_STATUS = {"planned": "Planeado", "active": "En curso", "on_hold": "En pausa"}


@dataclass(frozen=True)
class Scope:
    session: Session
    ctx: AuthContext
    zone: ZoneInfo
    now: dt.datetime


Provider = Callable[[Scope], DashboardWidget]


def _widget(key: WidgetKey, count: int, items: list[DashboardItem]) -> DashboardWidget:
    return DashboardWidget(key=key, state="ready" if count else "empty", count=count, items=items)


def _upcoming_events(scope: Scope) -> DashboardWidget:
    occurrences = CalendarService(scope.session, lambda: scope.now).occurrences(
        scope.now, scope.now + dt.timedelta(days=UPCOMING_EVENT_DAYS)
    )
    items = [
        DashboardItem(
            id=f"{o.event_id}:{o.original_start.isoformat()}",
            title=o.title,
            detail=o.category_name,
            date=o.starts_at.astimezone(scope.zone).date(),
            href="/calendario",
        )
        for o in occurrences[:MAX_ITEMS]
    ]
    return _widget(WidgetKey.UPCOMING_EVENTS, len(occurrences), items)


def _special_dates(scope: Scope) -> DashboardWidget:
    upcoming = PastoralService(scope.session, lambda: scope.now).upcoming(
        scope.ctx, days=UPCOMING_SPECIAL_DAYS
    )
    # Contenido mínimo (ADR-0018): título y fecha; sin nombres de personas ni años.
    items = [
        DashboardItem(
            id=f"{sd.id}:{day.isoformat()}",
            title=sd.title,
            detail=f"{years} años" if years is not None else None,
            date=day,
            href="/familia-pastoral",
        )
        for sd, day, years in upcoming[:MAX_ITEMS]
    ]
    return _widget(WidgetKey.SPECIAL_DATES, len(upcoming), items)


def _tasks(scope: Scope) -> DashboardWidget:
    service = TaskService(scope.session, lambda: scope.now)
    open_count, overdue = service.summary(scope.ctx)
    items = [
        DashboardItem(
            id=str(task.id),
            title=task.title,
            detail="Vencida" if task.is_overdue else task.category.name,
            date=task.due_at.astimezone(scope.zone).date() if task.due_at else None,
            href="/tareas",
        )
        for task in service.overdue_first(scope.ctx, MAX_ITEMS)
    ]
    return _widget(WidgetKey.TASKS, open_count, items).model_copy(update={"overdue_count": overdue})


def _projects(scope: Scope) -> DashboardWidget:
    projects, total = ProjectService(scope.session, lambda: scope.now).open_for_dashboard(
        scope.ctx, MAX_ITEMS
    )
    items = [
        DashboardItem(
            id=str(p.id),
            title=p.name,
            detail=("Atrasado" if p.is_overdue else _PROJECT_STATUS.get(p.status, p.status)),
            date=p.due_date,
            href="/proyectos",
        )
        for p in projects
    ]
    overdue = sum(1 for p in projects if p.is_overdue)
    return _widget(WidgetKey.PROJECTS, total, items).model_copy(update={"overdue_count": overdue})


def _due_commitments(scope: Scope) -> DashboardWidget:
    obligations, total, overdue = FinanceService(
        scope.session, lambda: scope.now
    ).due_for_dashboard(scope.ctx, DUE_WINDOW_DAYS, MAX_ITEMS)
    # Sin importes en el tablero: la cifra y su contexto están en la pantalla de Finanzas.
    items = [
        DashboardItem(
            id=str(o.id),
            title=o.title,
            detail="Vencida" if o.payment_status == "overdue" else o.counterparty,
            date=o.due_date,
            href="/finanzas",
        )
        for o in obligations
    ]
    return _widget(WidgetKey.DUE_COMMITMENTS, total, items).model_copy(
        update={"overdue_count": overdue}
    )


def _pending_utilities(scope: Scope) -> DashboardWidget:
    bills, total, overdue = BillService(scope.session, lambda: scope.now).due_for_dashboard(
        scope.ctx, DUE_WINDOW_DAYS, MAX_ITEMS
    )
    items = [
        DashboardItem(
            id=str(b.id),
            title=b.title,
            detail="Vencida"
            if b.payment_status == "overdue"
            else ("Valor por confirmar" if b.amount_pending else b.category.name),
            date=b.due_date,
            href="/secretaria",
        )
        for b in bills
    ]
    return _widget(WidgetKey.PENDING_UTILITIES, total, items).model_copy(
        update={"overdue_count": overdue}
    )


def _recent_activity(scope: Scope) -> DashboardWidget:
    # Solo acciones de la lista blanca, con su texto: nunca contenido de actas, datos pastorales ni lecturas.
    entries = AdminService(scope.session).recent_activity(MAX_ITEMS, scope.zone)
    items = [
        DashboardItem(
            id=str(e.id),
            title=e.summary,
            detail=e.actor,
            date=e.created_at.astimezone(scope.zone).date(),
            href=e.href,
        )
        for e in entries
    ]
    return _widget(WidgetKey.RECENT_ACTIVITY, len(items), items)


@dataclass(frozen=True)
class WidgetSpec:
    key: WidgetKey
    # El usuario ve el widget si tiene AL MENOS UNO de estos permisos.
    any_of: frozenset[Permission]
    provider: Provider


P = Permission

# Orden de presentación. Permisos según la matriz de docs/01-analisis-producto.md §1.3.
WIDGETS: tuple[WidgetSpec, ...] = (
    WidgetSpec(WidgetKey.UPCOMING_EVENTS, frozenset({P.EVENTS_READ}), _upcoming_events),
    WidgetSpec(WidgetKey.SPECIAL_DATES, frozenset({P.PASTORAL_READ}), _special_dates),
    WidgetSpec(WidgetKey.TASKS, frozenset({P.TASKS_READ, P.TASKS_READ_OWN}), _tasks),
    WidgetSpec(WidgetKey.PROJECTS, frozenset({P.PROJECTS_READ}), _projects),
    WidgetSpec(WidgetKey.DUE_COMMITMENTS, frozenset({P.FINANCE_READ}), _due_commitments),
    WidgetSpec(WidgetKey.PENDING_UTILITIES, frozenset({P.SECRETARIA_READ}), _pending_utilities),
    WidgetSpec(
        WidgetKey.RECENT_ACTIVITY,
        frozenset({P.AUDIT_READ}),
        _recent_activity,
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
        now = utcnow()
        scope = Scope(session=self._s, ctx=ctx, zone=ZoneInfo(timezone), now=now)
        widgets = [spec.provider(scope) for spec in WIDGETS if spec.any_of & ctx.permissions]
        return DashboardSummary(generated_at=now, timezone=timezone, widgets=widgets)
