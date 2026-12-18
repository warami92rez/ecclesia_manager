"""Generación **idempotente** de avisos (C-06, P-03, K-06; ADR-0010).

Para una iglesia y un instante ``now`` calcula qué avisos corresponden y los inserta con ``dedupe_key`` único
(``ON CONFLICT DO NOTHING``): ejecutar el mismo escenario N veces produce un solo aviso por persona. No se dispara nada
anterior a la creación de la regla, ni para una ocurrencia que ya empezó. Sin reloj propio: ``now`` es un parámetro.
"""

import datetime as dt
import uuid
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.billing import MONTHS_ES
from app.core.permissions import Permission, permissions_for
from app.core.recurrence import fire_at, occurrence_starts, special_date_occurrences
from app.models import Membership
from app.repositories.bills import BillRepository
from app.repositories.calendar import CalendarRepository
from app.repositories.finance import FinanceRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.organizations import OrganizationRepository
from app.repositories.reminders import ReminderRepository
from app.repositories.tasks import TaskRepository

_MONTHS = MONTHS_ES


@dataclass(frozen=True)
class GenerationResult:
    event_reminders: int = 0
    special_date_reminders: int = 0
    task_due_alerts: int = 0
    obligation_due_alerts: int = 0
    bill_due_alerts: int = 0

    @property
    def total(self) -> int:
        return (
            self.event_reminders
            + self.special_date_reminders
            + self.task_due_alerts
            + self.obligation_due_alerts
            + self.bill_due_alerts
        )


def _when(days: int) -> str:
    if days == 0:
        return "hoy"
    return "mañana" if days == 1 else f"en {days} días"


def _due_instant(
    due_date: dt.date, offset_days: int, zone: ZoneInfo, reminder_time: dt.time
) -> dt.datetime:
    """Instante en que corresponde avisar un vencimiento por fecha: ``offset_days`` antes, a la hora de aviso."""
    return dt.datetime.combine(
        due_date - dt.timedelta(days=offset_days), reminder_time, tzinfo=zone
    ).astimezone(dt.UTC)


def _local_label(moment: dt.datetime, zone: ZoneInfo, *, all_day: bool) -> str:
    local = moment.astimezone(zone)
    label = f"{local.day} de {_MONTHS[local.month - 1]}"
    return label if all_day else f"{label}, {local:%H:%M}"


