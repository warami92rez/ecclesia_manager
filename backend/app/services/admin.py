"""Configuración de la iglesia: ajustes, personas con acceso, categorías y avisos (G-01 a G-03, W-05)."""

import datetime as dt
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.context import AuthContext
from app.core.errors import AppError
from app.core.permissions import Permission
from app.core.security import PasswordService, hash_token, new_token
from app.models import Category, Membership
from app.repositories.admin import AdminRepository, MemberRow
from app.repositories.notifications import NotificationRepository
from app.schemas.admin import (
    ActivityOut,
    CategoryAdminOut,
    CategoryBody,
    CategoryCreateBody,
    InviteBody,
    InviteOut,
    OrganizationSettingsBody,
    OrganizationSettingsFull,
    PreferenceOut,
    PreferencesBody,
    PreferencesOut,
    UserOut,
)
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import conflict, not_found, require_org

NOTIFICATION_TYPES = (
    "event_reminder",
    "special_date_reminder",
    "task_assigned",
    "task_due",
    "obligation_due",
    "bill_due",
)
# Cada tipo de aviso solo se ofrece a quien puede ver su módulo.
_TYPE_PERMISSION: dict[str, Permission] = {
    "special_date_reminder": Permission.PASTORAL_READ,
    "obligation_due": Permission.FINANCE_READ,
    "bill_due": Permission.SECRETARIA_READ,
}

# Acciones auditadas que el panel muestra, con su texto. Las lecturas (p. ej. ``pastoral.viewed``) y todo lo de
# familia pastoral quedan fuera a propósito (ADR-0018); tampoco se muestran inicios de sesión.
ACTIVITY_LABELS: dict[str, tuple[str, str]] = {
    "event.created": ("Se creó un evento", "/calendario"),
    "event.updated": ("Se editó un evento", "/calendario"),
    "event.cancelled": ("Se canceló un evento", "/calendario"),
    "task.created": ("Se creó una tarea", "/tareas"),
    "task.status_changed": ("Cambió el estado de una tarea", "/tareas"),
    "project.created": ("Se creó un proyecto", "/proyectos"),
    "project.update_posted": ("Novedad en un proyecto", "/proyectos"),
    "obligation.created": ("Se registró un compromiso", "/finanzas"),
    "payment.registered": ("Se registró un pago", "/finanzas"),
    "payment.voided": ("Se anuló un pago", "/finanzas"),
    "bill.created": ("Se registró una factura", "/secretaria"),
    "bill.generated": ("Se generó una factura recurrente", "/secretaria"),
    "meeting.created": ("Se creó una reunión", "/reuniones"),
    "meeting.approved": ("Se aprobó un acta", "/reuniones"),
    "agreement.created": ("Se registró un acuerdo", "/reuniones"),
    "agreement.converted_to_task": ("Un acuerdo se convirtió en tarea", "/reuniones"),
    "membership.invited": ("Se invitó a una persona", "/configuracion"),
    "membership.role_changed": ("Se cambió el rol de una persona", "/configuracion"),
    "membership.deactivated": ("Se desactivó el acceso de una persona", "/configuracion"),
    "membership.reactivated": ("Se restituyó el acceso de una persona", "/configuracion"),
    "settings.updated": ("Se cambiaron los ajustes de la iglesia", "/configuracion"),
}


@dataclass(frozen=True)
class InviteResult:
    out: InviteOut


