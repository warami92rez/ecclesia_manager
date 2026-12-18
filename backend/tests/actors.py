"""Una persona autenticada de una iglesia de prueba, con atajos para peticiones con efectos."""

import uuid
from typing import Any

from fastapi.testclient import TestClient

from tests.support import SeededOrg, Seeder, login, write_headers


class Actor:
    """Quien actúa en una iglesia con un rol; ``activate`` vuelve a iniciar su sesión."""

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

    def get(self, url: str, **params: Any) -> Any:
        return self.client.get(url, params=params or None)
