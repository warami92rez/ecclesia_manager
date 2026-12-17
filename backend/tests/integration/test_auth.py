"""Flujo de autenticación contra PostgreSQL real, con el rol sin privilegios (ipuc_app)."""

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from httpx2 import Response

from tests.support import ORIGIN, PASSWORD, Seeder, login, write_headers

pytestmark = pytest.mark.db


def _post_login(
    client: TestClient, email: str, password: str, *, ip: str | None = None
) -> Response:
    headers = {"Origin": ORIGIN}
    if ip:
        headers["X-Forwarded-For"] = ip
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}, headers=headers
    )


# ------------------------------------------------------------------ login y sesión
def test_login_returns_session_org_role_and_permissions(client: TestClient, seed: Seeder) -> None:
    org = seed.org("IPUC Barrios Unidos")
    user = seed.member(org, "secretary")
    me = login(client, user)
    assert me["user"]["email"] == user.email  # type: ignore[index]
    assert me["organization"]["name"] == "IPUC Barrios Unidos"  # type: ignore[index]
    assert me["role"] == "secretary"
    assert "pastoral:write" in me["permissions"]  # type: ignore[operator]
    assert "users:manage" not in me["permissions"]  # type: ignore[operator]
    assert me["csrf_token"]
    # /me devuelve lo mismo con la cookie
    again = client.get("/api/v1/auth/me").json()
    assert again["user"]["id"] == me["user"]["id"]  # type: ignore[index]
    assert again["csrf_token"] == me["csrf_token"]


def test_session_cookie_is_httponly_samesite_lax_and_secure(
    seed: Seeder, settings: Settings
) -> None:
    secure_settings = settings.model_copy(update={"cookie_secure": True})
    user = seed.member(seed.org())
    with TestClient(create_app(secure_settings), base_url="https://testserver") as client:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": PASSWORD},
            headers={"Origin": "https://testserver"},
        )
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("__Host-ipuc_session=")
    for flag in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert flag.lower() in cookie.lower()
    assert "domain" not in cookie.lower()
    assert response.headers["cache-control"] == "no-store"
    # El token jamás viaja en el cuerpo
    assert "ipuc_session" not in response.text


def test_wrong_password_and_unknown_email_are_indistinguishable(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.member(seed.org())
    wrong = _post_login(client, user.email, "contraseña incorrecta")
    unknown = _post_login(client, "nadie@ejemplo.org", "contraseña incorrecta")
    assert wrong.status_code == unknown.status_code == 401
    strip = {"request_id", "instance"}
    assert {k: v for k, v in wrong.json().items() if k not in strip} == {
        k: v for k, v in unknown.json().items() if k not in strip
    }


def test_disabled_user_cannot_login(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org(), status="disabled")
    assert _post_login(client, user.email, PASSWORD).status_code == 401


def test_login_email_is_case_insensitive(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org())
    assert _post_login(client, user.email.upper(), PASSWORD).status_code == 200


def test_login_lockout_after_repeated_failures_blocks_even_correct_password(
    client: TestClient, seed: Seeder, settings: Settings
) -> None:
    user = seed.member(seed.org())
    for _ in range(settings.login_max_failures):
        assert _post_login(client, user.email, "mala contraseña 123").status_code == 401
    blocked = _post_login(client, user.email, PASSWORD)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    assert blocked.json()["code"] == "too_many_attempts"


def test_lockout_also_applies_to_unknown_emails_so_it_reveals_nothing(
    client: TestClient, settings: Settings
) -> None:
    for _ in range(settings.login_max_failures):
        _post_login(client, "fantasma@ejemplo.org", "mala contraseña 123")
    assert _post_login(client, "fantasma@ejemplo.org", "mala contraseña 123").status_code == 429


def test_successful_login_resets_failure_counter(
    client: TestClient, seed: Seeder, settings: Settings
) -> None:
    user = seed.member(seed.org())
    for _ in range(settings.login_max_failures - 1):
        _post_login(client, user.email, "mala contraseña 123")
    assert _post_login(client, user.email, PASSWORD).status_code == 200
    for _ in range(settings.login_max_failures - 1):
        assert _post_login(client, user.email, "mala contraseña 123").status_code == 401
    assert _post_login(client, user.email, PASSWORD).status_code == 200


def test_ip_lockout_across_different_emails(
    client: TestClient, seed: Seeder, settings: Settings
) -> None:
    user = seed.member(seed.org())
    for i in range(settings.login_ip_max_failures):
        _post_login(client, f"x{i}@ejemplo.org", "mala contraseña 123", ip="203.0.113.77")
    blocked = _post_login(client, user.email, PASSWORD, ip="203.0.113.77")
    assert blocked.status_code == 429
    # Otra IP no está bloqueada
    assert _post_login(client, user.email, PASSWORD, ip="203.0.113.78").status_code == 200


def test_logout_revokes_session_and_clears_cookie(client: TestClient, seed: Seeder) -> None:
    me = login(client, seed.member(seed.org()))
    response = client.post("/api/v1/auth/logout", headers=write_headers(me))
    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_revoked_cookie_stays_dead_even_if_replayed(client: TestClient, seed: Seeder) -> None:
    me = login(client, seed.member(seed.org()))
    stolen = dict(client.cookies)
    client.post("/api/v1/auth/logout", headers=write_headers(me))
    client.cookies.clear()
    client.cookies.update(stolen)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_without_cookie_is_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


def test_forged_cookie_is_401(client: TestClient) -> None:
    client.cookies.set("ipuc_session", "a" * 43)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_idle_and_absolute_expiry(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org())
    login(client, user)
    seed.execute(
        "UPDATE user_sessions SET last_seen_at = now() - interval '13 hours' WHERE user_id = :u",
        u=user.id,
    )
    assert client.get("/api/v1/auth/me").status_code == 401

    login(client, user)
    seed.execute(
        "UPDATE user_sessions SET expires_at = now() - interval '1 second' WHERE user_id = :u",
        u=user.id,
    )
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_regenerates_token_and_stores_only_hash(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org())
    login(client, user)
    first = client.cookies.get("ipuc_session")
    client.cookies.clear()
    login(client, user)
    second = client.cookies.get("ipuc_session")
    assert first and second and first != second
    assert seed.scalar("SELECT count(*) FROM user_sessions WHERE user_id = :u", u=user.id) == 2
    stored = seed.scalar("SELECT encode(token_hash, 'escape') FROM user_sessions LIMIT 1")
    assert first not in str(stored)


def test_disabling_user_kills_existing_sessions(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org())
    login(client, user)
    seed.execute("UPDATE users SET status = 'disabled' WHERE id = :u", u=user.id)
    assert client.get("/api/v1/auth/me").status_code == 401


# ------------------------------------------------------------------ CSRF / Origin
def test_state_changing_request_without_origin_is_rejected(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.member(seed.org())
    response = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_origin_missing"


def test_foreign_origin_is_rejected_on_login_and_authenticated_routes(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.member(seed.org())
    evil = {"Origin": "https://evil.example"}
    r = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}, headers=evil
    )
    assert r.status_code == 403
    assert r.json()["code"] == "csrf_origin_mismatch"

    me = login(client, user)
    r = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "https://evil.example", "X-CSRF-Token": str(me["csrf_token"])},
    )
    assert r.status_code == 403
    assert client.get("/api/v1/auth/me").status_code == 200  # la sesión sigue viva


