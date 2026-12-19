"""Configuración: ajustes de la iglesia, personas con acceso, categorías, avisos propios y actividad reciente."""

import datetime as dt
import uuid
from typing import Any

import pytest
from app.core.tenancy import apply_tenant_context
from app.repositories.notifications import NotificationRepository
from app.workers.jobs import purge_auth_data_at
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from tests.actors import Actor
from tests.support import ORIGIN, PASSWORD, Seeder, login

pytestmark = pytest.mark.db

SETTINGS = "/api/v1/settings/organization"
USERS = "/api/v1/users"
CATEGORIES = "/api/v1/settings/categories"
PREFERENCES = "/api/v1/notifications/preferences"
DASHBOARD = "/api/v1/dashboard/summary"


class Ctx:
    def __init__(self, client: TestClient, seed: Seeder) -> None:
        self.client, self.seed = client, seed
        self.org = seed.org()
        self.admin = Actor(client, seed, self.org, "church_admin")
        self.secretary = Actor(client, seed, self.org, "secretary")
        self.pastor = Actor(client, seed, self.org, "pastor")
        self.admin.activate()

    def invite(self, **overrides: Any) -> dict[str, Any]:
        body = {
            "email": f"nuevo{uuid.uuid4().hex[:8]}@ejemplo.org",
            "full_name": "Persona Nueva",
            "role": "deacon",
        } | overrides
        response = self.admin.post(USERS, body)
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created


@pytest.fixture
def c(client: TestClient, seed: Seeder) -> Ctx:
    return Ctx(client, seed)


# ---------------------------------------------------------------- ajustes
def test_admin_reads_and_edits_church_settings(c: Ctx) -> None:
    current = c.admin.get(SETTINGS).json()
    assert current["timezone"] == "America/Bogota"
    body = {
        "name": "  IPUC Barrios Unidos  ",
        "short_name": "Barrios Unidos",
        "city": "Santa Rosa de Cabal",
        "reminder_time": "07:30",
        "due_alert_offsets": [1, 7, 3],
    }
    response = c.admin.put(SETTINGS, body)
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved["name"] == "IPUC Barrios Unidos"
    assert saved["reminder_time"] == "07:30"
    assert saved["due_alert_offsets"] == [7, 3, 1]
    assert saved["timezone"] == "America/Bogota"  # no se edita
    assert c.admin.get(SETTINGS).json() == saved
    actions = c.seed.rows(
        "SELECT action FROM audit_logs WHERE organization_id = :o AND action = 'settings.updated'",
        o=c.org.id,
    )
    assert len(actions) == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"name": "  "},
        {"reminder_time": "25:00"},
        {"reminder_time": "7:30"},
        {"due_alert_offsets": []},
        {"due_alert_offsets": [3, 3]},
        {"due_alert_offsets": [-1]},
        {"due_alert_offsets": [90]},
        {"due_alert_offsets": [1, 2, 3, 4, 5, 6, 7]},
    ],
)
def test_invalid_settings_are_rejected(c: Ctx, overrides: dict[str, Any]) -> None:
    body = {
        "name": "Iglesia",
        "short_name": "Iglesia",
        "city": None,
        "reminder_time": "08:00",
        "due_alert_offsets": [3],
    } | overrides
    assert c.admin.put(SETTINGS, body).status_code == 422


def test_only_the_admin_touches_configuration(c: Ctx) -> None:
    body = {
        "name": "X",
        "short_name": "X",
        "city": None,
        "reminder_time": "08:00",
        "due_alert_offsets": [3],
    }
    c.secretary.activate()
    assert c.secretary.get(SETTINGS).status_code == 403
    assert c.secretary.put(SETTINGS, body).status_code == 403
    assert c.secretary.get(USERS).status_code == 403
    assert (
        c.secretary.post(USERS, {"email": "a@b.co", "full_name": "A", "role": "viewer"}).status_code
        == 403
    )
    assert c.secretary.get(CATEGORIES).status_code == 403
    assert c.secretary.post(CATEGORIES, {"scope": "task", "name": "Z"}).status_code == 403


