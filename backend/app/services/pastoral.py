"""Familia pastoral (P-01 a P-04). El permiso ``pastoral:*`` lo exige la capa API; aquí se audita (ADR-0018)."""

import datetime as dt
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.recurrence import special_date_occurrences, years_on
from app.models import PeopleRecord, SpecialDate
from app.repositories.organizations import OrganizationRepository
from app.repositories.pastoral import PastoralRepository
from app.repositories.reminders import ReminderRepository
from app.schemas.pastoral import PersonBody, PersonOut, SpecialDateBody, SpecialDateOut
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import invalid, not_found, require_org


class PastoralService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._repo = PastoralRepository(session)
        self._reminders = ReminderRepository(session)
        self._orgs = OrganizationRepository(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ personas
    def list_people(self, ctx: AuthContext, *, include_archived: bool) -> list[PersonOut]:
        people = self._repo.people(include_archived=include_archived)
        self._viewed(ctx, "people_record", len(people))
        return [self._person_out(p) for p in people]

    def create_person(self, ctx: AuthContext, body: PersonBody) -> PersonOut:
        person = self._repo.add_person(
            PeopleRecord(
                organization_id=require_org(ctx),
                display_name=body.display_name,
                relationship=body.relationship,
                created_by=ctx.user_id,
            )
        )
        self._changed(ctx, "pastoral.person_created", "people_record", person.id)
        return self._person_out(person)

    def update_person(self, ctx: AuthContext, person_id: uuid.UUID, body: PersonBody) -> PersonOut:
        person = self._person(person_id)
        person.display_name = body.display_name
        person.relationship = body.relationship
        self._s.flush()
        self._changed(ctx, "pastoral.person_updated", "people_record", person.id)
        return self._person_out(person)

    def archive_person(self, ctx: AuthContext, person_id: uuid.UUID) -> PersonOut:
        person = self._person(person_id)
        person.archived_at = person.archived_at or self._now()
        self._s.flush()
        self._changed(ctx, "pastoral.person_archived", "people_record", person.id)
        return self._person_out(person)

    # ------------------------------------------------------------------ fechas especiales
    def list_special_dates(
        self, ctx: AuthContext, *, include_archived: bool
    ) -> list[SpecialDateOut]:
        rows = self._repo.special_dates(include_archived=include_archived)
        self._viewed(ctx, "special_date", len(rows))
        return self._special_outs(rows, ctx)

    def create_special_date(self, ctx: AuthContext, body: SpecialDateBody) -> SpecialDateOut:
        organization_id = require_org(ctx)
        self._check_person(body.person_id)
        special = self._repo.add_special_date(
            SpecialDate(
                organization_id=organization_id,
                created_by=ctx.user_id,
                **self._fields(body),
            )
        )
        self._reminders.replace(
            organization_id=organization_id,
            offsets=body.reminder_offsets,
            special_date_id=special.id,
        )
        self._changed(ctx, "pastoral.special_date_created", "special_date", special.id)
        return self._special_outs([special], ctx)[0]

    def update_special_date(
        self, ctx: AuthContext, special_date_id: uuid.UUID, body: SpecialDateBody
    ) -> SpecialDateOut:
        special = self._special(special_date_id)
        self._check_person(body.person_id)
        for name, value in self._fields(body).items():
            setattr(special, name, value)
        self._s.flush()
        self._reminders.replace(
            organization_id=special.organization_id,
            offsets=body.reminder_offsets,
            special_date_id=special.id,
        )
        self._changed(ctx, "pastoral.special_date_updated", "special_date", special.id)
        return self._special_outs([special], ctx)[0]

    def archive_special_date(self, ctx: AuthContext, special_date_id: uuid.UUID) -> SpecialDateOut:
        special = self._special(special_date_id)
        special.archived_at = special.archived_at or self._now()
        self._s.flush()
        self._changed(ctx, "pastoral.special_date_archived", "special_date", special.id)
        return self._special_outs([special], ctx)[0]

    # ------------------------------------------------------------------ próximas (panel de inicio)
    def upcoming(
        self, ctx: AuthContext, *, days: int
    ) -> list[tuple[SpecialDate, dt.date, int | None]]:
        """Fechas especiales de los próximos ``days`` días (fecha local de la iglesia), ordenadas."""
        today = self._today(require_org(ctx))
        last = today + dt.timedelta(days=days)
        found: list[tuple[SpecialDate, dt.date, int | None]] = []
        for sd in self._repo.special_dates(include_archived=False):
            for day in special_date_occurrences(
                month=sd.month,
                day=sd.day,
                year=sd.year,
                recurs_annually=sd.recurs_annually,
                first=today,
                last=last,
            ):
                found.append((sd, day, years_on(day, sd.year)))
        found.sort(key=lambda row: (row[1], row[0].title))
        return found

    # ------------------------------------------------------------------ internos
    def _today(self, organization_id: uuid.UUID) -> dt.date:
        timezone = self._orgs.timezone_of(organization_id) or "America/Bogota"
        return self._now().astimezone(ZoneInfo(timezone)).date()

    def _person(self, person_id: uuid.UUID) -> PeopleRecord:
        person = self._repo.person(person_id)
        if person is None:
            not_found("person_not_found", "Persona no encontrada")
        return person

    def _special(self, special_date_id: uuid.UUID) -> SpecialDate:
        special = self._repo.special_date(special_date_id)
        if special is None:
            not_found("special_date_not_found", "Fecha especial no encontrada")
        return special

    def _check_person(self, person_id: uuid.UUID | None) -> None:
        if person_id is None:
            return
        person = self._repo.person(person_id)
        if person is None or person.archived_at is not None:
            invalid("invalid_person", "Persona no válida", "Elija una persona activa de la lista.")

    @staticmethod
    def _fields(body: SpecialDateBody) -> dict[str, object]:
        return {
            "person_id": body.person_id,
            "kind": body.kind,
            "title": body.title,
            "month": body.month,
            "day": body.day,
            "year": body.year,
            "recurs_annually": body.recurs_annually,
        }

    @staticmethod
    def _person_out(person: PeopleRecord) -> PersonOut:
        return PersonOut(
            id=person.id,
            display_name=person.display_name,
            relationship=person.relationship,
            archived=person.archived_at is not None,
        )

    def _special_outs(self, rows: list[SpecialDate], ctx: AuthContext) -> list[SpecialDateOut]:
        today = self._today(require_org(ctx))
        names = self._repo.person_names({r.person_id for r in rows if r.person_id})
        offsets = self._reminders.offsets(special_date_ids=[r.id for r in rows])
        outs: list[SpecialDateOut] = []
        for sd in rows:
            upcoming = special_date_occurrences(
                month=sd.month,
                day=sd.day,
                year=sd.year,
                recurs_annually=sd.recurs_annually,
                first=today,
                last=dt.date(today.year + 5, 12, 31),
            )
            next_date = upcoming[0] if upcoming else None
            outs.append(
                SpecialDateOut(
                    id=sd.id,
                    person_id=sd.person_id,
                    person_name=names.get(sd.person_id) if sd.person_id else None,
                    kind=sd.kind,
                    title=sd.title,
                    month=sd.month,
                    day=sd.day,
                    year=sd.year,
                    recurs_annually=sd.recurs_annually,
                    reminder_offsets=offsets.get(sd.id, []),
                    archived=sd.archived_at is not None,
                    next_date=next_date,
                    next_years=years_on(next_date, sd.year) if next_date else None,
                )
            )
        outs.sort(key=lambda o: (o.next_date is None, o.next_date or dt.date.max, o.title))
        return outs

    def _viewed(self, ctx: AuthContext, entity_type: str, count: int) -> None:
        self._audit.record(
            organization_id=require_org(ctx),
            actor_user_id=ctx.user_id,
            action="pastoral.viewed",
            entity_type=entity_type,
            metadata={"count": count},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )

    def _changed(
        self, ctx: AuthContext, action: str, entity_type: str, entity_id: uuid.UUID
    ) -> None:
        self._audit.record(
            organization_id=require_org(ctx),
            actor_user_id=ctx.user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