class ReminderService:
    def __init__(self, session: Session) -> None:
        self._rules = ReminderRepository(session)
        self._events = CalendarRepository(session)
        self._tasks = TaskRepository(session)
        self._obligations = FinanceRepository(session)
        self._bills = BillRepository(session)
        self._notifications = NotificationRepository(session)
        self._orgs = OrganizationRepository(session)

    def generate(self, organization_id: uuid.UUID, now: dt.datetime) -> GenerationResult:
        """Requiere el contexto de tenant de ``organization_id`` en la transacción (RLS)."""
        settings = self._orgs.settings_of(organization_id)
        if settings is None:
            return GenerationResult()
        zone = ZoneInfo(settings.timezone)
        members = self._rules.active_memberships()
        return GenerationResult(
            event_reminders=self._event_reminders(
                organization_id, now, zone, settings.reminder_time, members
            ),
            special_date_reminders=self._special_date_reminders(
                organization_id, now, zone, settings.reminder_time, members
            ),
            task_due_alerts=self._task_due_alerts(
                organization_id, now, zone, settings.reminder_time, settings.due_alert_offsets
            ),
            obligation_due_alerts=self._obligation_due_alerts(
                organization_id,
                now,
                zone,
                settings.reminder_time,
                settings.due_alert_offsets,
                members,
            ),
            bill_due_alerts=self._bill_due_alerts(
                organization_id,
                now,
                zone,
                settings.reminder_time,
                settings.due_alert_offsets,
                members,
            ),
        )

    # ------------------------------------------------------------------ eventos
    def _event_reminders(
        self,
        organization_id: uuid.UUID,
        now: dt.datetime,
        zone: ZoneInfo,
        reminder_time: dt.time,
        members: list[Membership],
    ) -> int:
        created = 0
        today_start = dt.datetime.combine(now.astimezone(zone).date(), dt.time(0, 0), tzinfo=zone)
        secretaries = {m.id for m in members if m.role == "secretary"}
        active = {m.id for m in members}
        rules = self._rules.event_rules()
        cancelled = self._events.cancelled_starts([event.id for _, event in rules])
        for rule, event in rules:
            event_zone = ZoneInfo(event.timezone)
            starts = occurrence_starts(
                starts_at=event.starts_at,
                rule_text=event.recurrence_rule,
                zone=event_zone,
                window_start=today_start,
                window_end=now + dt.timedelta(days=rule.offset_days + 2),
                duration=dt.timedelta(0),
            )
            # Recibe el aviso quien responde del evento y Secretaría (D-05); solo personas con membresía activa.
            recipients = set(secretaries)
            if event.responsible_membership_id is not None:
                recipients.add(event.responsible_membership_id)
            recipients &= active
            for start in starts:
                if (event.id, start) in cancelled:
                    continue
                local_start = start.astimezone(event_zone)
                still_ahead = (
                    local_start.date() >= now.astimezone(event_zone).date()
                    if event.all_day
                    else start > now
                )
                due = fire_at(start, rule.offset_days, event_zone, reminder_time)
                if not still_ahead or due > now or due < rule.created_at:
                    continue
                days = (local_start.date() - now.astimezone(event_zone).date()).days
                for membership_id in sorted(recipients, key=str):
                    created += self._notifications.insert_once(
                        organization_id=organization_id,
                        recipient_membership_id=membership_id,
                        type_="event_reminder",
                        title=f"Recordatorio {_when(days)}: {event.title}",
                        body=_local_label(start, zone, all_day=event.all_day),
                        entity_type="event",
                        entity_id=event.id,
                        dedupe_key=f"event:{rule.id}:{start.isoformat()}:{membership_id}",
                    )
        return created

    # ------------------------------------------------------------------ fechas especiales
    def _special_date_reminders(
        self,
        organization_id: uuid.UUID,
        now: dt.datetime,
        zone: ZoneInfo,
        reminder_time: dt.time,
        members: list[Membership],
    ) -> int:
        created = 0
        today = now.astimezone(zone).date()
        # Solo reciben el aviso quienes hoy conservan el permiso pastoral (ADR-0018).
        recipients = [m.id for m in members if Permission.PASTORAL_READ in permissions_for(m.role)]
        for rule, special in self._rules.special_date_rules():
            for day in special_date_occurrences(
                month=special.month,
                day=special.day,
                year=special.year,
                recurs_annually=special.recurs_annually,
                first=today,
                last=today + dt.timedelta(days=rule.offset_days + 1),
            ):
                due = dt.datetime.combine(
                    day - dt.timedelta(days=rule.offset_days), reminder_time, tzinfo=zone
                ).astimezone(dt.UTC)
                if due > now or due < rule.created_at:
                    continue
                days = (day - today).days
                for membership_id in sorted(recipients, key=str):
                    created += self._notifications.insert_once(
                        organization_id=organization_id,
                        recipient_membership_id=membership_id,
                        type_="special_date_reminder",
                        # Contenido mínimo: sin nombres ni años; el aviso enlaza a la pantalla protegida.
                        title=f"Fecha especial {_when(days)}",
                        body=None,
                        entity_type="special_date",
                        entity_id=special.id,
                        dedupe_key=f"special:{rule.id}:{day.isoformat()}:{membership_id}",
                    )
        return created

    # ------------------------------------------------------------------ vencimiento de tareas
    def _task_due_alerts(
        self,
        organization_id: uuid.UUID,
        now: dt.datetime,
        zone: ZoneInfo,
        reminder_time: dt.time,
        offsets: tuple[int, ...],
    ) -> int:
        created = 0
        for task in self._tasks.open_with_due_date():
            if task.due_at is None or task.assignee_membership_id is None or task.due_at <= now:
                continue  # las ya vencidas se ven como «vencidas» en la lista; no se avisan a posteriori
            days = (task.due_at.astimezone(zone).date() - now.astimezone(zone).date()).days
            for offset in offsets:
                due = fire_at(task.due_at, offset, zone, reminder_time)
                if due > now or due < task.created_at:
                    continue
                created += self._notifications.insert_once(
                    organization_id=organization_id,
                    recipient_membership_id=task.assignee_membership_id,
                    type_="task_due",
                    title=f"Tarea por vencer {_when(days)}: {task.title}",
                    body=_local_label(task.due_at, zone, all_day=False),
                    entity_type="task",
                    entity_id=task.id,
                    dedupe_key=f"task_due:{task.id}:{task.due_at.isoformat()}:{offset}",
                )
        return created

    # ------------------------------------------------------------------ vencimiento de obligaciones y facturas
    def _obligation_due_alerts(
        self,
        organization_id: uuid.UUID,
        now: dt.datetime,
        zone: ZoneInfo,
        reminder_time: dt.time,
        offsets: tuple[int, ...],
        members: list[Membership],
    ) -> int:
        # Avisa a quienes gestionan finanzas hoy (finance:write); no se avisa a quien solo consulta.
        recipients = [m.id for m in members if Permission.FINANCE_WRITE in permissions_for(m.role)]
        today = now.astimezone(zone).date()
        created = 0
        for obligation, paid in self._obligations.open_rows():
            if paid >= obligation.amount_total or obligation.due_date < today:
                continue  # ya pagada, o vencida (se ve como «vencida» en la lista; no se avisa a posteriori)
            days = (obligation.due_date - today).days
            for offset in offsets:
                due = _due_instant(obligation.due_date, offset, zone, reminder_time)
                if due > now or due < obligation.created_at:
                    continue
                for membership_id in sorted(recipients, key=str):
                    created += self._notifications.insert_once(
                        organization_id=organization_id,
                        recipient_membership_id=membership_id,
                        type_="obligation_due",
                        title=f"Obligación por vencer {_when(days)}: {obligation.title}",
                        body=obligation.counterparty,
                        entity_type="obligation",
                        entity_id=obligation.id,
                        dedupe_key=(
                            f"obligation_due:{obligation.id}:{obligation.due_date.isoformat()}"
                            f":{offset}:{membership_id}"
                        ),
                    )
        return created

    def _bill_due_alerts(
        self,
        organization_id: uuid.UUID,
        now: dt.datetime,
        zone: ZoneInfo,
        reminder_time: dt.time,
        offsets: tuple[int, ...],
        members: list[Membership],
    ) -> int:
        recipients = [
            m.id for m in members if Permission.SECRETARIA_WRITE in permissions_for(m.role)
        ]
        today = now.astimezone(zone).date()
        created = 0
        for bill, paid in self._bills.open_rows():
            if (bill.amount is not None and paid >= bill.amount) or bill.due_date < today:
                continue
            days = (bill.due_date - today).days
            for offset in offsets:
                due = _due_instant(bill.due_date, offset, zone, reminder_time)
                if due > now or due < bill.created_at:
                    continue
                for membership_id in sorted(recipients, key=str):
                    created += self._notifications.insert_once(
                        organization_id=organization_id,
                        recipient_membership_id=membership_id,
                        type_="bill_due",
                        title=f"Factura por vencer {_when(days)}: {bill.title}",
                        body="Valor por confirmar" if bill.amount is None else None,
                        entity_type="bill",
                        entity_id=bill.id,
                        dedupe_key=(
                            f"bill_due:{bill.id}:{bill.due_date.isoformat()}:{offset}:{membership_id}"
                        ),
                    )
        return created
