"""Primitivas de seguridad: Argon2id, tokens opacos, HMAC de identificadores y política de contraseñas.

Ningún valor de este módulo se registra en logs. Ver ADR-0005 y ADR-0006.
"""

import hashlib
import hmac
import secrets
import threading

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128  # evita usar el hashing como vector de DoS con entradas enormes

# Lista corta de contraseñas triviales (ADR-0006). No pretende ser exhaustiva.
_COMMON_PASSWORDS = frozenset(
    {
        "password1234",
        "contrasena123",
        "contraseña123",
        "123456789012",
        "qwertyuiop12",
        "iglesia12345",
        "ipucbarrios1",
        "administrador",
        "bienvenido123",
        "abcdefghijkl",
        "111111111111",
        "000000000000",
    }
)


class PasswordPolicyError(ValueError):
    """La contraseña no cumple la política; el mensaje es apto para mostrar al usuario."""


def validate_password_policy(password: str, *, email: str | None = None) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"La contraseña no puede superar {MAX_PASSWORD_LENGTH} caracteres."
        )
    lowered = password.lower()
    if lowered in _COMMON_PASSWORDS or len(set(lowered)) < 4:
        raise PasswordPolicyError("La contraseña es demasiado común o predecible.")
    if email is not None and (lowered == email.lower() or lowered == email.lower().split("@")[0]):
        raise PasswordPolicyError("La contraseña no puede ser igual al correo.")


class PasswordService:
    """Hash y verificación Argon2id con rehash transparente y concurrencia acotada.

    Argon2id consume memoria (``argon2_memory_kib`` por cálculo): se limita cuántos hashes corren a la vez
    para que ráfagas de login no agoten la memoria del contenedor.
    """

    def __init__(self, settings: Settings) -> None:
        self._hasher = PasswordHasher(
            time_cost=settings.argon2_time_cost,
            memory_cost=settings.argon2_memory_kib,
            parallelism=settings.argon2_parallelism,
        )
        self._slots = threading.BoundedSemaphore(settings.argon2_max_concurrent)
        # Hash de una contraseña aleatoria: se verifica cuando el usuario no existe para igualar tiempos.
        self._dummy_hash = self._hasher.hash(secrets.token_urlsafe(24))

    def hash(self, password: str) -> str:
        with self._slots:
            return self._hasher.hash(password)

    def verify(self, stored_hash: str, password: str) -> bool:
        with self._slots:
            try:
                return self._hasher.verify(stored_hash, password)
            except (VerificationError, InvalidHashError):
                return False

    def verify_dummy(self, password: str) -> None:
        """Gasta el mismo tiempo que una verificación real (usuario inexistente o deshabilitado)."""
        self.verify(self._dummy_hash, password)

    def needs_rehash(self, stored_hash: str) -> bool:
        try:
            return self._hasher.check_needs_rehash(stored_hash)
        except InvalidHashError:
            return True


def new_token() -> str:
    """Token opaco de 256 bits, apto para cookie y URL."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    """Solo se almacena el SHA-256 del token (32 bytes); el token vive únicamente en el cliente."""
    return hashlib.sha256(token.encode("ascii", errors="ignore")).digest()


def csrf_token_for(session_token: str, secret_key: str) -> str:
    """Token CSRF derivado de la sesión con HMAC: no se almacena y no es calculable sin la clave del servidor."""
    return hmac.new(
        secret_key.encode(),
        b"csrf:" + session_token.encode("ascii", errors="ignore"),
        hashlib.sha256,
    ).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def identifier_hash(identifier: str, secret_key: str) -> bytes:
    """HMAC del correo usado en ``login_attempts``: la tabla no permite recuperar correos por diccionario."""
    return hmac.new(
        secret_key.encode(), identifier.strip().lower().encode(), hashlib.sha256
    ).digest()
