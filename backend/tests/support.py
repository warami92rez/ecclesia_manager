"""Ayudas de prueba: datos semilla (con el superusuario, que ignora RLS) y cliente autenticado."""

import datetime as dt
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.core.security import PasswordService
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text

from tests.dbtools import TestDatabase

PASSWORD = "contraseña-de-prueba-1"
ORIGIN = "http://testserver"


@dataclass(frozen=True)
class SeededUser:
    id: uuid.UUID
    email: str
    password: str


@dataclass(frozen=True)
class SeededOrg:
    id: uuid.UUID
    slug: str
    name: str


class Seeder:
    """Crea datos con el rol administrador de la BD de pruebas (nunca con ipuc_app)."""

    def __init__(self, db: TestDatabase, settings: Settings) -> None:
        self.engine: Engine = create_engine(db.admin_sqlalchemy_url)
        self._passwords = PasswordService(settings)

    def dispose(self) -> None:
        self.engine.dispose()

    def org(self, name: str | None = None, *, status: str = "active") -> SeededOrg:
        org_id = uuid.uuid4()
        slug = f"iglesia-{org_id.hex[:10]}"
        name = name or f"Iglesia {slug}"
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations (id, name, short_name, slug, status) "
                    "VALUES (:i, :n, :n, :s, :st)"
                ),
                {"i": org_id, "n": name, "s": slug, "st": status},
            )
        return SeededOrg(id=org_id, slug=slug, name=name)

    def user(
        self,
        *,
        password: str = PASSWORD,
        status: str = "active",
        platform_admin: bool = False,
        full_name: str = "Usuario de Prueba",
    ) -> SeededUser:
        user_id = uuid.uuid4()
        email = f"u{user_id.hex[:12]}@ejemplo.org"
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, email, full_name, password_hash, status, is_platform_admin) "
                    "VALUES (:i, :e, :n, :h, :s, :p)"
                ),
                {
                    "i": user_id,
                    "e": email,
                    "n": full_name,
                    "h": self._passwords.hash(password),
                    "s": status,
                    "p": platform_admin,
                },
            )
        return SeededUser(id=user_id, email=email, password=password)

    def membership(
        self, org: SeededOrg, user: SeededUser, role: str = "secretary", status: str = "active"
    ) -> uuid.UUID:
        membership_id = uuid.uuid4()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO memberships (id, organization_id, user_id, role, status) "
                    "VALUES (:i, :o, :u, :r, :s)"
                ),
                {"i": membership_id, "o": org.id, "u": user.id, "r": role, "s": status},
            )
        return membership_id

    def member(self, org: SeededOrg, role: str = "secretary", **user_kwargs: object) -> SeededUser:
        user = self.user(**user_kwargs)  # type: ignore[arg-type]
        self.membership(org, user, role)
        return user

    def category(self, org: SeededOrg, scope: str = "event", name: str | None = None) -> uuid.UUID:
        category_id = uuid.uuid4()
        self.execute(
            "INSERT INTO categories (id, organization_id, scope, name) VALUES (:i, :o, :s, :n)",
            i=category_id,
            o=org.id,
            s=scope,
            n=name or f"{scope}-{category_id.hex[:6]}",
        )
        return category_id

    def execute(self, sql: str, **params: object) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(sql), params)

    def rows(self, sql: str, **params: object) -> list[tuple[object, ...]]:
        with self.engine.connect() as conn:
            return [tuple(r) for r in conn.execute(text(sql), params)]

    def scalar(self, sql: str, **params: object) -> object:
        with self.engine.connect() as conn:
            return conn.execute(text(sql), params).scalar()


@contextmanager
def seeder(db: TestDatabase, settings: Settings) -> Iterator[Seeder]:
    s = Seeder(db, settings)
    try:
        yield s
    finally:
        s.dispose()


def login(client: TestClient, user: SeededUser, password: str | None = None) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": password or user.password},
        headers={"Origin": ORIGIN},
    )
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def write_headers(me: dict[str, object]) -> dict[str, str]:
    """Cabeceras de una petición con efectos hecha por el navegador de la propia aplicación."""
    return {"Origin": ORIGIN, "X-CSRF-Token": str(me["csrf_token"])}


def local_today() -> dt.date:
    """Hoy en la zona de la iglesia de prueba (America/Bogota), como lo calcula la aplicación.

    ``dt.date.today()`` usa la zona del sistema (UTC en CI): entre las 00:00 y las 05:00 UTC difiere un día y haría
    fallar pruebas por hora del día.
    """
    return dt.datetime.now(ZoneInfo("America/Bogota")).date()
