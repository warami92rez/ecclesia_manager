"""Comandos administrativos: alta de iglesia/usuarios y enlaces, con el rol propietario real."""

import pytest
from app.cli.admin import run
from app.core.config import Settings
from fastapi.testclient import TestClient

from tests.support import ORIGIN, Seeder

pytestmark = pytest.mark.db

PASSWORD = "contraseña inicial muy larga"


def _run(settings: Settings, *argv: str, password: str = PASSWORD) -> tuple[int, str]:
    lines: list[str] = []
    code = run(list(argv), settings=settings, password_reader=lambda: password, out=lines.append)
    return code, "\n".join(lines)


def _create(settings: Settings, slug: str, email: str) -> tuple[int, str]:
    return _run(
        settings,
        "create-organization",
        "--name", "IPUC Barrios Unidos",
        "--short-name", "Barrios Unidos",
        "--slug", slug,
        "--city", "Santa Rosa de Cabal, Risaralda",
        "--admin-email", email,
        "--admin-name", "Administrador de Prueba",
    )  # fmt: skip


def test_create_organization_seeds_admin_categories_and_audit(
    settings: Settings, seed: Seeder, client: TestClient
) -> None:
    code, out = _create(settings, "barrios-cli-1", "admin1@ejemplo.org")
    assert code == 0, out
    assert "slug=barrios-cli-1" in out

    org = seed.rows(
        "SELECT id, name, city, timezone, currency, status FROM organizations WHERE slug = 'barrios-cli-1'"
    )[0]
    assert org[1:] == (
        "IPUC Barrios Unidos",
        "Santa Rosa de Cabal, Risaralda",
        "America/Bogota",
        "COP",
        "active",
    )
    scopes = {
        row[0]: row[1]
        for row in seed.rows(
            "SELECT scope, count(*) FROM categories WHERE organization_id = :o GROUP BY scope",
            o=org[0],
        )
    }
    assert scopes == {"task": 7, "event": 4, "bill": 6}
    assert (
        seed.scalar("SELECT role FROM memberships WHERE organization_id = :o", o=org[0])
        == "church_admin"
    )
    actions = {
        r[0]
        for r in seed.rows("SELECT action FROM audit_logs WHERE organization_id = :o", o=org[0])
    }
    assert actions == {"organization.created", "membership.created"}
    # El administrador creado puede iniciar sesión con la contraseña indicada (guardada como Argon2id).
    assert str(
        seed.scalar("SELECT password_hash FROM users WHERE email = 'admin1@ejemplo.org'")
    ).startswith("$argon2id$")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin1@ejemplo.org", "password": PASSWORD},
        headers={"Origin": ORIGIN},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "church_admin"
    assert response.json()["organization"]["name"] == "IPUC Barrios Unidos"


def test_create_organization_rejects_duplicates_and_bad_input(
    settings: Settings, seed: Seeder
) -> None:
    assert _create(settings, "barrios-cli-2", "admin2@ejemplo.org")[0] == 0
    code, out = _create(settings, "barrios-cli-2", "otro2@ejemplo.org")
    assert code == 1 and "Ya existe" in out
    code, out = _create(settings, "barrios-cli-3", "admin2@ejemplo.org")
    assert code == 1 and "ya está registrado" in out
    # Ninguna de las fallidas dejó una iglesia a medias
    assert seed.scalar("SELECT count(*) FROM organizations WHERE slug = 'barrios-cli-3'") == 0
    code, out = _run(settings, "create-organization", "--name", "X", "--short-name", "X", "--slug", "Mal Slug",
                     "--admin-email", "a@b.co", "--admin-name", "A")  # fmt: skip
    assert code == 1 and "inválidos" in out
    code, out = _create(settings, "barrios-cli-4", "no-es-correo")
    assert code == 1 and "Correo" in out
    code, out = _run(settings, "create-organization", "--name", "X", "--short-name", "X", "--timezone", "Marte/Olimpo",
                     "--admin-email", "a@b.co", "--admin-name", "A")  # fmt: skip
    assert code == 1 and "Zona horaria" in out


def test_weak_password_is_rejected(settings: Settings) -> None:
    code, out = _run(
        settings, "create-organization", "--name", "X", "--short-name", "X", "--slug", "x-debil",
        "--admin-email", "debil@ejemplo.org", "--admin-name", "A", password="corta",
    )  # fmt: skip
    assert code == 1 and "al menos 12" in out


def test_create_user_and_reset_link_work_end_to_end(
    settings: Settings, seed: Seeder, client: TestClient
) -> None:
    assert _create(settings, "barrios-cli-5", "admin5@ejemplo.org")[0] == 0
    code, out = _run(
        settings, "create-user", "--org", "barrios-cli-5", "--email", "secretaria5@ejemplo.org",
        "--name", "Secretaría", "--role", "secretary",
    )  # fmt: skip
    assert code == 0, out
    assert (
        _run(
            settings,
            "create-user",
            "--org",
            "no-existe",
            "--email",
            "z@ejemplo.org",
            "--name",
            "Z",
            "--role",
            "viewer",
        )[0]
        == 1
    )

    code, out = _run(settings, "reset-link", "--email", "secretaria5@ejemplo.org")
    assert code == 0, out
    token = next(line for line in out.splitlines() if "token=" in line).split("token=")[1]
    reset = client.post(
        "/api/v1/auth/password/reset",
        json={"token": token, "new_password": "contraseña totalmente nueva 1"},
        headers={"Origin": ORIGIN},
    )
    assert reset.status_code == 204
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "secretaria5@ejemplo.org", "password": "contraseña totalmente nueva 1"},
        headers={"Origin": ORIGIN},
    )
    assert login.status_code == 200 and login.json()["role"] == "secretary"
    assert _run(settings, "reset-link", "--email", "nadie@ejemplo.org")[0] == 1


def test_command_requires_owner_url(settings: Settings) -> None:
    lines: list[str] = []
    no_owner = settings.model_copy(update={"database_url_owner": None})
    code = run(["reset-link", "--email", "a@b.co"], settings=no_owner, out=lines.append)
    assert code == 2 and "DATABASE_URL_OWNER" in lines[0]
