"""Casos de uso de autenticación: login, sesiones, cambio de organización y contraseñas (ADR-0005/0006)."""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.context import AuthContext, RequestInfo
from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.permissions import permissions_for
from app.core.security import (
    PasswordPolicyError,
    PasswordService,
    hash_token,
    identifier_hash,
    new_token,
    validate_password_policy,
)
from app.core.tenancy import apply_tenant_context
from app.models import UserSession
from app.repositories.auth import AuthRepository, MembershipInfo, ResetTargetNotAllowedError
from app.services.audit import AuditService

log = get_logger(__name__)


class InvalidCredentials(AppError):
    def __init__(self) -> None:
        # Mensaje idéntico exista o no el correo, o esté deshabilitada la cuenta (sin enumeración).
        super().__init__(
            status_code=401,
            code="invalid_credentials",
            title="Credenciales inválidas",
            detail="Correo o contraseña incorrectos.",
        )


class TooManyAttempts(AppError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            status_code=429,
            code="too_many_attempts",
            title="Demasiados intentos",
            detail="Demasiados intentos fallidos. Espere unos minutos e intente de nuevo.",
            headers={"Retry-After": str(max(retry_after_seconds, 1))},
        )


class InvalidResetToken(AppError):
    def __init__(self) -> None:
        super().__init__(
            status_code=400,
            code="invalid_reset_token",
            title="Enlace inválido o vencido",
            detail="El enlace de restablecimiento no es válido o ya fue usado. Solicite uno nuevo.",
        )


class WeakPassword(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=422, code="weak_password", title="Contraseña no permitida", detail=message
        )


class ForbiddenOrganization(AppError):
    def __init__(self) -> None:
        super().__init__(
            status_code=403,
            code="organization_forbidden",
            title="Acceso denegado",
            detail="No pertenece a esa iglesia.",
        )


@dataclass(frozen=True)
class LoginResult:
    session_token: str
    session_id: uuid.UUID
    user_id: uuid.UUID


@dataclass(frozen=True)
class IssuedResetToken:
    token: str
    expires_at_iso: str


def check_password(password: str, *, email: str | None = None) -> None:
    try:
        validate_password_policy(password, email=email)
    except PasswordPolicyError as exc:
        raise WeakPassword(str(exc)) from exc


