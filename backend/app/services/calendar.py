"""Eventos del calendario: CRUD, expansión de ocurrencias y cancelaciones (C-01 a C-07)."""

import datetime as dt
import uuid
from collections.abc import Callable
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.errors import AppError
from app.core.permissions import Permission
from app.core.recurrence import (
    Recurrence,
    RecurrenceError,
    occurrence_starts,
    parse_rrule_text,
    special_date_occurrences,
    to_rrule_text,
    years_on,
)
from app.models import Event
from app.repositories.calendar import CalendarRepository
from app.repositories.lookups import LookupRepository
from app.repositories.organizations import OrganizationRepository
from app.repositories.pastoral import PastoralRepository
from app.repositories.reminders import ReminderRepository
from app.schemas.calendar import (
    CalendarOut,
    EventBody,
    EventOut,
    OccurrenceOut,
    RecurrenceBody,
    SpecialDateOccurrenceOut,
)
from app.schemas.lookups import CategoryRef, MemberRef
from app.services.audit import AuditService
from app.services.common import conflict, invalid, not_found, require_org

Clock = Callable[[], dt.datetime]

MAX_RANGE_DAYS = 366
MAX_OCCURRENCES = 2000


def _recurrence_body(rule_text: str | None) -> RecurrenceBody | None:
    if rule_text is None:
        return None
    rule = parse_rrule_text(rule_text)
    return RecurrenceBody(
        frequency=rule.frequency,
        interval=rule.interval,
        weekdays=list(rule.weekdays),
        monthly_mode=rule.monthly_mode,
        until=rule.until,
        count=rule.count,
    )


def _local_midnight(value: dt.datetime, zone: ZoneInfo) -> dt.datetime:
    local = value.astimezone(zone)
    return dt.datetime.combine(local.date(), dt.time(0, 0), tzinfo=zone).astimezone(dt.UTC)


