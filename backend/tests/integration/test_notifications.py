"""Bandeja de notificaciones: solo las propias, marcar como leídas y privacidad de los avisos pastorales."""

import uuid

import pytest
from fastapi.testclient import TestClient

from tests.support import SeededOrg, Seeder, login, write_headers

pytestmark = pytest.mark.db

URL = "/api/v1/notifications"


def add(
    seed: Seeder,
    org: SeededOrg,
    membership: uuid.UUID,
    title: str,
    type_: str = "event_reminder",
    *,
    read: bool = False,
) -> uuid.UUID:
    notification_id = uuid.uuid4()
    seed.execute(
        "INSERT INTO notifications (id, organization_id, recipient_membership_id, type, title, dedupe_key, read_at) "
        "VALUES (:i, :o, :m, :t, :title, :k, CASE WHEN :r THEN now() END)",
        i=notification_id, o=org.id, m=membership, t=type_, title=title, k=str(notification_id), r=read,
    )  # fmt: skip
    return notification_id


def membership_of(seed: Seeder, org: SeededOrg, user_id: uuid.UUID) -> uuid.UUID:
    return uuid.UUID(
        str(
            seed.scalar(
                "SELECT id FROM memberships WHERE user_id = :u AND organization_id = :o",
                u=user_id,
                o=org.id,
            )
        )
    )


@pytest.fixture
def setup(client: TestClient, seed: Seeder) -> tuple[SeededOrg, uuid.UUID, dict[str, str]]:
    org = seed.org()
    user = seed.member(org, "secretary")
    me = login(client, user)
    return org, membership_of(seed, org, user.id), write_headers(me)


def test_lists_only_my_notifications_newest_first_with_unread_count(
    client: TestClient, seed: Seeder, setup: tuple[SeededOrg, uuid.UUID, dict[str, str]]
) -> None:
    org, me, _ = setup
    other = membership_of(seed, org, seed.member(org, "deacon").id)
    add(seed, org, me, "Primera")
    add(seed, org, me, "Segunda")
    add(seed, org, me, "Leída", read=True)
    add(seed, org, other, "De otra persona")
    body = client.get(URL).json()
    assert [n["title"] for n in body["items"]] == ["Leída", "Segunda", "Primera"]
    assert body["unread_count"] == 2
    assert [n["read"] for n in body["items"]] == [True, False, False]
    assert [
        n["title"] for n in client.get(URL, params={"unread_only": "true"}).json()["items"]
    ] == ["Segunda", "Primera"]


def test_mark_one_and_mark_all_as_read(
    client: TestClient, seed: Seeder, setup: tuple[SeededOrg, uuid.UUID, dict[str, str]]
) -> None:
    org, me, headers = setup
    first, _second = add(seed, org, me, "A"), add(seed, org, me, "B")
    assert client.post(f"{URL}/{first}/read", headers=headers).status_code == 204
    assert client.post(f"{URL}/{first}/read", headers=headers).status_code == 204  # idempotente
    assert client.get(URL).json()["unread_count"] == 1
    assert client.post(f"{URL}/read-all", headers=headers).json() == {"marked": 1}
    assert client.get(URL).json()["unread_count"] == 0


def test_cannot_touch_someone_elses_notification(
    client: TestClient, seed: Seeder, setup: tuple[SeededOrg, uuid.UUID, dict[str, str]]
) -> None:
    org, _me, headers = setup
    other_member = membership_of(seed, org, seed.member(org, "deacon").id)
    foreign_org = seed.org()
    foreign = add(
        seed,
        foreign_org,
        membership_of(seed, foreign_org, seed.member(foreign_org, "secretary").id),
        "Ajena",
    )
    theirs = add(seed, org, other_member, "Suya")
    for notification_id in (theirs, foreign, uuid.uuid4()):
        assert client.post(f"{URL}/{notification_id}/read", headers=headers).status_code == 404
    assert seed.scalar("SELECT read_at FROM notifications WHERE id = :i", i=theirs) is None
    client.post(f"{URL}/read-all", headers=headers)
    assert seed.scalar("SELECT read_at FROM notifications WHERE id = :i", i=theirs) is None


def test_pastoral_notices_are_hidden_from_people_who_lost_the_permission(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    user = seed.member(org, "secretary")
    me = membership_of(seed, org, user.id)
    add(seed, org, me, "Fecha especial mañana", "special_date_reminder")
    add(seed, org, me, "Culto", "event_reminder")
    login(client, user)
    assert client.get(URL).json()["unread_count"] == 2
    seed.execute(
        "UPDATE memberships SET role = 'viewer' WHERE id = :m", m=me
    )  # pierde pastoral:read
    client.cookies.clear()
    headers = write_headers(login(client, user))
    body = client.get(URL).json()
    assert [n["title"] for n in body["items"]] == ["Culto"] and body["unread_count"] == 1
    assert client.post(f"{URL}/read-all", headers=headers).json() == {"marked": 1}
    assert seed.rows(
        "SELECT type FROM notifications WHERE recipient_membership_id = :m AND read_at IS NULL",
        m=me,
    ) == [("special_date_reminder",)]


def test_notifications_require_a_session(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