class AuthService:
    def __init__(self, session: Session, settings: Settings, passwords: PasswordService) -> None:
        self._s = session
        self._settings = settings
        self._passwords = passwords
        self._repo = AuthRepository(session)
        self._audit = AuditService(session)

    # ------------------------------------------------------------------ login
    def login(self, *, email: str, password: str, info: RequestInfo) -> LoginResult:
        settings = self._settings
        email = email.strip().lower()
        ident = identifier_hash(email, settings.secret_key.get_secret_value())
        window = timedelta(minutes=settings.login_window_minutes)

        # 1) Bloqueo por intentos fallidos (no se registra el intento bloqueado: el bloqueo no se prolonga solo).
        now = self._repo.db_now()
        locks = [self._repo.identifier_lock(ident, window, settings.login_max_failures)]
        if info.ip:
            locks.append(self._repo.ip_lock(info.ip, window, settings.login_ip_max_failures))
        active_locks = [lock for lock in locks if lock is not None and lock > now]
        if active_locks:
            raise TooManyAttempts(int((max(active_locks) - now).total_seconds()) + 1)

        # 2) Verificación con tiempo equivalente exista o no el usuario.
        creds = self._repo.lookup_credentials(email)
        ok = False
        if creds is not None and creds.status == "active":
            ok = self._passwords.verify(creds.password_hash, password)
        else:
            self._passwords.verify_dummy(password)

        self._repo.record_login_attempt(identifier_hash=ident, ip=info.ip, succeeded=ok)
        if not ok or creds is None:
            self._s.commit()  # conserva el intento fallido aunque la petición termine en 401
            log.info("auth.login_failed")
            raise InvalidCredentials()

        # 3) Sesión nueva (token regenerado en cada login) con contexto de usuario.
        apply_tenant_context(self._s, organization_id=None, user_id=creds.user_id)
        memberships = self._repo.memberships_of_current_user()
        membership = memberships[0] if len(memberships) == 1 else None
        token = new_token()
        row = self._repo.create_session(
            user_id=creds.user_id,
            token_hash=hash_token(token),
            membership_id=membership.membership_id if membership else None,
            expires_at=utcnow() + timedelta(days=settings.session_absolute_days),
            ip=info.ip,
            user_agent=info.user_agent,
        )
        self._repo.mark_login(creds.user_id)
        if self._passwords.needs_rehash(creds.password_hash):
            self._repo.set_password_hash(creds.user_id, self._passwords.hash(password))
        if membership is not None:
            apply_tenant_context(
                self._s, organization_id=membership.organization_id, user_id=creds.user_id
            )
            self._audit.record(
                organization_id=membership.organization_id,
                actor_user_id=creds.user_id,
                action="auth.login",
                entity_type="session",
                entity_id=row.id,
                ip=info.ip,
                request_id=info.request_id,
            )
        return LoginResult(session_token=token, session_id=row.id, user_id=creds.user_id)

    # ------------------------------------------------------------------ sesión actual
    def resolve(self, token: str, info: RequestInfo) -> AuthContext | None:
        """Resuelve la cookie y fija el contexto de tenant de la transacción en curso."""
        resolved = self._repo.resolve_session(
            hash_token(token), timedelta(minutes=self._settings.session_idle_minutes)
        )
        if resolved is None:
            return None
        apply_tenant_context(
            self._s, organization_id=resolved.organization_id, user_id=resolved.user_id
        )
        self._repo.touch_session(resolved.session_id)
        return AuthContext(
            user_id=resolved.user_id,
            email=resolved.email,
            full_name=resolved.full_name,
            is_platform_admin=resolved.is_platform_admin,
            session_id=resolved.session_id,
            membership_id=resolved.membership_id,
            organization_id=resolved.organization_id,
            role=resolved.role,
            permissions=permissions_for(resolved.role) if resolved.role else frozenset(),
            ip=info.ip,
            request_id=info.request_id,
        )

    def memberships(self) -> list[MembershipInfo]:
        return self._repo.memberships_of_current_user()

    def list_sessions(self) -> list[UserSession]:
        return self._repo.list_active_sessions(
            timedelta(minutes=self._settings.session_idle_minutes)
        )

    def logout(self, ctx: AuthContext) -> None:
        self._repo.revoke_session(ctx.session_id)
        self._audit_for(ctx, "auth.logout", "session", ctx.session_id)

    def revoke_session(self, ctx: AuthContext, session_id: uuid.UUID) -> bool:
        """Revoca una sesión PROPIA (RLS impide tocar sesiones de otros usuarios)."""
        revoked = self._repo.revoke_session(session_id)
        if revoked:
            self._audit_for(ctx, "auth.session_revoked", "session", session_id)
        return revoked

    def revoke_other_sessions(self, ctx: AuthContext) -> int:
        count = self._repo.revoke_sessions(except_session_id=ctx.session_id)
        self._audit_for(ctx, "auth.other_sessions_revoked", "session", None, {"count": count})
        return count

    def select_organization(self, ctx: AuthContext, membership_id: uuid.UUID) -> MembershipInfo:
        target = next(
            (
                m
                for m in self._repo.memberships_of_current_user()
                if m.membership_id == membership_id
            ),
            None,
        )
        if target is None:
            raise ForbiddenOrganization()
        self._repo.set_active_membership(ctx.session_id, target.membership_id)
        apply_tenant_context(self._s, organization_id=target.organization_id, user_id=ctx.user_id)
        self._audit.record(
            organization_id=target.organization_id,
            actor_user_id=ctx.user_id,
            action="auth.organization_selected",
            entity_type="session",
            entity_id=ctx.session_id,
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
        return target

    # ------------------------------------------------------------------ contraseñas
    def change_password(
        self, ctx: AuthContext, *, current_password: str, new_password: str
    ) -> None:
        check_password(new_password, email=ctx.email)
        stored = self._repo.get_password_hash(ctx.user_id)
        if stored is None or not self._passwords.verify(stored, current_password):
            raise AppError(
                status_code=400,
                code="wrong_current_password",
                title="Contraseña actual incorrecta",
                detail="La contraseña actual no coincide.",
            )
        self._repo.set_password_hash(ctx.user_id, self._passwords.hash(new_password))
        revoked = self._repo.revoke_sessions(except_session_id=ctx.session_id)
        self._audit_for(
            ctx, "auth.password_changed", "user", ctx.user_id, {"sessions_revoked": revoked}
        )

    def issue_reset_token(self, ctx: AuthContext, target_user_id: uuid.UUID) -> IssuedResetToken:
        """Restablecimiento asistido por church_admin (D-01): el enlace se entrega fuera de banda."""
        if ctx.organization_id is None:
            raise ForbiddenOrganization()
        token = new_token()
        expires_at = utcnow() + timedelta(minutes=self._settings.reset_token_minutes)
        try:
            self._repo.create_admin_reset_token(
                user_id=target_user_id, token_hash=hash_token(token), expires_at=expires_at
            )
        except ResetTargetNotAllowedError as exc:
            # Mismo error exista o no el usuario en otra iglesia: no se revela su existencia.
            raise AppError(
                status_code=404, code="not_found", title="Recurso no encontrado"
            ) from exc
        self._audit_for(
            ctx,
            "user.password_reset_issued",
            "user",
            target_user_id,
            {"expires_at": expires_at.isoformat()},
        )
        return IssuedResetToken(token=token, expires_at_iso=expires_at.isoformat())

    def complete_reset(self, *, token: str, new_password: str, info: RequestInfo) -> None:
        # Se valida ANTES de consumir el token: una contraseña débil no debe gastar el enlace.
        check_password(new_password)
        user_id = self._repo.consume_reset_token(hash_token(token))
        if user_id is None:
            raise InvalidResetToken()
        apply_tenant_context(self._s, organization_id=None, user_id=user_id)
        self._repo.set_password_hash(user_id, self._passwords.hash(new_password))
        revoked = self._repo.revoke_sessions()
        for membership in self._repo.memberships_of_current_user():
            apply_tenant_context(
                self._s, organization_id=membership.organization_id, user_id=user_id
            )
            self._audit.record(
                organization_id=membership.organization_id,
                actor_user_id=user_id,
                action="auth.password_reset_completed",
                entity_type="user",
                entity_id=user_id,
                metadata={"sessions_revoked": revoked},
                ip=info.ip,
                request_id=info.request_id,
            )

    # ------------------------------------------------------------------ utilidades
    def _audit_for(
        self,
        ctx: AuthContext,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID | None,
        metadata: dict[str, object] | None = None,
    ) -> None:
        if ctx.organization_id is None:
            return  # sin iglesia activa no hay bitácora de tenant; queda el log estructurado
        self._audit.record(
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata=metadata,
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