class CalendarService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._events = CalendarRepository(session)
        self._lookups = LookupRepository(session)
        self._orgs = OrganizationRepository(session)
        self._reminders = ReminderRepository(session)
        self._pastoral = PastoralRepository(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ escritura
    def create(self, ctx: AuthContext, body: EventBody) -> EventOut:
        organization_id = require_org(ctx)
        timezone = self._org_timezone(organization_id)
        event = Event(
            organization_id=organization_id,
            created_by=ctx.user_id,
            timezone=timezone,
            status="scheduled",
        )
        self._apply(event, body, ZoneInfo(timezone))
        self._events.add(event)
        self._reminders.replace(
            organization_id=organization_id, offsets=body.reminder_offsets, event_id=event.id
        )
        self._record(ctx, "event.created", event)
        return self._out(event)

    def update(self, ctx: AuthContext, event_id: uuid.UUID, body: EventBody) -> EventOut:
        event = self._editable(event_id)
        old_timing = (event.starts_at, event.recurrence_rule)
        self._apply(event, body, ZoneInfo(event.timezone))
        self._s.flush()
        if old_timing != (event.starts_at, event.recurrence_rule):
            # Las cancelaciones se identifican por el inicio original: si la serie cambió ya no corresponden.
            self._events.delete_exceptions(event.id)
        self._reminders.replace(
            organization_id=event.organization_id, offsets=body.reminder_offsets, event_id=event.id
        )
        self._record(ctx, "event.updated", event)
        return self._out(event)

    def cancel_series(self, ctx: AuthContext, event_id: uuid.UUID) -> EventOut:
        event = self._editable(event_id)
        event.status = "cancelled"
        self._s.flush()
        self._record(ctx, "event.cancelled", event)
        return self._out(event)

    def cancel_occurrence(
        self, ctx: AuthContext, event_id: uuid.UUID, original_start: dt.datetime
    ) -> EventOut:
        event = self._editable(event_id)
        if event.recurrence_rule is None:
            invalid(
                "event_not_recurring",
                "El evento no es recurrente",
                "Para un evento único use «Cancelar evento».",
            )
        starts = list(
            occurrence_starts(
                starts_at=event.starts_at,
                rule_text=event.recurrence_rule,
                zone=ZoneInfo(event.timezone),
                window_start=original_start,
                window_end=original_start + dt.timedelta(seconds=1),
                duration=dt.timedelta(0),
            )
        )
        if original_start not in starts:
            invalid("occurrence_not_found", "Esa ocurrencia no existe en la serie")
        if self._events.has_exception(event.id, original_start):
            conflict("occurrence_already_cancelled", "Esa ocurrencia ya estaba cancelada")
        self._events.add_exception(
            organization_id=event.organization_id,
            event_id=event.id,
            original_start=original_start,
            user_id=ctx.user_id,
        )
        self._record(
            ctx, "event.occurrence_cancelled", event, {"original_start": original_start.isoformat()}
        )
        return self._out(event)

    def complete(self, ctx: AuthContext, event_id: uuid.UUID) -> EventOut:
        event = self._editable(event_id)
        if event.recurrence_rule is not None:
            conflict(
                "recurring_event_cannot_be_completed",
                "Un evento recurrente no se marca como atendido",
                "Cancele ocurrencias concretas o la serie completa.",
            )
        event.status = "completed"
        self._s.flush()
        self._record(ctx, "event.completed", event)
        return self._out(event)

    def reopen(self, ctx: AuthContext, event_id: uuid.UUID) -> EventOut:
        event = self._get(event_id)
        if event.status != "completed":
            conflict("event_not_completed", "El evento no está marcado como atendido")
        event.status = "scheduled"
        self._s.flush()
        self._record(ctx, "event.reopened", event)
        return self._out(event)

    # ------------------------------------------------------------------ lectura
    def get(self, event_id: uuid.UUID) -> EventOut:
        return self._out(self._get(event_id))

    def calendar(
        self,
        ctx: AuthContext,
        range_start: dt.datetime,
        range_end: dt.datetime,
        category_id: uuid.UUID | None,
    ) -> CalendarOut:
        organization_id = require_org(ctx)
        if range_end <= range_start:
            invalid("invalid_range", "El rango de fechas no es válido")
        if range_end - range_start > dt.timedelta(days=MAX_RANGE_DAYS):
            invalid(
                "range_too_large", "El rango es demasiado grande", f"Máximo {MAX_RANGE_DAYS} días."
            )
        timezone = self._org_timezone(organization_id)
        zone = ZoneInfo(timezone)
        occurrences = self.occurrences(range_start, range_end, category_id)
        special: list[SpecialDateOccurrenceOut] = []
        if Permission.PASTORAL_READ in ctx.permissions and category_id is None:
            special = self._special_dates_between(
                range_start.astimezone(zone).date(), range_end.astimezone(zone).date()
            )
            if special:
                self._audit.record(
                    organization_id=organization_id,
                    actor_user_id=ctx.user_id,
                    action="pastoral.viewed",
                    entity_type="special_date",
                    metadata={"source": "calendar", "count": len(special)},
                    ip=ctx.ip,
                    request_id=ctx.request_id,
                )
        return CalendarOut(
            range_start=range_start,
            range_end=range_end,
            timezone=timezone,
            occurrences=occurrences,
            special_dates=special,
        )

    def occurrences(
        self,
        window_start: dt.datetime,
        window_end: dt.datetime,
        category_id: uuid.UUID | None = None,
    ) -> list[OccurrenceOut]:
        """Ocurrencias expandidas de eventos no cancelados que se solapan con ``[window_start, window_end)``."""
        events = self._events.candidates(window_start, window_end, category_id)
        cancelled = self._events.cancelled_starts([e.id for e in events])
        categories = self._lookups.category_map({e.category_id for e in events})
        names = self._lookups.member_names(
            {e.responsible_membership_id for e in events if e.responsible_membership_id}
        )
        result: list[OccurrenceOut] = []
        for event in events:
            duration = (event.ends_at - event.starts_at) if event.ends_at else dt.timedelta(0)
            category = categories[event.category_id]
            for start in occurrence_starts(
                starts_at=event.starts_at,
                rule_text=event.recurrence_rule,
                zone=ZoneInfo(event.timezone),
                window_start=window_start,
                window_end=window_end,
                duration=duration,
            ):
                if (event.id, start) in cancelled:
                    continue
                if len(result) >= MAX_OCCURRENCES:
                    invalid(
                        "too_many_occurrences",
                        "Hay demasiadas ocurrencias en ese rango",
                        "Acorte el rango de fechas.",
                    )
                result.append(
                    OccurrenceOut(
                        event_id=event.id,
                        original_start=start,
                        title=event.title,
                        category_id=category.id,
                        category_name=category.name,
                        color=category.color,
                        starts_at=start,
                        ends_at=(start + duration) if event.ends_at else None,
                        all_day=event.all_day,
                        is_recurring=event.recurrence_rule is not None,
                        status="completed" if event.status == "completed" else "scheduled",
                        responsible_name=names.get(event.responsible_membership_id)
                        if event.responsible_membership_id
                        else None,
                    )
                )
        result.sort(key=lambda o: (o.starts_at, o.title))
        return result

    # ------------------------------------------------------------------ internos
    def _special_dates_between(
        self, first: dt.date, last: dt.date
    ) -> list[SpecialDateOccurrenceOut]:
        found: list[SpecialDateOccurrenceOut] = []
        for sd in self._pastoral.special_dates(include_archived=False):
            for day in special_date_occurrences(
                month=sd.month,
                day=sd.day,
                year=sd.year,
                recurs_annually=sd.recurs_annually,
                first=first,
                last=last,
            ):
                found.append(
                    SpecialDateOccurrenceOut(
                        special_date_id=sd.id,
                        title=sd.title,
                        kind=sd.kind,
                        date=day,
                        years=years_on(day, sd.year),
                    )
                )
        found.sort(key=lambda o: (o.date, o.title))
        return found

    def _org_timezone(self, organization_id: uuid.UUID) -> str:
        timezone = self._orgs.timezone_of(organization_id)
        if timezone is None:
            not_found("organization_not_found", "Iglesia no encontrada")
        return timezone

    def _get(self, event_id: uuid.UUID) -> Event:
        event = self._events.get(event_id)
        if event is None:
            not_found("event_not_found", "Evento no encontrado")
        return event

    def _editable(self, event_id: uuid.UUID) -> Event:
        event = self._get(event_id)
        if event.status == "cancelled":
            conflict("event_cancelled", "El evento está cancelado")
        return event

    def _apply(self, event: Event, body: EventBody, zone: ZoneInfo) -> None:
        category = self._lookups.category(body.category_id)
        if category is None or category.scope != "event" or category.archived_at is not None:
            invalid(
                "invalid_category", "Categoría no válida", "Elija una categoría de eventos activa."
            )
        if body.responsible_membership_id is not None and (
            self._lookups.active_member(body.responsible_membership_id) is None
        ):
            invalid(
                "invalid_responsible", "Responsable no válido", "Elija una persona de la iglesia."
            )
        starts_at, ends_at = (
            body.starts_at.astimezone(dt.UTC),
            (body.ends_at.astimezone(dt.UTC) if body.ends_at else None),
        )
        if body.all_day:
            starts_at = _local_midnight(starts_at, zone)
            ends_at = _local_midnight(ends_at, zone) if ends_at else None
            if ends_at is not None and ends_at < starts_at:
                invalid("invalid_range", "El fin no puede ser anterior al inicio")
        rule_text: str | None = None
        if body.recurrence is not None:
            try:
                rule = Recurrence(**body.recurrence.model_dump(mode="python"))
                rule_text = to_rrule_text(rule, starts_at.astimezone(zone).replace(tzinfo=None))
            except RecurrenceError as exc:
                raise AppError(
                    status_code=422,
                    code="invalid_recurrence",
                    title="La repetición no es válida",
                    detail=str(exc),
                ) from exc
        event.title = body.title
        event.description = body.description
        event.category_id = category.id
        event.starts_at = starts_at
        event.ends_at = ends_at
        event.all_day = body.all_day
        event.recurrence_rule = rule_text
        event.responsible_membership_id = body.responsible_membership_id

    def _out(self, event: Event) -> EventOut:
        category = self._lookups.category(event.category_id)
        if category is None:  # la FK compuesta lo impide; por seguridad no se inventa una categoría
            raise AppError(status_code=500, code="inconsistent_data", title="Datos inconsistentes")
        responsible = None
        if event.responsible_membership_id is not None:
            names = self._lookups.member_names({event.responsible_membership_id})
            name = names.get(event.responsible_membership_id)
            if name is not None:
                responsible = MemberRef(id=event.responsible_membership_id, full_name=name)
        offsets = self._reminders.offsets(event_ids=[event.id]).get(event.id, [])
        return EventOut(
            id=event.id,
            title=event.title,
            description=event.description,
            category=CategoryRef(id=category.id, name=category.name, color=category.color),
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            all_day=event.all_day,
            timezone=event.timezone,
            recurrence=_recurrence_body(event.recurrence_rule),
            responsible=responsible,
            status=event.status,
            reminder_offsets=offsets,
            created_at=event.created_at,
            updated_at=event.updated_at,
        )

    def _record(
        self, ctx: AuthContext, action: str, event: Event, extra: dict[str, str] | None = None
    ) -> None:
        self._audit.record(
            organization_id=event.organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type="event",
            entity_id=event.id,
            metadata=extra or {},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
