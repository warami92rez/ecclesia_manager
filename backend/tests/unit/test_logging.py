import json
import logging

import pytest
from app.core.logging import configure_logging, get_logger


def test_json_logs_include_context_and_level(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", "json")
    get_logger("prueba").info("evento.demo", clave="valor")
    line = capsys.readouterr().out.strip().splitlines()[-1]
    data = json.loads(line)
    assert data["event"] == "evento.demo"
    assert data["clave"] == "valor"
    assert data["level"] == "info"
    assert "timestamp" in data


def test_stdlib_loggers_use_the_same_json_format(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", "json")
    logging.getLogger("sqlalchemy.engine").warning("desde stdlib")
    data = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert data["event"] == "desde stdlib"
    assert data["logger"] == "sqlalchemy.engine"


def test_uvicorn_access_logger_is_left_alone() -> None:
    access = logging.getLogger("uvicorn.access")
    access.propagate = False  # lo que hace uvicorn con --no-access-log
    configure_logging("INFO", "json")
    assert access.propagate is False
