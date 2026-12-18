"""Tareas: CRUD, reglas de transición, filtros, tablero, alcance por rol y aislamiento."""

import datetime as dt
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.support import SeededOrg, Seeder, login, write_headers

pytestmark = pytest.mark.db

TASKS = "/api/v1/tasks"


class Actor:
    def __init__(self, client: TestClient, seed: Seeder, org: SeededOrg, role: str) -> None:
        self.client = client
        self.user = seed.member(org, role)
        self.membership = uuid.UUID(
            str(
                seed.scalar(
                    "SELECT id FROM memberships WHERE user_id = :u AND organization_id = :o",
                    u=self.user.id,
                    o=org.id,
                )
            )
        )
        self.activate()

    def activate(self) -> None:
        """Inicia sesión como esta persona (el cliente de pruebas guarda una sola sesión a la vez)."""
        self.client.cookies.clear()
        self.h = write_headers(login(self.client, self.user))

    def post(self, url: str, body: Any = None) -> Any:
        return self.client.post(url, json=body if body is not None else {}, headers=self.h)

    def put(self, url: str, body: Any) -> Any:
        return self.client.put(url, json=body, headers=self.h)


class Ctx:
    def __init__(self, client: TestClient, seed: Seeder) -> None:
        self.client, self.seed = client, seed
        self.org = seed.org()
        self.category = seed.category(self.org, "task", "Aseo")
        self.secretary = Actor(client, seed, self.org, "secretary")

    def body(self, **overrides: Any) -> dict[str, Any]:
        base: dict[str, Any] = {"title": "Barrer el templo", "category_id": str(self.category)}
        base.update(overrides)
        return base

    def create(self, actor: Actor | None = None, **overrides: Any) -> dict[str, Any]:
        actor = actor or self.secretary
        response = actor.post(TASKS, self.body(**overrides))
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created


@pytest.fixture
def c(client: TestClient, seed: Seeder) -> Ctx:
    return Ctx(client, seed)


def test_create_defaults_and_read(c: Ctx) -> None:
    created = c.create(priority="high", description="Todo el salón")
    assert (created["status"], created["priority"], created["completed_at"]) == (
        "pending",
        "high",
        None,
    )
    assert created["is_overdue"] is False
    assert c.client.get(f"{TASKS}/{created['id']}").json()["title"] == "Barrer el templo"


def test_valid_transitions_and_completed_at_stay_coherent(c: Ctx) -> None:
    task = c.create()

    def move(target: str) -> Any:
        return c.secretary.post(f"{TASKS}/{task['id']}/status", {"status": target})

    assert move("in_progress").json()["status"] == "in_progress"
    assert move("blocked").json()["status"] == "blocked"
    done = move("completed").json()
    assert done["status"] == "completed" and done["completed_at"] is not None
    reopened = move("in_progress").json()
    assert reopened["status"] == "in_progress" and reopened["completed_at"] is None
    assert move("cancelled").json()["status"] == "cancelled"
    assert move("pending").json()["status"] == "pending"


@pytest.mark.parametrize(
    ("start", "target"),
    [
        ("completed", "pending"),
        ("completed", "cancelled"),
        ("cancelled", "completed"),
        ("cancelled", "in_progress"),
    ],
)
def test_forbidden_transitions_are_rejected(c: Ctx, start: str, target: str) -> None:
    task = c.create()
    path = {"completed": ["completed"], "cancelled": ["cancelled"]}[start]
    for step in path:
        c.secretary.post(f"{TASKS}/{task['id']}/status", {"status": step})
    response = c.secretary.post(f"{TASKS}/{task['id']}/status", {"status": target})
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "invalid_status_transition"


def test_same_status_is_a_no_op(c: Ctx) -> None:
    task = c.create()
    assert (
        c.secretary.post(f"{TASKS}/{task['id']}/status", {"status": "pending"}).status_code == 200
    )


def test_unknown_status_is_a_validation_error(c: Ctx) -> None:
    task = c.create()
    assert (
        c.secretary.post(f"{TASKS}/{task['id']}/status", {"status": "archived"}).status_code == 422
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": " "},
        {"priority": "critical"},
        {"starts_at": "2026-03-02T10:00:00-05:00", "due_at": "2026-03-01T10:00:00-05:00"},
        {"due_at": "2026-03-01T10:00:00"},
    ],
)
def test_invalid_tasks_are_rejected(c: Ctx, overrides: dict[str, Any]) -> None:
    assert c.secretary.post(TASKS, c.body(**overrides)).status_code == 422