def test_origin_is_checked_against_x_forwarded_host(client: TestClient, seed: Seeder) -> None:
    """Detrás del proxy de Next.js, Host es el interno; el sitio público llega en X-Forwarded-Host."""
    user = seed.member(seed.org())
    body = {"email": user.email, "password": PASSWORD}
    ok = client.post(
        "/api/v1/auth/login",
        json=body,
        headers={"Origin": "https://iglesia.example", "X-Forwarded-Host": "iglesia.example"},
    )
    assert ok.status_code == 200
    bad = client.post(
        "/api/v1/auth/login",
        json=body,
        headers={"Origin": "https://evil.example", "X-Forwarded-Host": "iglesia.example"},
    )
    assert bad.status_code == 403


def test_missing_or_wrong_csrf_token_is_rejected(client: TestClient, seed: Seeder) -> None:
    me = login(client, seed.member(seed.org()))
    for headers in (
        {"Origin": ORIGIN},
        {"Origin": ORIGIN, "X-CSRF-Token": "x" * 64},
        {"Origin": ORIGIN, "X-CSRF-Token": ""},
    ):
        r = client.post("/api/v1/auth/sessions/revoke-others", headers=headers)
        assert r.status_code == 403, headers
        assert r.json()["code"] == "csrf_token_invalid"
    ok = client.post("/api/v1/auth/sessions/revoke-others", headers=write_headers(me))
    assert ok.status_code == 200


def test_csrf_token_of_another_session_is_not_valid(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org())
    me_a = login(client, user)
    client.cookies.clear()
    login(client, user)  # segunda sesión
    r = client.post("/api/v1/auth/sessions/revoke-others", headers=write_headers(me_a))
    assert r.status_code == 403


# ------------------------------------------------------------------ varias iglesias
def test_multi_org_user_must_select_an_organization(client: TestClient, seed: Seeder) -> None:
    org_a, org_b = seed.org("Iglesia A"), seed.org("Iglesia B")
    user = seed.user()
    seed.membership(org_a, user, "secretary")
    mid_b = seed.membership(org_b, user, "viewer")

    me = login(client, user)
    assert me["organization"] is None
    assert me["permissions"] == []
    assert len(me["memberships"]) == 2  # type: ignore[arg-type]

    # Sin iglesia activa: 403 organization_required en rutas de negocio
    r = client.post(f"/api/v1/users/{user.id}/password-reset", headers=write_headers(me))
    assert r.status_code == 403
    assert r.json()["code"] == "organization_required"

    switched = client.post(
        "/api/v1/auth/organization", json={"membership_id": str(mid_b)}, headers=write_headers(me)
    )
    assert switched.status_code == 200
    assert switched.json()["organization"]["name"] == "Iglesia B"
    assert switched.json()["role"] == "viewer"
    assert "finance:read" not in switched.json()["permissions"]


