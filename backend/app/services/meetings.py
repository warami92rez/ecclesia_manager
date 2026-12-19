"""Reuniones, actas y acuerdos; conversión de un acuerdo en tarea (M-01 a M-03)."""

import datetime as dt
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.errors import AppError
from app.core.permissions import Permission
from app.models import Agreement, AgreementUpdate, Meeting
from app.repositories.lookups import LookupRepository
from app.repositories.meetings import (
    PENDING_STATUSES,
    AgreementFilters,
    MeetingFilters,
    MeetingRepository,
)
from app.repositories.organizations import OrganizationRepository
from app.schemas.lookups import MemberRef
from app.schemas.meetings import (
    AgreementBody,
    AgreementConvertBody,
    AgreementDetail,
    AgreementOut,
    AgreementPage,
    AgreementTaskRef,
    AgreementUpdateBody,
    AgreementUpdateOut,
    MeetingBody,
    MeetingDetail,
    MeetingPage,
    MeetingRef,
    MeetingSummary,
    ParticipantOut,
)
from app.schemas.tasks import TaskBody
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import conflict, invalid, not_found, require_org
from app.services.payments import local_today
from app.services.tasks import TaskService

MAX_PAGE_SIZE = 100
DETAIL_UPDATES = 50


class MeetingService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._meetings = MeetingRepository(session)
        self._lookups = LookupRepository(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ reuniones: escritura
    def create(self, ctx: AuthContext, body: MeetingBody) -> MeetingDetail:
        organization_id = require_org(ctx)
        participants = self._participants(body)
        meeting = self._meetings.add(
            Meeting(
                organization_id=organization_id,
                created_by=ctx.user_id,
                status="draft",
                **self._fields(body),
            )
        )
        self._meetings.replace_participants(organization_id, meeting.id, participants)
        self._record(ctx, "meeting.created", "meeting", meeting.id, meeting.organization_id)
        return self._detail(meeting)

    def update(self, ctx: AuthContext, meeting_id: uuid.UUID, body: MeetingBody) -> MeetingDetail:
        meeting = self._load_for_update(meeting_id)
        if meeting.status == "approved":
            conflict(
                "meeting_approved",
                "El acta está aprobada",
                "Reábrala para corregirla; quedará registrado.",
            )
        participants = self._participants(body)
        for name, value in self._fields(body).items():
            setattr(meeting, name, value)
        self._s.flush()
        self._meetings.replace_participants(meeting.organization_id, meeting.id, participants)
        self._record(ctx, "meeting.updated", "meeting", meeting.id, meeting.organization_id)
        return self._detail(meeting)

    def approve(self, ctx: AuthContext, meeting_id: uuid.UUID) -> MeetingDetail:
        meeting = self._load_for_update(meeting_id)
        if meeting.status == "draft":
            meeting.status = "approved"
            meeting.approved_at = self._now()
            meeting.approved_by = ctx.user_id
            self._s.flush()
            self._record(ctx, "meeting.approved", "meeting", meeting.id, meeting.organization_id)
        return self._detail(meeting)

    def reopen(self, ctx: AuthContext, meeting_id: uuid.UUID) -> MeetingDetail:
        meeting = self._load_for_update(meeting_id)
        if meeting.status == "approved":
            meeting.status = "draft"
            meeting.approved_at = None
            meeting.approved_by = None
            self._s.flush()
            self._record(ctx, "meeting.reopened", "meeting", meeting.id, meeting.organization_id)
        return self._detail(meeting)

    # ------------------------------------------------------------------ reuniones: lectura
    def get(self, meeting_id: uuid.UUID) -> MeetingDetail:
        return self._detail(self._load(meeting_id))

    def listing(self, filters: MeetingFilters, *, page: int, page_size: int) -> MeetingPage:
        page, page_size = max(page, 1), min(max(page_size, 1), MAX_PAGE_SIZE)
        rows, total = self._meetings.page(filters, page=page, page_size=page_size)
        return MeetingPage(items=self._summaries(rows), total=total, page=page, page_size=page_size)

    # ------------------------------------------------------------------ acuerdos: escritura
    def add_agreement(
        self, ctx: AuthContext, meeting_id: uuid.UUID, body: AgreementBody
    ) -> AgreementDetail:
        meeting = self._load(meeting_id)
        self._check_owner(body)
        agreement = self._meetings.add_agreement(
            Agreement(
                organization_id=meeting.organization_id,
                meeting_id=meeting.id,
                created_by=ctx.user_id,
                status="open",
                **self._agreement_fields(body),
            )
        )
        self._record(ctx, "agreement.created", "agreement", agreement.id, agreement.organization_id)
        return self._agreement_detail(agreement)

    def update_agreement(
        self, ctx: AuthContext, agreement_id: uuid.UUID, body: AgreementBody
    ) -> AgreementDetail:
        agreement = self._load_agreement(agreement_id)
        self._check_owner(body)
        for name, value in self._agreement_fields(body).items():
            setattr(agreement, name, value)
        self._s.flush()
        self._record(ctx, "agreement.updated", "agreement", agreement.id, agreement.organization_id)
        return self._agreement_detail(agreement)

    def add_agreement_update(
        self, ctx: AuthContext, agreement_id: uuid.UUID, body: AgreementUpdateBody
    ) -> AgreementDetail:
        agreement = self._load_agreement(agreement_id)
        previous = agreement.status
        if body.status is not None and body.status != previous:
            agreement.status = body.status
        self._meetings.add_update(
            AgreementUpdate(
                organization_id=agreement.organization_id,
                agreement_id=agreement.id,
                body=body.body,
                status_snapshot=agreement.status,
                created_by=ctx.user_id,
            )
        )
        self._s.flush()
        extra = {"from": previous, "to": agreement.status} if previous != agreement.status else {}
        self._record(
            ctx,
            "agreement.update_posted",
            "agreement",
            agreement.id,
            agreement.organization_id,
            extra,
        )
        return self._agreement_detail(agreement)

    def convert_to_task(
        self, ctx: AuthContext, agreement_id: uuid.UUID, body: AgreementConvertBody
    ) -> AgreementDetail:
        """Idempotente: si el acuerdo ya generó su tarea, se devuelve tal cual sin crear otra."""
        if Permission.TASKS_WRITE not in ctx.permissions:
            raise AppError(status_code=403, code="forbidden", title="Acceso denegado")
        agreement = self._meetings.agreement_for_update(agreement_id)
        if agreement is None:
            not_found("agreement_not_found", "Acuerdo no encontrado")
        if self._meetings.tasks_of({agreement.id}):
            return self._agreement_detail(agreement)
        if agreement.status in ("completed", "cancelled"):
            conflict(
                "agreement_closed",
                "El acuerdo ya está cerrado",
                "Solo se convierten en tarea los acuerdos abiertos o en curso.",
            )
        assignee = (
            agreement.owner_membership_id
            if agreement.owner_membership_id is not None
            and self._lookups.active_member(agreement.owner_membership_id) is not None
            else None
        )
        task = TaskService(self._s, self._now).create(
            ctx,
            TaskBody(
                title=agreement.title,
                description=agreement.description,
                category_id=body.category_id,
                assignee_membership_id=assignee,
                project_id=body.project_id,
                due_at=self._end_of_day(agreement),
                priority=body.priority,
            ),
            source_agreement_id=agreement.id,
        )
        self._meetings.add_update(
            AgreementUpdate(
                organization_id=agreement.organization_id,
                agreement_id=agreement.id,
                body=f"Se creó la tarea «{task.title}» a partir de este acuerdo.",
                status_snapshot=agreement.status,
                created_by=ctx.user_id,
            )
        )
        self._record(
            ctx,
            "agreement.converted_to_task",
            "agreement",
            agreement.id,
            agreement.organization_id,
            {"task_id": str(task.id)},
        )
        return self._agreement_detail(agreement)

    # ------------------------------------------------------------------ acuerdos: lectura
    def get_agreement(self, agreement_id: uuid.UUID) -> AgreementDetail:
        return self._agreement_detail(self._load_agreement(agreement_id))

    def agreement_listing(
        self,
        ctx: AuthContext,
        filters: AgreementFilters,
        *,
        overdue_only: bool,
        page: int,
        page_size: int,
    ) -> AgreementPage:
        page, page_size = max(page, 1), min(max(page_size, 1), MAX_PAGE_SIZE)
        if overdue_only:
            today = local_today(self._s, require_org(ctx), self._now())
            filters = AgreementFilters(
                statuses=filters.statuses,
                owner_membership_id=filters.owner_membership_id,
                meeting_id=filters.meeting_id,
                overdue_before=today,
                query=filters.query,
            )
        rows, total = self._meetings.agreement_page(filters, page=page, page_size=page_size)
        return AgreementPage(
            items=self._agreement_outs(ctx, rows), total=total, page=page, page_size=page_size
        )

    # ------------------------------------------------------------------ internos
    def _load(self, meeting_id: uuid.UUID) -> Meeting:
        meeting = self._meetings.get(meeting_id)
        if meeting is None:
            not_found("meeting_not_found", "Reunión no encontrada")
        return meeting

    def _load_for_update(self, meeting_id: uuid.UUID) -> Meeting:
        meeting = self._meetings.get_for_update(meeting_id)
        if meeting is None:
            not_found("meeting_not_found", "Reunión no encontrada")
        return meeting

    def _load_agreement(self, agreement_id: uuid.UUID) -> Agreement:
        agreement = self._meetings.agreement(agreement_id)
        if agreement is None:
            not_found("agreement_not_found", "Acuerdo no encontrado")
        return agreement

    @staticmethod
    def _fields(body: MeetingBody) -> dict[str, object]:
        return {
            "title": body.title,
            "held_at": body.held_at,
            "development": body.development,
            "decisions": body.decisions,
        }

    @staticmethod
    def _agreement_fields(body: AgreementBody) -> dict[str, object]:
        return {
            "title": body.title,
            "description": body.description,
            "owner_membership_id": body.owner_membership_id,
            "due_date": body.due_date,
        }

    def _check_owner(self, body: AgreementBody) -> None:
        if body.owner_membership_id is not None and (
            self._lookups.active_member(body.owner_membership_id) is None
        ):
            invalid("invalid_owner", "Responsable no válido", "Elija una persona de la iglesia.")

    def _participants(self, body: MeetingBody) -> list[tuple[uuid.UUID | None, str]]:
        rows: list[tuple[uuid.UUID | None, str]] = []
        seen: set[str] = set()
        for participant in body.participants:
            membership_id = participant.membership_id
            if membership_id is not None:
                found = self._lookups.active_member(membership_id)
                if found is None:
                    invalid(
                        "invalid_participant",
                        "Participante no válido",
                        "Elija personas de la iglesia o escriba el nombre del invitado.",
                    )
                name = found[1].full_name
            else:
                name = participant.display_name or ""
            key = name.lower()
            if key in seen:
                invalid(
                    "duplicate_participant",
                    "Participante repetido",
                    f"«{name}» aparece más de una vez.",
                )
            seen.add(key)
            rows.append((membership_id, name))
        return rows

    def _end_of_day(self, agreement: Agreement) -> dt.datetime | None:
        if agreement.due_date is None:
            return None
        zone = OrganizationRepository(self._s).timezone_of(agreement.organization_id)
        return dt.datetime.combine(
            agreement.due_date, dt.time(23, 59), tzinfo=ZoneInfo(zone or "UTC")
        )

    def _summaries(self, meetings: list[Meeting]) -> list[MeetingSummary]:
        counts = self._meetings.counts({m.id for m in meetings})
        return [
            MeetingSummary(
                id=m.id,
                title=m.title,
                held_at=m.held_at,
                status=m.status,
                participants_count=counts[m.id][0],
                agreements_count=counts[m.id][1],
                agreements_pending=counts[m.id][2],
                created_at=m.created_at,
                updated_at=m.updated_at,
            )
            for m in meetings
        ]

    def _detail(self, meeting: Meeting) -> MeetingDetail:
        base = self._summaries([meeting])[0]
        approver = (
            self._meetings.approver_names({meeting.approved_by}).get(meeting.approved_by)
            if meeting.approved_by
            else None
        )
        ctx_org = meeting.organization_id
        today = local_today(self._s, ctx_org, self._now())
        return MeetingDetail(
            **base.model_dump(),
            development=meeting.development,
            decisions=meeting.decisions,
            approved_at=meeting.approved_at,
            approved_by=approver,
            participants=[
                ParticipantOut(membership_id=p.membership_id, display_name=p.display_name)
                for p in self._meetings.participants(meeting.id)
            ],
            agreements=self._outs(self._meetings.agreements_of(meeting.id), today),
        )

    def _agreement_outs(self, ctx: AuthContext, agreements: list[Agreement]) -> list[AgreementOut]:
        today = local_today(self._s, require_org(ctx), self._now())
        return self._outs(agreements, today)

    def _outs(self, agreements: list[Agreement], today: dt.date) -> list[AgreementOut]:
        meetings = self._meetings.refs({a.meeting_id for a in agreements})
        names = self._lookups.member_names(
            {a.owner_membership_id for a in agreements if a.owner_membership_id}
        )
        tasks = self._meetings.tasks_of({a.id for a in agreements})
        outs: list[AgreementOut] = []
        for a in agreements:
            owner = a.owner_membership_id
            task = tasks.get(a.id)
            outs.append(
                AgreementOut(
                    id=a.id,
                    meeting=MeetingRef(id=a.meeting_id, title=meetings[a.meeting_id].title),
                    title=a.title,
                    description=a.description,
                    owner=MemberRef(id=owner, full_name=names[owner])
                    if owner and owner in names
                    else None,
                    due_date=a.due_date,
                    status=a.status,
                    is_overdue=a.status in PENDING_STATUSES
                    and a.due_date is not None
                    and a.due_date < today,
                    task=AgreementTaskRef(id=task.id, title=task.title, status=task.status)
                    if task
                    else None,
                    created_at=a.created_at,
                    updated_at=a.updated_at,
                )
            )
        return outs

    def _agreement_detail(self, agreement: Agreement) -> AgreementDetail:
        today = local_today(self._s, agreement.organization_id, self._now())
        base = self._outs([agreement], today)[0]
        updates = [
            AgreementUpdateOut(
                id=u.id,
                body=u.body,
                status_snapshot=u.status_snapshot,
                author=name,
                created_at=u.created_at,
            )
            for u, name in self._meetings.updates(agreement.id, DETAIL_UPDATES)
        ]
        return AgreementDetail(**base.model_dump(), updates=updates)

    def _record(
        self,
        ctx: AuthContext,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID,
        organization_id: uuid.UUID,
        extra: dict[str, str] | None = None,
    ) -> None:
        # Nunca se vuelca el contenido del acta en la bitácora: solo qué pasó y sobre qué registro.
        self._audit.record(
            organization_id=organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata=extra or {},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