# ---------------------------------------------------------------- personas
def test_invite_creates_account_and_one_time_link(c: Ctx, client: TestClient) -> None:
    invited = c.invite(role="treasurer")
    assert invited["user"]["role"] == "treasurer" and invited["user"]["status"] == "active"
    assert invited["reset_path"].endswith(invited["token"])
    people = c.admin.get(USERS).json()
    assert any(p["id"] == invited["user"]["id"] for p in people)
    assert [p["is_you"] for p in people].count(True) == 1

    # La persona fija su propia contraseña con el enlace y entra; el enlace no sirve dos veces.
    anonymous = TestClient(client.app)
    done = anonymous.post(
        "/api/v1/auth/password/reset",
        json={"token": invited["token"], "new_password": PASSWORD},
        headers={"Origin": ORIGIN},
    )
    assert done.status_code == 204, done.text
    again = anonymous.post(
        "/api/v1/auth/password/reset",
        json={"token": invited["token"], "new_password": PASSWORD},
        headers={"Origin": ORIGIN},
    )
    assert again.status_code >= 400
    me = anonymous.post(
        "/api/v1/auth/login",
        json={"email": invited["user"]["email"], "password": PASSWORD},
        headers={"Origin": ORIGIN},
    )
    assert me.status_code == 200
    assert me.json()["role"] == "treasurer"
    # Nunca se guarda el enlace en la bitácora.
    leaked = c.seed.rows(
        "SELECT 1 FROM audit_logs WHERE organization_id = :o AND metadata::text LIKE :t",
        o=c.org.id,
        t=f"%{invited['token']}%",
    )
    assert leaked == []


def test_invite_rejects_a_taken_email_with_a_neutral_message(c: Ctx) -> None:
    other = c.seed.org()
    taken = c.seed.member(other, "viewer")
    response = c.admin.post(USERS, {"email": taken.email, "full_name": "Otra", "role": "viewer"})
    assert response.status_code == 409
    assert response.json()["code"] == "email_unavailable"
    mine = c.invite()
    again = c.admin.post(
        USERS, {"email": mine["user"]["email"].upper(), "full_name": "Otra", "role": "viewer"}
    )
    assert again.status_code == 409
    assert again.json()["title"] == response.json()["title"]


@pytest.mark.parametrize(
    "body",
    [
        {"email": "sin-arroba", "full_name": "A", "role": "viewer"},
        {"email": "a@b.co", "full_name": "  ", "role": "viewer"},
        {"email": "a@b.co", "full_name": "A", "role": "platform_admin"},
    ],
)
def test_invalid_invitations_are_rejected(c: Ctx, body: dict[str, str]) -> None:
    assert c.admin.post(USERS, body).status_code == 422


def test_change_role_and_deactivate_and_reactivate(c: Ctx) -> None:
    invited = c.invite(role="viewer")
    member_id = invited["user"]["id"]
    changed = c.admin.put(f"{USERS}/{member_id}/role", {"role": "secretary"})
    assert changed.status_code == 200 and changed.json()["role"] == "secretary"
    off = c.admin.post(f"{USERS}/{member_id}/deactivate")
    assert off.status_code == 200 and off.json()["status"] == "revoked"
    on = c.admin.post(f"{USERS}/{member_id}/reactivate")
    assert on.status_code == 200 and on.json()["status"] == "active"
    actions = {
        row[0]
        for row in c.seed.rows(
            "SELECT action FROM audit_logs WHERE organization_id = :o", o=c.org.id
        )
    }
    assert {
        "membership.invited",
        "membership.role_changed",
        "membership.deactivated",
        "membership.reactivated",
    } <= actions
    assert c.admin.post(f"{USERS}/{uuid.uuid4()}/deactivate").status_code == 404
    assert c.admin.put(f"{USERS}/{member_id}/role", {"role": "dios"}).status_code == 422


def test_deactivated_person_loses_access_immediately(c: Ctx, client: TestClient) -> None:
    target = c.seed.member(c.org, "secretary")
    victim = TestClient(client.app)
    login(victim, target)
    assert victim.get("/api/v1/tasks").status_code == 200
    member_id = c.seed.scalar(
        "SELECT id FROM memberships WHERE user_id = :u AND organization_id = :o",
        u=target.id,
        o=c.org.id,
    )
    c.admin.activate()
    assert c.admin.post(f"{USERS}/{member_id}/deactivate").status_code == 200
    assert victim.get("/api/v1/tasks").status_code in (401, 403)


