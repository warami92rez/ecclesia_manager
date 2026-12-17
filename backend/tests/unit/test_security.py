import pytest
from app.core.config import Settings
from app.core.security import (
    PasswordPolicyError,
    PasswordService,
    constant_time_equals,
    csrf_token_for,
    hash_token,
    identifier_hash,
    new_token,
    validate_password_policy,
)

KEY = "k" * 40


@pytest.fixture(scope="module")
def passwords() -> PasswordService:
    settings = Settings(
        database_url="postgresql://a:b@h/d", argon2_time_cost=1, argon2_memory_kib=8192
    )
    return PasswordService(settings)


def test_hash_is_argon2id_and_verifies(passwords: PasswordService) -> None:
    hashed = passwords.hash("una contraseña larga")
    assert hashed.startswith("$argon2id$")
    assert passwords.verify(hashed, "una contraseña larga")
    assert not passwords.verify(hashed, "otra distinta")


def test_hashes_are_salted(passwords: PasswordService) -> None:
    assert passwords.hash("misma contraseña 1") != passwords.hash("misma contraseña 1")


def test_verify_never_raises_on_garbage_hash(passwords: PasswordService) -> None:
    assert not passwords.verify("no-es-un-hash", "x")
    assert not passwords.verify("", "x")


def test_rehash_detected_when_parameters_change(passwords: PasswordService) -> None:
    weaker = Settings(
        database_url="postgresql://a:b@h/d", argon2_time_cost=1, argon2_memory_kib=8192
    )
    stronger = Settings(
        database_url="postgresql://a:b@h/d", argon2_time_cost=2, argon2_memory_kib=16384
    )
    old_hash = PasswordService(weaker).hash("contraseña antigua 1")
    assert PasswordService(stronger).needs_rehash(old_hash)
    assert not passwords.needs_rehash(old_hash)
    assert passwords.needs_rehash("basura")


@pytest.mark.parametrize(
    ("password", "email", "fragment"),
    [
        ("corta", None, "al menos 12"),
        ("x" * 129, None, "no puede superar"),
        ("contraseña123", None, "común"),
        ("aaaaaaaaaaaaa", None, "común"),
        ("secretaria@ejemplo.org", "secretaria@ejemplo.org", "igual al correo"),
    ],
)
def test_password_policy_rejects(password: str, email: str | None, fragment: str) -> None:
    with pytest.raises(PasswordPolicyError, match=fragment):
        validate_password_policy(password, email=email)


def test_password_policy_accepts_long_passphrase_without_composition_rules() -> None:
    validate_password_policy("mi iglesia queda en santa rosa", email="a@b.co")


def test_tokens_are_random_and_hash_is_sha256() -> None:
    a, b = new_token(), new_token()
    assert a != b
    assert len(a) >= 43  # 256 bits en base64url
    assert len(hash_token(a)) == 32
    assert hash_token(a) == hash_token(a)
    assert hash_token(a) != hash_token(b)


def test_csrf_token_depends_on_session_and_server_key() -> None:
    assert csrf_token_for("sesion-1", KEY) == csrf_token_for("sesion-1", KEY)
    assert csrf_token_for("sesion-1", KEY) != csrf_token_for("sesion-2", KEY)
    assert csrf_token_for("sesion-1", KEY) != csrf_token_for("sesion-1", "z" * 40)
    assert constant_time_equals("abc", "abc")
    assert not constant_time_equals("abc", "abd")


def test_identifier_hash_is_case_insensitive_and_keyed() -> None:
    assert identifier_hash("Ana@Ejemplo.org ", KEY) == identifier_hash("ana@ejemplo.org", KEY)
    assert identifier_hash("ana@ejemplo.org", KEY) != identifier_hash("ana@ejemplo.org", "z" * 40)
    assert b"ana" not in identifier_hash("ana@ejemplo.org", KEY)