def test_category_and_assignee_are_validated_per_church(c: Ctx) -> None:
    other = c.seed.org()
    foreign_cat = c.seed.category(other, "task")
    event_cat = c.seed.category(c.org, "event")
    stranger = c.seed.membership(other, c.seed.user(), "secretary")
    for overrides, code in (
        ({"category_id": str(foreign_cat)}, "invalid_category"),
        ({"category_id": str(event_cat)}, "invalid_category"),
        ({"assignee_membership_id": str(stranger)}, "invalid_assignee"),
        ({"assignee_membership_id": str(uuid.uuid4())}, "invalid_assignee"),
    ):
        response = c.secretary.post(TASKS, c.body(**overrides))
        assert response.status_code == 422, overrides
        assert response.json()["code"] == code


def test_overdue_is_derived_and_filters_work(c: Ctx) -> None:
    past = (dt.datetime.now(dt.UTC) - dt.timedelta(days=3)).isoformat()
    future = (dt.datetime.now(dt.UTC) + dt.timedelta(days=3)).isoformat()
    overdue = c.create(title="Vencida", due_at=past)
    soon = c.create(title="Próxima", due_at=future, priority="urgent")
    c.create(title="Sin fecha")
    done = c.create(title="Hecha y vieja", due_at=past)
    c.secretary.post(f"{TASKS}/{done['id']}/status", {"status": "completed"})

    def titles(**params: Any) -> list[str]:
        return [t["title"] for t in c.client.get(TASKS, params=params).json()["items"]]

    assert overdue["is_overdue"] is True
    assert titles(due="overdue") == ["Vencida"]  # una completada no está vencida
    assert titles(due="upcoming") == ["Próxima"]
    assert titles(due="none") == ["Sin fecha"]
    assert titles(priority="urgent") == ["Próxima"]
    assert titles(status="completed") == ["Hecha y vieja"]
    assert sorted(titles(status=["pending", "completed"])) == [
        "Hecha y vieja",
        "Próxima",
        "Sin fecha",
        "Vencida",
    ]
    assert titles(q="próx") == ["Próxima"]
    assert titles(q="100%") == []  # los comodines del usuario se escapan
    assert soon["id"] in [
        t["id"]
        for t in c.client.get(TASKS, params={"category_id": str(c.category)}).json()["items"]
    ]


def test_pagination_is_done_by_the_server(c: Ctx) -> None:
    for i in range(7):
        c.create(title=f"Tarea {i}")
    page = c.client.get(TASKS, params={"page": 2, "page_size": 3}).json()
    assert (page["total"], page["page"], page["page_size"], len(page["items"])) == (7, 2, 3, 3)
    assert c.client.get(TASKS, params={"page_size": 500}).status_code == 422


def test_board_groups_by_status_and_hides_old_closed_tasks(c: Ctx) -> None:
    c.create(title="A")
    b = c.create(title="B")
    old = c.create(title="Antigua cerrada")
    c.secretary.post(f"{TASKS}/{b['id']}/status", {"status": "in_progress"})
    c.secretary.post(f"{TASKS}/{old['id']}/status", {"status": "completed"})
    with (
        c.seed.engine.begin() as conn
    ):  # el disparador set_updated_at pisaría el valor: se suspende en esta transacción
        conn.execute(text("SET LOCAL session_replication_role = replica"))
        conn.execute(
            text("UPDATE tasks SET updated_at = now() - interval '45 days' WHERE id = :i"),
            {"i": uuid.UUID(old["id"])},
        )
    board = c.client.get(f"{TASKS}/board").json()
    assert set(board["columns"]) == {"pending", "in_progress", "blocked", "completed", "cancelled"}
    assert [t["title"] for t in board["columns"]["pending"]] == ["A"]
    assert [t["title"] for t in board["columns"]["in_progress"]] == ["B"]
    assert board["columns"]["completed"] == []
    assert board["truncated"] is False