def test_the_church_always_keeps_an_active_admin(c: Ctx) -> None:
    me = next(p for p in c.admin.get(USERS).json() if p["is_you"])
    # No puede quitarse su propio acceso ni dejar de ser la única administración.
    assert c.admin.post(f"{USERS}/{me['id']}/deactivate").json()["code"] == "cannot_deactivate_self"
    last = c.admin.put(f"{USERS}/{me['id']}/role", {"role": "viewer"})
    assert last.status_code == 409 and last.json()["code"] == "last_admin"
    # Con una segunda administración sí se puede.
    c.invite(role="church_admin")
    assert c.admin.put(f"{USERS}/{me['id']}/role", {"role": "viewer"}).status_code == 200
    # Y ahora la otra es la única: ya nadie la puede quitar (ni el rol ni el acceso, aunque el actor sea ella misma).
    still = c.seed.scalar(
        "SELECT count(*) FROM memberships WHERE organization_id = :o AND role = 'church_admin' AND status = 'active'",
        o=c.org.id,
    )
    assert still == 1


def test_users_of_other_churches_are_invisible(c: Ctx) -> None:
    other = c.seed.org()
    stranger = c.seed.member(other, "church_admin")
    emails = {p["email"] for p in c.admin.get(USERS).json()}
    assert stranger.email not in emails
    stranger_member = c.seed.scalar(
        "SELECT id FROM memberships WHERE user_id = :u AND organization_id = :o",
        u=stranger.id,
        o=other.id,
    )
    assert c.admin.post(f"{USERS}/{stranger_member}/deactivate").status_code == 404
    assert c.admin.put(f"{USERS}/{stranger_member}/role", {"role": "viewer"}).status_code == 404


# ---------------------------------------------------------------- categorías
def test_categories_create_rename_archive_restore(c: Ctx) -> None:
    created = c.admin.post(CATEGORIES, {"scope": "task", "name": "Aseo", "color": "#126a40"})
    assert created.status_code == 201, created.text
    category = created.json()
    assert category["is_system"] is False and category["archived"] is False
    renamed = c.admin.put(
        f"{CATEGORIES}/{category['id']}", {"name": "Aseo del templo", "color": None}
    )
    assert renamed.status_code == 200 and renamed.json()["name"] == "Aseo del templo"
    archived = c.admin.post(f"{CATEGORIES}/{category['id']}/archive")
    assert archived.json()["archived"] is True
    assert any(x["id"] == category["id"] for x in c.admin.get(CATEGORIES, scope="task").json())
    restored = c.admin.post(f"{CATEGORIES}/{category['id']}/restore")
    assert restored.json()["archived"] is False


def test_category_names_are_unique_per_scope_and_validated(c: Ctx) -> None:
    c.admin.post(CATEGORIES, {"scope": "task", "name": "Aseo"})
    duplicate = c.admin.post(CATEGORIES, {"scope": "task", "name": "aseo"})
    assert duplicate.status_code == 409
    assert c.admin.post(CATEGORIES, {"scope": "event", "name": "Aseo"}).status_code == 201
    assert c.admin.post(CATEGORIES, {"scope": "task", "name": " "}).status_code == 422
    assert (
        c.admin.post(CATEGORIES, {"scope": "task", "name": "X", "color": "rojo"}).status_code == 422
    )
    assert c.admin.post(CATEGORIES, {"scope": "otra", "name": "X"}).status_code == 422


def test_system_categories_cannot_be_renamed_or_archived(c: Ctx) -> None:
    c.seed.execute(
        "INSERT INTO categories (id, organization_id, scope, name, is_system) VALUES (:i, :o, 'event', 'Culto', true)",
        i=uuid.uuid4(),
        o=c.org.id,
    )
    system = next(x for x in c.admin.get(CATEGORIES, scope="event").json() if x["is_system"])
    assert c.admin.put(f"{CATEGORIES}/{system['id']}", {"name": "Otro"}).status_code == 409
    assert c.admin.post(f"{CATEGORIES}/{system['id']}/archive").status_code == 409
    recolor = c.admin.put(
        f"{CATEGORIES}/{system['id']}", {"name": system["name"], "color": "#126a40"}
    )
    assert recolor.status_code == 200


def test_archived_categories_are_not_offered_but_kept(c: Ctx) -> None:
    category = c.admin.post(CATEGORIES, {"scope": "task", "name": "Antigua"}).json()
    c.admin.post(f"{CATEGORIES}/{category['id']}/archive")
    c.secretary.activate()
    refused = c.secretary.post(
        "/api/v1/tasks", {"title": "Con categoría archivada", "category_id": category["id"]}
    )
    assert refused.status_code in (404, 409, 422)


