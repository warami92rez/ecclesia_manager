import threading

import pytest
from app.core.config import Settings
from app.core.db import UnsafeDatabaseRoleError
from app.workers.main import run_worker

from tests.dbtools import TestDatabase

pytestmark = pytest.mark.db


def test_worker_runs_ticks_and_stops(database: TestDatabase) -> None:
    settings = Settings(
        environment="test",
        log_format="console",
        database_url=database.worker_url,
        worker_poll_interval_seconds=0.01,
    )
    assert run_worker(settings, threading.Event(), max_ticks=3) == 0


def test_a_single_pass_reports_failing_jobs(
    database: TestDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(environment="test", log_format="console", database_url=database.worker_url)

    def broken(_engine: object) -> None:
        raise RuntimeError("falla simulada")

    monkeypatch.setattr("app.workers.main.build_jobs", lambda _settings: [broken])
    assert run_worker(settings, threading.Event(), max_ticks=1) == 1


def test_worker_stops_when_event_is_set(database: TestDatabase) -> None:
    settings = Settings(
        environment="test",
        log_format="console",
        database_url=database.worker_url,
        worker_poll_interval_seconds=30,
    )
    stop = threading.Event()
    thread = threading.Thread(target=run_worker, args=(settings, stop))
    thread.start()
    stop.set()
    thread.join(timeout=5)
    assert not thread.is_alive()


def test_worker_refuses_to_start_with_superuser(database: TestDatabase) -> None:
    settings = Settings(
        environment="test", log_format="console", database_url=database.admin_sqlalchemy_url
    )
    with pytest.raises(UnsafeDatabaseRoleError):
        run_worker(settings, threading.Event(), max_ticks=1)
