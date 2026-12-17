"""Acceso a datos de identidad. Las lecturas previas al contexto de tenant (login, resolución de sesión,
tokens de restablecimiento) usan funciones SECURITY DEFINER mínimas (ADR-0004); el resto va por RLS."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.models import LoginAttempt, Membership, Organization, User, UserSession

# Tope de la lista «mis sesiones»: la pantalla de cuenta no debe cargar cientos de filas. La sesión actual
# (la más recientemente vista) siempre entra; las demás se cierran con «cerrar las otras sesiones».
MAX_LISTED_SESSIONS = 50


@dataclass(frozen=True)
class Credentials:
    user_id: uuid.UUID
    password_hash: str
    status: str
    full_name: str
    is_platform_admin: bool


@dataclass(frozen=True)
class ResolvedSession:
    session_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    is_platform_admin: bool
    membership_id: uuid.UUID | None
    organization_id: uuid.UUID | None
    role: str | None


@dataclass(frozen=True)
class MembershipInfo:
    membership_id: uuid.UUID
    organization_id: uuid.UUID
    organization_name: str
    organization_short_name: str
    role: str


class ResetTargetNotAllowedError(Exception):
    """El destinatario no pertenece a la iglesia activa o quien emite no es church_admin."""


class AuthRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    # ----- funciones SECURITY DEFINER (sin contexto de tenant)
    def lookup_credentials(self, email: str) -> Credentials | None:
        row = self._s.execute(
            text("SELECT * FROM auth_lookup_user(CAST(:email AS citext))"), {"email": email}
        ).first()
        if row is None:
            return None
        return Credentials(
            user_id=row.id,
            password_hash=row.password_hash,
            status=row.status,
            full_name=row.full_name,
            is_platform_admin=row.is_platform_admin,
        )

    def resolve_session(self, token_hash: bytes, idle: timedelta) -> ResolvedSession | None:
        row = self._s.execute(
            text("SELECT * FROM auth_resolve_session(:h, :idle)"), {"h": token_hash, "idle": idle}
        ).first()
        if row is None:
            return None
        return ResolvedSession(
            session_id=row.session_id,
            user_id=row.user_id,
            email=row.email,
            full_name=row.full_name,
            is_platform_admin=row.is_platform_admin,
            membership_id=row.membership_id,
            organization_id=row.organization_id,
            role=row.role,
        )

    def consume_reset_token(self, token_hash: bytes) -> uuid.UUID | None:
        value: uuid.UUID | None = self._s.execute(
            text("SELECT auth_consume_reset_token(:h)"), {"h": token_hash}
        ).scalar_one()
        return value

    def create_admin_reset_token(
        self, *, user_id: uuid.UUID, token_hash: bytes, expires_at: datetime
    ) -> None:
        try:
            self._s.execute(
                text("SELECT admin_create_reset_token(:u, :h, :e)"),
                {"u": user_id, "h": token_hash, "e": expires_at},
            )
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "42501":
                raise ResetTargetNotAllowedError from exc
            raise

    # ----- intentos de login (sin RLS; solo HMAC del identificador)
    def record_login_attempt(
        self, *, identifier_hash: bytes, ip: str | None, succeeded: bool
    ) -> None:
        self._s.add(LoginAttempt(identifier_hash=identifier_hash, ip=ip, succeeded=succeeded))
        self._s.flush()

    def identifier_lock(
        self, identifier_hash: bytes, window: timedelta, max_failures: int
    ) -> datetime | None:
        """Instante hasta el que el identificador está bloqueado (None si no lo está)."""
        row = self._s.execute(
            text(
                """
                SELECT count(*) AS failures, max(attempted_at) AS last_failure
                FROM login_attempts
                WHERE identifier_hash = :h AND NOT succeeded
                  AND attempted_at > now() - :w
                  AND attempted_at > coalesce((SELECT max(attempted_at) FROM login_attempts
                                               WHERE identifier_hash = :h AND succeeded), '-infinity')
                """
            ),
            {"h": identifier_hash, "w": window},
        ).one()
        if row.failures >= max_failures:
            lock: datetime = row.last_failure + window
            return lock
        return None

    def ip_lock(self, ip: str, window: timedelta, max_failures: int) -> datetime | None:
        row = self._s.execute(
            text(
                "SELECT count(*) AS failures, max(attempted_at) AS last_failure FROM login_attempts "
                "WHERE ip = CAST(:ip AS inet) AND NOT succeeded AND attempted_at > now() - :w"
            ),
            {"ip": ip, "w": window},
        ).one()
        if row.failures >= max_failures:
            lock: datetime = row.last_failure + window
            return lock
        return None

    def db_now(self) -> datetime:
        value: datetime = self._s.execute(text("SELECT now()")).scalar_one()
        return value

    # ----- con contexto de usuario (RLS: user_id = app_current_user())
    def memberships_of_current_user(self) -> list[MembershipInfo]:
        rows = self._s.execute(
            select(Membership, Organization)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(Membership.status == "active", Organization.status == "active")
            .order_by(Organization.name)
        ).all()
        return [
            MembershipInfo(
                membership_id=m.id,
                organization_id=o.id,
                organization_name=o.name,
                organization_short_name=o.short_name,
                role=m.role,
            )
            for m, o in rows
        ]

    def create_session(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: bytes,
        membership_id: uuid.UUID | None,
        expires_at: datetime,
        ip: str | None,
        user_agent: str | None,
    ) -> UserSession:
        row = UserSession(
            user_id=user_id,
            token_hash=token_hash,
            active_membership_id=membership_id,
            expires_at=expires_at,
            ip=ip,
            user_agent=(user_agent or "")[:300] or None,
        )
        self._s.add(row)
        self._s.flush()
        return row

    def touch_session(self, session_id: uuid.UUID) -> None:
        """Actualiza la actividad como máximo una vez por minuto (evita una escritura por petición)."""
        self._s.execute(
            update(UserSession)
            .where(
                UserSession.id == session_id,
                UserSession.last_seen_at < func.now() - timedelta(minutes=1),
            )
            .values(last_seen_at=func.now())
        )

    def set_active_membership(self, session_id: uuid.UUID, membership_id: uuid.UUID) -> None:
        self._s.execute(
            update(UserSession)
            .where(UserSession.id == session_id)
            .values(active_membership_id=membership_id)
        )

    def revoke_session(self, session_id: uuid.UUID) -> bool:
        result = self._s.execute(
            update(UserSession)
            .where(UserSession.id == session_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=func.now())
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]

    def revoke_sessions(self, *, except_session_id: uuid.UUID | None = None) -> int:
        """Revoca las sesiones activas del usuario del contexto (todas, o todas menos una)."""
        stmt = update(UserSession).where(UserSession.revoked_at.is_(None))
        if except_session_id is not None:
            stmt = stmt.where(UserSession.id != except_session_id)
        result = self._s.execute(stmt.values(revoked_at=func.now()))
        return int(result.rowcount)  # type: ignore[attr-defined]

    def list_active_sessions(self, idle: timedelta) -> list[UserSession]:
        return list(
            self._s.scalars(
                select(UserSession)
                .where(
                    UserSession.revoked_at.is_(None),
                    UserSession.expires_at > func.now(),
                    UserSession.last_seen_at > func.now() - idle,
                )
                .order_by(UserSession.last_seen_at.desc())
                .limit(MAX_LISTED_SESSIONS)
            )
        )

    def set_password_hash(self, user_id: uuid.UUID, password_hash: str) -> None:
        self._s.execute(update(User).where(User.id == user_id).values(password_hash=password_hash))

    def mark_login(self, user_id: uuid.UUID) -> None:
        self._s.execute(update(User).where(User.id == user_id).values(last_login_at=func.now()))

    def get_password_hash(self, user_id: uuid.UUID) -> str | None:
        return self._s.scalar(select(User.password_hash).where(User.id == user_id))
