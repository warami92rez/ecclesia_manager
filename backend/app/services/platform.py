"""Operaciones de plataforma (alta de iglesias y usuarios, enlaces de restablecimiento).

Solo las invoca el comando administrativo (``app.cli.admin``) con el rol propietario de la BD: no hay API pública
ni interfaz de plataforma en el MVP (ADR-0007). Aun así respetan RLS: para cada iglesia fijan su contexto.
"""

import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.permissions import Role
from app.core.security import (
    PasswordPolicyError,
    PasswordService,
    hash_token,
    new_token,
    validate_password_policy,
)
from app.core.seeds import SEED_CATEGORIES
from app.core.tenancy import apply_tenant_context
from app.models import Category, Membership, Organization, User
from app.repositories.auth import AuthRepository
from app.schemas.auth import validate_email_format
from app.services.audit import AuditService


class PlatformError(Exception):
    """Error operativo con mensaje apto para mostrar en la consola."""


@dataclass(frozen=True)
class CreatedOrganization:
    organization_id: uuid.UUID
    admin_user_id: uuid.UUID
    slug: str


@dataclass(frozen=True)
class IssuedLink:
    token: str
    expires_at: datetime
    organizations: int


def slugify(value: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


class PlatformService:
    def __init__(self, session: Session, settings: Settings, passwords: PasswordService) -> None:
        self._s = session
        self._settings = settings
        self._passwords = passwords
        self._audit = AuditService(session)
        self._repo = AuthRepository(session)

    # ------------------------------------------------------------------ iglesias
    def create_organization(
        self,
        *,
        name: str,
        short_name: str,
        slug: str | None,
        city: str | None,
        timezone: str,
        admin_email: str,
        admin_name: str,
        admin_password: str,
    ) -> CreatedOrganization:
        name, short_name = name.strip(), short_name.strip()
        slug = slug or slugify(short_name or name)
        if not name or not short_name or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise PlatformError(
                "Nombre, nombre corto o slug inválidos (slug: minúsculas, números y guiones)."
            )
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise PlatformError(f"Zona horaria desconocida: {timezone}") from exc
        email = self._check_email(admin_email)
        self._check_password(admin_password, email)
        if self._find_org(slug) is not None:
            raise PlatformError(f"Ya existe una iglesia con el slug '{slug}'.")

        org_id, user_id = uuid.uuid4(), uuid.uuid4()
        # Contexto de la iglesia NUEVA: las políticas RLS exigen id = app_current_org().
        apply_tenant_context(self._s, organization_id=org_id, user_id=user_id)
        try:
            self._s.add(
                Organization(
                    id=org_id,
                    name=name,
                    short_name=short_name,
                    slug=slug,
                    city=city,
                    timezone=timezone,
                )
            )
            self._s.flush()
            self._s.add(
                User(
                    id=user_id,
                    email=email,
                    full_name=admin_name.strip(),
                    password_hash=self._passwords.hash(admin_password),
                )
            )
            self._s.flush()
        except IntegrityError as exc:
            raise PlatformError(f"El correo {email} ya está registrado; use otro correo.") from exc
        self._s.add(
            Membership(organization_id=org_id, user_id=user_id, role=Role.CHURCH_ADMIN.value)
        )
        for scope, names in SEED_CATEGORIES.items():
            for order, category_name in enumerate(names):
                self._s.add(
                    Category(
                        organization_id=org_id,
                        scope=scope,
                        name=category_name,
                        is_system=True,
                        sort_order=order,
                    )
                )
        self._s.flush()
        self._audit.record(
            organization_id=org_id,
            actor_user_id=None,
            action="organization.created",
            entity_type="organization",
            entity_id=org_id,
            metadata={"via": "cli", "slug": slug},
        )
        self._audit.record(
            organization_id=org_id,
            actor_user_id=None,
            action="membership.created",
            entity_type="user",
            entity_id=user_id,
            metadata={"via": "cli", "role": Role.CHURCH_ADMIN.value},
        )
        return CreatedOrganization(organization_id=org_id, admin_user_id=user_id, slug=slug)

    # ------------------------------------------------------------------ usuarios
    def create_user(
        self,
        *,
        slug: str,
        email: str,
        full_name: str,
        role: str,
        password: str,
    ) -> uuid.UUID:
        if role not in {r.value for r in Role}:
            raise PlatformError(f"Rol desconocido: {role}")
        email = self._check_email(email)
        self._check_password(password, email)
        org_id = self._find_org(slug)
        if org_id is None:
            raise PlatformError(f"No existe la iglesia '{slug}'.")
        user_id = uuid.uuid4()
        apply_tenant_context(self._s, organization_id=org_id, user_id=user_id)
        try:
            self._s.add(
                User(
                    id=user_id,
                    email=email,
                    full_name=full_name.strip(),
                    password_hash=self._passwords.hash(password),
                )
            )
            self._s.flush()
        except IntegrityError as exc:
            raise PlatformError(f"El correo {email} ya está registrado.") from exc
        self._s.add(Membership(organization_id=org_id, user_id=user_id, role=role))
        self._s.flush()
        self._audit.record(
            organization_id=org_id,
            actor_user_id=None,
            action="membership.created",
            entity_type="user",
            entity_id=user_id,
            metadata={"via": "cli", "role": role},
        )
        return user_id

    def issue_reset_link(self, *, email: str) -> IssuedLink:
        """Enlace de un solo uso para un usuario existente (el operador lo entrega fuera de banda)."""
        creds = self._repo.lookup_credentials(self._check_email(email))
        if creds is None:
            raise PlatformError("No existe un usuario con ese correo.")
        apply_tenant_context(self._s, organization_id=None, user_id=creds.user_id)
        token = new_token()
        expires_at = utcnow() + timedelta(minutes=self._settings.reset_token_minutes)
        self._s.execute(
            text(
                "UPDATE password_reset_tokens SET used_at = now() WHERE user_id = :u AND used_at IS NULL"
            ),
            {"u": creds.user_id},
        )
        self._s.execute(
            text(
                "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) VALUES (:u, :h, :e)"
            ),
            {"u": creds.user_id, "h": hash_token(token), "e": expires_at},
        )
        memberships = self._repo.memberships_of_current_user()
        for membership in memberships:
            apply_tenant_context(
                self._s, organization_id=membership.organization_id, user_id=creds.user_id
            )
            self._audit.record(
                organization_id=membership.organization_id,
                actor_user_id=None,
                action="user.password_reset_issued",
                entity_type="user",
                entity_id=creds.user_id,
                metadata={"via": "cli", "expires_at": expires_at.isoformat()},
            )
        return IssuedLink(token=token, expires_at=expires_at, organizations=len(memberships))

    # ------------------------------------------------------------------ utilidades
    def _find_org(self, slug: str) -> uuid.UUID | None:
        value: uuid.UUID | None = self._s.execute(
            text("SELECT platform_find_organization(:s)"), {"s": slug}
        ).scalar_one()
        return value

    @staticmethod
    def _check_email(email: str) -> str:
        try:
            return validate_email_format(email)
        except ValueError as exc:
            raise PlatformError(str(exc)) from exc

    @staticmethod
    def _check_password(password: str, email: str) -> None:
        try:
            validate_password_policy(password, email=email)
        except PasswordPolicyError as exc:
            raise PlatformError(str(exc)) from exc