class AdminService:
    def __init__(
        self,
        session: Session,
        settings: Settings | None = None,
        passwords: PasswordService | None = None,
        now: Clock | None = None,
    ) -> None:
        self._s = session
        self._repo = AdminRepository(session)
        self._audit = AuditService(session)
        self._settings = settings
        self._passwords = passwords
        self._now = now or utcnow

    # ------------------------------------------------------------------ ajustes (G-01)
    def get_settings(self, ctx: AuthContext) -> OrganizationSettingsFull:
        org = self._repo.organization(require_org(ctx))
        if org is None:
            not_found("organization_not_found", "Iglesia no encontrada")
        return self._settings_out(
            org.name,
            org.short_name,
            org.city,
            org.timezone,
            org.reminder_time,
            org.due_alert_offsets,
        )

    def update_settings(
        self, ctx: AuthContext, body: OrganizationSettingsBody
    ) -> OrganizationSettingsFull:
        org = self._repo.organization(require_org(ctx))
        if org is None:
            not_found("organization_not_found", "Iglesia no encontrada")
        hours, minutes = body.reminder_time.split(":")
        org.name = body.name
        org.short_name = body.short_name
        org.city = body.city
        org.reminder_time = dt.time(int(hours), int(minutes))
        org.due_alert_offsets = body.due_alert_offsets
        self._s.flush()
        self._record(ctx, "settings.updated", "organization", org.id, org.id)
        return self._settings_out(
            org.name,
            org.short_name,
            org.city,
            org.timezone,
            org.reminder_time,
            org.due_alert_offsets,
        )

    @staticmethod
    def _settings_out(
        name: str,
        short_name: str,
        city: str | None,
        timezone: str,
        reminder_time: dt.time,
        offsets: list[int],
    ) -> OrganizationSettingsFull:
        return OrganizationSettingsFull(
            name=name,
            short_name=short_name,
            city=city,
            timezone=timezone,
            reminder_time=reminder_time.strftime("%H:%M"),
            due_alert_offsets=sorted(offsets, reverse=True),
        )

    # ------------------------------------------------------------------ personas (G-02)
    def users(self, ctx: AuthContext) -> list[UserOut]:
        return [self._user_out(ctx, row) for row in self._repo.members()]

    def invite(self, ctx: AuthContext, body: InviteBody) -> InviteOut:
        organization_id = require_org(ctx)
        if self._settings is None or self._passwords is None:
            raise RuntimeError("AdminService requiere configuración y contraseñas para invitar")
        token = new_token()
        expires_at = self._now() + timedelta(minutes=self._settings.reset_token_minutes)
        # La cuenta nace con una contraseña aleatoria que nadie conoce: solo se entra con el enlace de un solo uso.
        unusable = self._passwords.hash(secrets.token_urlsafe(48))
        try:
            with self._s.begin_nested():
                user_id = self._repo.invite(
                    email=body.email,
                    full_name=body.full_name,
                    role=body.role,
                    password_hash=unusable,
                    token_hash=hash_token(token),
                    expires_at=expires_at,
                )
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) != "23505":
                raise
            # Mismo mensaje exista o no el correo en otra iglesia: no se usa para averiguar quién tiene cuenta.
            conflict(
                "email_unavailable",
                "No se pudo invitar a esa persona",
                "Ese correo ya está en uso. Pida a la persona otro correo o contacte a soporte.",
            )
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "42501":
                raise AppError(status_code=403, code="forbidden", title="Acceso denegado") from exc
            raise
        membership = self._repo.membership_of_user(user_id)
        row = self._repo.member(membership.id) if membership else None
        if row is None:
            raise RuntimeError("La invitación no creó la membresía")
        self._record(
            ctx,
            "membership.invited",
            "user",
            user_id,
            organization_id,
            {"role": body.role, "expires_at": expires_at.isoformat()},
        )
        return InviteOut(
            user=self._user_out(ctx, row),
            token=token,
            reset_path=f"/restablecer-contrasena?token={token}",
            expires_at=expires_at.isoformat(),
        )

    def change_role(self, ctx: AuthContext, membership_id: uuid.UUID, role: str) -> UserOut:
        row = self._member(membership_id)
        previous = row.membership.role
        if previous != role:
            self._guarded_update(row.membership, role=role)
            self._record(
                ctx,
                "membership.role_changed",
                "user",
                row.user.id,
                row.membership.organization_id,
                {"from": previous, "to": role},
            )
        return self._user_out(ctx, row)

    def set_active(self, ctx: AuthContext, membership_id: uuid.UUID, *, active: bool) -> UserOut:
        row = self._member(membership_id)
        if not active and row.membership.id == ctx.membership_id:
            conflict(
                "cannot_deactivate_self",
                "No puede quitarse su propio acceso",
                "Pida a otra persona administradora que lo haga.",
            )
        target = "active" if active else "revoked"
        if row.membership.status != target:
            self._guarded_update(row.membership, status=target)
            self._record(
                ctx,
                "membership.reactivated" if active else "membership.deactivated",
                "user",
                row.user.id,
                row.membership.organization_id,
            )
        return self._user_out(ctx, row)

    def _member(self, membership_id: uuid.UUID) -> MemberRow:
        row = self._repo.member(membership_id, for_update=True)
        if row is None:
            not_found("member_not_found", "Persona no encontrada")
        return row

    def _guarded_update(self, membership: Membership, **values: str) -> None:
        """El disparador de la base impide dejar a la iglesia sin administrador activo; aquí se traduce el error."""
        try:
            with self._s.begin_nested():
                for name, value in values.items():
                    setattr(membership, name, value)
                self._s.flush()
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23514":
                conflict(
                    "last_admin",
                    "La iglesia debe tener al menos una persona administradora activa",
                    "Nombre primero a otra persona como administradora.",
                )
            raise

    @staticmethod
    def _user_out(ctx: AuthContext, row: MemberRow) -> UserOut:
        return UserOut(
            id=row.membership.id,
            user_id=row.user.id,
            full_name=row.user.full_name,
            email=str(row.user.email),
            role=row.membership.role,
            status="active" if row.membership.status == "active" else "revoked",
            last_login_at=row.user.last_login_at,
            is_you=row.user.id == ctx.user_id,
        )

    # ------------------------------------------------------------------ categorías (G-03)
    def categories(self, scope: str | None) -> list[CategoryAdminOut]:
        return [self._category_out(c) for c in self._repo.categories(scope)]

    def create_category(self, ctx: AuthContext, body: CategoryCreateBody) -> CategoryAdminOut:
        organization_id = require_org(ctx)
        if self._repo.category_name_taken(body.scope, body.name):
            self._name_taken()
        category = self._repo.add_category(
            Category(
                organization_id=organization_id,
                scope=body.scope,
                name=body.name,
                color=body.color,
                is_system=False,
            )
        )
        self._record(ctx, "category.created", "category", category.id, organization_id)
        return self._category_out(category)

    def update_category(
        self, ctx: AuthContext, category_id: uuid.UUID, body: CategoryBody
    ) -> CategoryAdminOut:
        category = self._category(category_id)
        if category.is_system and body.name.lower() != category.name.lower():
            conflict(
                "system_category",
                "Las categorías iniciales no se renombran",
                "Puede cambiarles el color o crear una categoría nueva.",
            )
        if self._repo.category_name_taken(category.scope, body.name, excluding=category.id):
            self._name_taken()
        category.name = body.name if not category.is_system else category.name
        category.color = body.color
        self._s.flush()
        self._record(ctx, "category.updated", "category", category.id, category.organization_id)
        return self._category_out(category)

    def set_category_archived(
        self, ctx: AuthContext, category_id: uuid.UUID, *, archived: bool
    ) -> CategoryAdminOut:
        category = self._category(category_id)
        if archived and category.is_system:
            conflict(
                "system_category",
                "Las categorías iniciales no se archivan",
                "Déjela como está: no estorba al elegir otra.",
            )
        if archived and category.archived_at is None:
            category.archived_at = self._now()
        elif not archived:
            category.archived_at = None
        self._s.flush()
        self._record(
            ctx,
            "category.archived" if archived else "category.restored",
            "category",
            category.id,
            category.organization_id,
        )
        return self._category_out(category)

    def _category(self, category_id: uuid.UUID) -> Category:
        category = self._repo.category(category_id)
        if category is None:
            not_found("category_not_found", "Categoría no encontrada")
        return category

    @staticmethod
    def _name_taken() -> None:
        conflict(
            "category_name_taken",
            "Ya existe una categoría con ese nombre",
            "Elija otro nombre (se compara sin importar mayúsculas).",
        )

    @staticmethod
    def _category_out(category: Category) -> CategoryAdminOut:
        return CategoryAdminOut(
            id=category.id,
            scope=category.scope,
            name=category.name,
            color=category.color,
            is_system=category.is_system,
            archived=category.archived_at is not None,
        )

    # ------------------------------------------------------------------ avisos que cada persona recibe (W-05)
    def preferences(self, ctx: AuthContext) -> PreferencesOut:
        membership_id = self._membership(ctx)
        muted = NotificationRepository(self._s).muted_types(membership_id)
        return PreferencesOut(
            items=[PreferenceOut(type=kind, muted=kind in muted) for kind in self._offered(ctx)]
        )

    def set_preferences(self, ctx: AuthContext, body: PreferencesBody) -> PreferencesOut:
        membership_id = self._membership(ctx)
        offered = set(self._offered(ctx))
        chosen = {kind for kind in body.muted if kind in offered}
        NotificationRepository(self._s).replace_mutes(
            require_org(ctx),
            membership_id,
            {str(kind) for kind in chosen},
            keep=set(NOTIFICATION_TYPES) - offered,
        )
        return self.preferences(ctx)

    @staticmethod
    def _membership(ctx: AuthContext) -> uuid.UUID:
        require_org(ctx)
        if ctx.membership_id is None:
            not_found("membership_not_found", "Membresía no encontrada")
        return ctx.membership_id

    @staticmethod
    def _offered(ctx: AuthContext) -> list[str]:
        return [
            kind
            for kind in NOTIFICATION_TYPES
            if _TYPE_PERMISSION.get(kind) is None or _TYPE_PERMISSION[kind] in ctx.permissions
        ]

    # ------------------------------------------------------------------ actividad reciente
    def recent_activity(self, limit: int, zone: ZoneInfo) -> list[ActivityOut]:
        del zone  # el cliente formatea la hora en la zona de la iglesia
        out: list[ActivityOut] = []
        for entry, actor in self._repo.recent_audit(limit, tuple(ACTIVITY_LABELS)):
            label, href = ACTIVITY_LABELS[entry.action]
            out.append(
                ActivityOut(
                    id=entry.id, summary=label, href=href, actor=actor, created_at=entry.created_at
                )
            )
        return out

    # ------------------------------------------------------------------ internos
    def _record(
        self,
        ctx: AuthContext,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID,
        organization_id: uuid.UUID,
        extra: dict[str, str] | None = None,
    ) -> None:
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