def test_cannot_select_someone_elses_membership(client: TestClient, seed: Seeder) -> None:
    org = seed.org()
    me_user = seed.member(org, "secretary")
    other_membership = seed.membership(seed.org(), seed.user(), "church_admin")
    me = login(client, me_user)
    r = client.post(
        "/api/v1/auth/organization",
        json={"membership_id": str(other_membership)},
        headers=write_headers(me),
    )
    assert r.status_code == 403
    assert client.get("/api/v1/auth/me").json()["organization"]["id"] == str(org.id)


def test_revoked_membership_or_suspended_org_removes_active_organization(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    user = seed.member(org, "church_admin")
    login(client, user)
    assert client.get("/api/v1/auth/me").json()["organization"] is not None

    seed.execute("UPDATE organizations SET status = 'suspended' WHERE id = :o", o=org.id)
    me = client.get("/api/v1/auth/me").json()
    assert me["organization"] is None
    assert me["permissions"] == []

    seed.execute("UPDATE organizations SET status = 'active' WHERE id = :o", o=org.id)
    seed.execute("UPDATE memberships SET status = 'revoked' WHERE user_id = :u", u=user.id)
    assert client.get("/api/v1/auth/me").json()["organization"] is None


# ------------------------------------------------------------------ sesiones
def test_session_list_is_capped_and_keeps_the_current_session(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.member(seed.org())
    for _ in range(54):  # muchos inicios de sesión previos, todos vigentes
        login(TestClient(client.app), user)
    login(client, user)
    sessions = client.get("/api/v1/auth/sessions").json()
    assert len(sessions) == 50
    assert sum(s["current"] for s in sessions) == 1


def test_list_and_revoke_own_sessions_only(client: TestClient, seed: Seeder) -> None:
    org = seed.org()
    mine, other = seed.member(org), seed.member(org)
    me = login(client, mine)
    other_client = TestClient(client.app)
    login(other_client, other)

    sessions = client.get("/api/v1/auth/sessions").json()
    assert len(sessions) == 1 and sessions[0]["current"] is True
    other_session_id = other_client.get("/api/v1/auth/sessions").json()[0]["id"]

    r = client.delete(f"/api/v1/auth/sessions/{other_session_id}", headers=write_headers(me))
    assert r.status_code == 404  # RLS: no puede ni ver sesiones ajenas
    assert other_client.get("/api/v1/auth/me").status_code == 200


def test_revoke_other_sessions_keeps_current(client: TestClient, seed: Seeder) -> None:
    user = seed.member(seed.org())
    second = TestClient(client.app)
    login(second, user)
    me = login(client, user)
    assert client.post("/api/v1/auth/sessions/revoke-others", headers=write_headers(me)).json() == {
        "revoked": 1
    }
    assert second.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 200


# ------------------------------------------------------------------ contraseñas
def test_change_password_requires_current_and_enforces_policy(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.member(seed.org())
    me = login(client, user)
    h = write_headers(me)
    url = "/api/v1/auth/password/change"
    wrong = client.post(
        url,
        json={"current_password": "no es esa", "new_password": "una nueva contraseña larga"},
        headers=h,
    )
    assert wrong.status_code == 400 and wrong.json()["code"] == "wrong_current_password"
    weak = client.post(url, json={"current_password": PASSWORD, "new_password": "corta"}, headers=h)
    assert weak.status_code == 422 and weak.json()["code"] == "weak_password"


def test_change_password_revokes_other_sessions_and_old_password(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.member(seed.org())
    other = TestClient(client.app)
    login(other, user)
    me = login(client, user)
    r = client.post(
        "/api/v1/auth/password/change",
        json={"current_password": PASSWORD, "new_password": "una contraseña nueva y larga"},
        headers=write_headers(me),
    )
    assert r.status_code == 204
    assert other.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 200
    assert _post_login(client, user.email, PASSWORD).status_code == 401
    assert _post_login(client, user.email, "una contraseña nueva y larga").status_code == 200


def test_login_transparently_rehashes_outdated_hashes(
    client: TestClient, seed: Seeder, database: object
) -> None:
    user = seed.member(seed.org())
    # Hash con parámetros más débiles que los de la configuración de la prueba (t=1, m=8192)
    from argon2 import PasswordHasher  # noqa: PLC0415

    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
    seed.execute("UPDATE users SET password_hash = :h WHERE id = :u", h=weak, u=user.id)
    assert _post_login(client, user.email, PASSWORD).status_code == 200
    new_hash = str(seed.scalar("SELECT password_hash FROM users WHERE id = :u", u=user.id))
    assert new_hash != weak and "m=8192" in new_hash