# ---------------------------------------------------------------- preferencias de avisos
def test_mute_a_notification_type_and_stop_receiving_it(c: Ctx) -> None:
    c.secretary.activate()
    prefs = c.secretary.get(PREFERENCES).json()
    kinds = {i["type"] for i in prefs["items"]}
    assert "task_due" in kinds and all(i["muted"] is False for i in prefs["items"])
    saved = c.secretary.put(PREFERENCES, {"muted": ["task_due", "task_due", "bill_due"]})
    assert saved.status_code == 200, saved.text
    muted = {i["type"] for i in saved.json()["items"] if i["muted"]}
    assert muted == {"task_due", "bill_due"}
    assert c.secretary.put(PREFERENCES, {"muted": ["no_existe"]}).status_code == 422
    cleared = c.secretary.put(PREFERENCES, {"muted": []})
    assert not any(i["muted"] for i in cleared.json()["items"])


def test_a_muted_type_is_not_inserted_for_that_person_only(c: Ctx, database: Any) -> None:

    c.secretary.activate()
    c.secretary.put(PREFERENCES, {"muted": ["task_due"]})
    engine = create_engine(database.worker_url)
    try:
        with Session(engine) as session:
            apply_tenant_context(session, organization_id=c.org.id, user_id=None)
            repo = NotificationRepository(session)
            first = repo.insert_once(
                organization_id=c.org.id,
                recipient_membership_id=c.secretary.membership,
                type_="task_due",
                title="Vence",
                body=None,
                entity_type=None,
                entity_id=None,
                dedupe_key="k1",
            )
            second = repo.insert_once(
                organization_id=c.org.id,
                recipient_membership_id=c.pastor.membership,
                type_="task_due",
                title="Vence",
                body=None,
                entity_type=None,
                entity_id=None,
                dedupe_key="k2",
            )
            session.commit()
    finally:
        engine.dispose()
    assert first is False and second is True


# ---------------------------------------------------------------- actividad reciente
def test_recent_activity_lists_allowed_actions_only(c: Ctx) -> None:
    c.secretary.activate()
    category = c.seed.category(c.org, "task", "Servicio")
    created = c.secretary.post(
        "/api/v1/tasks", {"title": "Barrer el templo", "category_id": str(category)}
    )
    assert created.status_code == 201, created.text
    c.seed.execute(
        "INSERT INTO audit_logs (id, organization_id, action, entity_type, entity_id) "
        "VALUES (:i, :o, 'pastoral.family_viewed', 'family', :e), (:j, :o, 'meeting.viewed', 'meeting', :e)",
        i=uuid.uuid4(),
        j=uuid.uuid4(),
        o=c.org.id,
        e=uuid.uuid4(),
    )
    c.admin.activate()
    widgets = {w["key"]: w for w in c.admin.get(DASHBOARD).json()["widgets"]}
    activity = widgets["recent_activity"]
    assert activity["state"] == "ready"
    titles = [i["title"] for i in activity["items"]]
    assert "Se creó una tarea" in titles
    assert not any("pastoral" in t.lower() or "familia" in t.lower() for t in titles)
    assert all(i["href"].startswith("/") for i in activity["items"])
    assert all("Barrer" not in t for t in titles)  # nunca el contenido


def test_recent_activity_is_not_shown_to_those_without_audit_permission(c: Ctx) -> None:
    c.secretary.activate()
    keys = {w["key"] for w in c.secretary.get(DASHBOARD).json()["widgets"]}
    assert "recent_activity" not in keys


# ---------------------------------------------------------------- limpieza (W-07)
def test_purge_removes_old_auth_data_and_keeps_the_recent(c: Ctx, database: Any) -> None:

    old = dt.datetime.now(dt.UTC) - dt.timedelta(days=90)
    c.seed.execute(
        "INSERT INTO login_attempts (id, identifier_hash, succeeded, attempted_at) "
        "VALUES (:a, '\\xa1', false, :old), (:b, '\\xa2', false, now())",
        a=uuid.uuid4(),
        b=uuid.uuid4(),
        old=old,
    )
    engine = create_engine(database.worker_url)
    try:
        removed = purge_auth_data_at(engine, retention_days=30)
        again = purge_auth_data_at(engine, retention_days=30)
    finally:
        engine.dispose()
    assert removed >= 1 and again == 0
    left = c.seed.rows("SELECT id FROM login_attempts WHERE identifier_hash IN ('\\xa1', '\\xa2')")
    assert len(left) == 1
