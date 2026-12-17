import pytest
from app.core.config import Settings, normalize_database_url
from pydantic import ValidationError


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("postgres://u:p@h:5432/d", "postgresql+psycopg://u:p@h:5432/d"),
        ("postgresql://u:p@h/d", "postgresql+psycopg://u:p@h/d"),
        ("postgresql+psycopg://u:p@h/d", "postgresql+psycopg://u:p@h/d"),
    ],
)
def test_normalize_database_url(raw: str, expected: str) -> None:
    assert normalize_database_url(raw) == expected


def test_settings_require_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_normalize_both_urls() -> None:
    settings = Settings(database_url="postgres://a:b@h/d", database_url_owner="postgres://c:d@h/d")
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.database_url_owner is not None
    assert settings.database_url_owner.startswith("postgresql+psycopg://")


def test_settings_require_strong_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://a:b@h/d")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://a:b@h/d", secret_key="corta")
