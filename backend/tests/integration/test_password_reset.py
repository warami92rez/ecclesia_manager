"""Restablecimiento asistido por church_admin (D-01): enlace de un solo uso entregado fuera de banda."""

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from tests.support import ORIGIN, PASSWORD, Seeder, login, write_headers

pytestmark = pytest.mark.db

NEW_PASSWORD = "una contraseña totalmente nueva"


def _issue(client: TestClient, admin_me: dict[str, object], target_id: object) -> Response:
    return client.post(f"/api/v1/users/{target_id}/password-reset", headers=write_headers(admin_me))


def _reset(client: TestClient, token: str, password: str = NEW_PASSWORD) -> Response:
    return client.post(
        "/api/v1/auth/password/reset",
        json={"token": token, "new_password": password},
        headers={"Origin": ORIGIN},
    )


def test_admin_issues_link_and_user_resets_password(client: TestClient, seed: Seeder) -> None:
    org = seed.org()
    admin = seed.member(org, "church_admin")
    target = seed.member(org, "secretary")
    victim_session = TestClient(client.app)
    login(victim_session, target)

    admin_me = login(client, admin)
    issued = _issue(client, admin_me, target.id)
    assert issued.status_code == 200
    body = issued.json()
    assert body["reset_path"] == f"/restablecer-contrasena?token={body['token']}"
    assert len(body["token"]) >= 43

    anonymous = TestClient(client.app)
    assert _reset(anonymous, body["token"]).status_code == 204

    # Sesiones previas del usuario revocadas; la contraseña anterior ya no sirve; la nueva sí.
    assert victim_session.get("/api/v1/auth/me").status_code == 401
    old = anonymous.post(
        "/api/v1/auth/login",
        json={"email": target.email, "password": PASSWORD},
        headers={"Origin": ORIGIN},
    )
    assert old.status_code == 401
    new = anonymous.post(
        "/api/v1/auth/login",
        json={"email": target.email, "password": NEW_PASSWORD},
        headers={"Origin": ORIGIN},
    )
    assert new.status_code == 200


def test_token_is_single_use_and_only_its_hash_is_stored(client: TestClient, seed: Seeder) -> None:
    org = seed.org()
    admin, target = seed.member(org, "church_admin"), seed.member(org)
    token = _issue(client, login(client, admin), target.id).json()["token"]
    stored = str(
        seed.scalar("SELECT string_agg(encode(token_hash, 'hex'), ',') FROM password_reset_tokens")
    )
    assert token not in stored

    anonymous = TestClient(client.app)
    assert _reset(anonymous, token).status_code == 204
    again = _reset(anonymous, token, "otra contraseña distinta 99")
    assert again.status_code == 400
    assert again.json()["code"] == "invalid_reset_token"


def test_expired_and_unknown_tokens_are_rejected_with_same_error(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    admin, target = seed.member(org, "church_admin"), seed.member(org)
    token = _issue(client, login(client, admin), target.id).json()["token"]
    seed.execute(
        "UPDATE password_reset_tokens SET expires_at = now() - interval '1 minute' WHERE user_id = :u",
        u=target.id,
    )
    expired = _reset(client, token)
    unknown = _reset(client, "z" * 43)
    assert expired.status_code == unknown.status_code == 400
    assert expired.json()["code"] == unknown.json()["code"] == "invalid_reset_token"


def test_weak_password_does_not_consume_the_link(client: TestClient, seed: Seeder) -> None:
    org = seed.org()
    admin, target = seed.member(org, "church_admin"), seed.member(org)
    token = _issue(client, login(client, admin), target.id).json()["token"]
    weak = _reset(client, token, "corta")
    assert weak.status_code == 422
    assert _reset(client, token).status_code == 204


def test_new_link_invalidates_previous_unused_link(client: TestClient, seed: Seeder) -> None:
    org = seed.org()
    admin, target = seed.member(org, "church_admin"), seed.member(org)
    me = login(client, admin)
    first = _issue(client, me, target.id).json()["token"]
    second = _issue(client, me, target.id).json()["token"]
    assert _reset(client, first).status_code == 400
    assert _reset(client, second).status_code == 204


@pytest.mark.parametrize("role", ["secretary", "pastor", "treasurer", "deacon", "viewer"])
def test_only_church_admin_can_issue_links(client: TestClient, seed: Seeder, role: str) -> None:
    org = seed.org()
    actor, target = seed.member(org, role), seed.member(org)
    r = _issue(client, login(client, actor), target.id)
    assert r.status_code == 403
    assert (
        seed.scalar("SELECT count(*) FROM password_reset_tokens WHERE user_id = :u", u=target.id)
        == 0
    )


def test_admin_cannot_issue_link_for_user_of_another_church(
    client: TestClient, seed: Seeder
) -> None:
    admin = seed.member(seed.org(), "church_admin")
    foreign = seed.member(seed.org(), "church_admin")
    r = _issue(client, login(client, admin), foreign.id)
    assert r.status_code == 404  # mismo error que un usuario inexistente
    missing = _issue(client, login(client, admin), "00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404
    assert (
        seed.scalar("SELECT count(*) FROM password_reset_tokens WHERE user_id = :u", u=foreign.id)
        == 0
    )


def test_issuing_and_completing_reset_are_audited_without_secrets(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    admin, target = seed.member(org, "church_admin"), seed.member(org)
    token = _issue(client, login(client, admin), target.id).json()["token"]
    _reset(TestClient(client.app), token)
    actions = {
        row[0]
        for row in seed.rows("SELECT action FROM audit_logs WHERE organization_id = :o", o=org.id)
    }
    assert {"user.password_reset_issued", "auth.password_reset_completed"} <= actions
    dump = str(
        seed.scalar(
            "SELECT string_agg(metadata::text, ' ') FROM audit_logs WHERE organization_id = :o",
            o=org.id,
        )
    )
    assert token not in dump and NEW_PASSWORD not in dump