def test_assigning_notifies_the_assignee_once_and_not_the_actor(c: Ctx) -> None:
    deacon = Actor(c.client, c.seed, c.org, "deacon")
    c.secretary.activate()
    h = c.secretary.h
    created = c.client.post(
        TASKS, json=c.body(assignee_membership_id=str(deacon.membership)), headers=h
    ).json()
    c.client.put(
        f"{TASKS}/{created['id']}",
        json=c.body(assignee_membership_id=str(deacon.membership), title="Otro"),
        headers=h,
    )
    mine = c.seed.rows(
        "SELECT type, entity_id FROM notifications WHERE recipient_membership_id = :m",
        m=deacon.membership,
    )
    assert mine == [("task_assigned", uuid.UUID(created["id"]))]
    own = c.client.post(
        TASKS, json=c.body(assignee_membership_id=str(c.secretary.membership)), headers=h
    )
    assert own.status_code == 201
    assert (
        c.seed.rows(
            "SELECT 1 FROM notifications WHERE recipient_membership_id = :m",
            m=c.secretary.membership,
        )
        == []
    )


def test_deacon_sees_and_updates_only_their_own_tasks(c: Ctx) -> None:
    deacon = Actor(c.client, c.seed, c.org, "deacon")
    c.secretary.activate()
    mine = c.create(title="Mía", assignee_membership_id=str(deacon.membership))
    other = c.create(title="Ajena")
    deacon.activate()
    h = deacon.h
    listed = c.client.get(TASKS).json()
    assert [t["title"] for t in listed["items"]] == ["Mía"] and listed["total"] == 1
    assert c.client.get(f"{TASKS}/{mine['id']}").status_code == 200
    assert c.client.get(f"{TASKS}/{other['id']}").status_code == 404  # no se revela que existe
    moved = c.client.post(f"{TASKS}/{mine['id']}/status", json={"status": "in_progress"}, headers=h)
    assert moved.status_code == 200
    assert (
        c.client.post(
            f"{TASKS}/{other['id']}/status", json={"status": "in_progress"}, headers=h
        ).status_code
        == 404
    )
    # No puede crear ni editar el contenido.
    assert c.client.post(TASKS, json=c.body(), headers=h).status_code == 403
    assert (
        c.client.put(f"{TASKS}/{mine['id']}", json=c.body(title="Cambiada"), headers=h).status_code
        == 403
    )
    board = c.client.get(f"{TASKS}/board").json()
    assert [t["title"] for col in board["columns"].values() for t in col] == ["Mía"]
    # Pidiendo el filtro de otra persona sigue sin ver nada ajeno.
    filtered = c.client.get(TASKS, params={"assignee_id": str(c.secretary.membership)}).json()
    assert filtered["items"] == []


@pytest.mark.parametrize("role", ["pastor", "treasurer", "viewer"])
def test_read_only_roles_cannot_change_tasks(client: TestClient, seed: Seeder, role: str) -> None:
    c = Ctx(client, seed)
    task = c.create()
    member = Actor(client, seed, c.org, role)
    assert client.get(TASKS).status_code == 200
    assert client.post(TASKS, json=c.body(), headers=member.h).status_code == 403
    assert client.put(f"{TASKS}/{task['id']}", json=c.body(), headers=member.h).status_code == 403
    assert (
        client.post(
            f"{TASKS}/{task['id']}/status", json={"status": "completed"}, headers=member.h
        ).status_code
        == 403
    )


def test_another_church_cannot_see_or_change_tasks(client: TestClient, seed: Seeder) -> None:
    a = Ctx(client, seed)
    task = a.create()
    b = Ctx(client, seed)
    assert client.get(TASKS).json()["items"] == []
    assert client.get(f"{TASKS}/{task['id']}").status_code == 404
    assert b.secretary.put(f"{TASKS}/{task['id']}", b.body()).status_code == 404
    assert (
        b.secretary.post(f"{TASKS}/{task['id']}/status", {"status": "completed"}).status_code == 404
    )


def test_task_changes_are_audited(c: Ctx) -> None:
    task = c.create()
    c.secretary.post(f"{TASKS}/{task['id']}/status", {"status": "completed"})
    rows = c.seed.rows(
        "SELECT action, metadata FROM audit_logs WHERE entity_id = :i ORDER BY created_at",
        i=uuid.UUID(task["id"]),
    )
    assert [r[0] for r in rows] == ["task.created", "task.status_changed"]
    assert rows[1][1] == {"from": "pending", "to": "completed"}
