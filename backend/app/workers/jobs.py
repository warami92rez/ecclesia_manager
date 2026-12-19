"""Trabajos periódicos del worker. Cada uno es idempotente: puede ejecutarse N veces con el mismo resultado."""

import datetime as dt
import uuid
from collections.abc import Callable

from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.logging import get_logger
from app.core.tenancy import apply_tenant_context
from app.services.bills import BillService
from app.services.payments import local_today
from app.services.reminders import GenerationResult, ReminderService

log = get_logger(__name__)


def _active_organizations(engine: Engine, only: uuid.UUID | None) -> list[uuid.UUID]:
    with engine.connect() as connection:
        organization_ids = [
            row[0] for row in connection.execute(text("SELECT id FROM list_active_organizations()"))
        ]
        connection.rollback()
    return [o for o in organization_ids if only is None or o == only]


def generate_reminders_at(
    engine: Engine, now: dt.datetime, *, only: uuid.UUID | None = None
) -> dict[uuid.UUID, GenerationResult]:
    """Genera los avisos pendientes de cada iglesia activa (o solo de ``only``). Devuelve lo creado por iglesia.

    Cada iglesia se procesa en su propia transacción con su contexto de tenant (RLS): un fallo en una no afecta a
    las demás ni deja avisos a medias.
    """
    results: dict[uuid.UUID, GenerationResult] = {}
    for organization_id in _active_organizations(engine, only):
        try:
            with Session(engine) as session:
                apply_tenant_context(session, organization_id=organization_id, user_id=None)
                result = ReminderService(session).generate(organization_id, now)
                session.commit()
        except Exception:  # una iglesia con error no detiene a las demás
            log.exception("worker.reminders_failed", organization_id=str(organization_id))
            continue
        results[organization_id] = result
        if result.total:
            log.info(
                "worker.reminders_created",
                organization_id=str(organization_id),
                events=result.event_reminders,
                special_dates=result.special_date_reminders,
                task_due=result.task_due_alerts,
                obligation_due=result.obligation_due_alerts,
                bill_due=result.bill_due_alerts,
            )
    return results


def generate_bills_at(
    engine: Engine,
    now: dt.datetime,
    *,
    horizon_days: int,
    only: uuid.UUID | None = None,
) -> dict[uuid.UUID, int]:
    """Genera las facturas de los periodos próximos de las series recurrentes activas (S-02). Idempotente."""
    results: dict[uuid.UUID, int] = {}
    for organization_id in _active_organizations(engine, only):
        try:
            with Session(engine) as session:
                apply_tenant_context(session, organization_id=organization_id, user_id=None)
                today = local_today(session, organization_id, now)
                created = BillService(session).generate(organization_id, today, horizon_days)
                session.commit()
        except Exception:
            log.exception("worker.bills_failed", organization_id=str(organization_id))
            continue
        results[organization_id] = created
        if created:
            log.info("worker.bills_created", organization_id=str(organization_id), created=created)
    return results


def purge_auth_data_at(engine: Engine, *, retention_days: int) -> int:
    """Borra sesiones vencidas o revocadas, enlaces de restablecimiento vencidos e intentos de ingreso antiguos
    (W-07). Usa la función de base de datos (``purge_auth_data``); no toca datos de negocio. Idempotente."""
    with Session(engine) as session:
        removed = session.execute(
            text("SELECT purge_auth_data(make_interval(days => :days))"), {"days": retention_days}
        ).scalar_one()
        session.commit()
    if removed:
        log.info("worker.auth_purged", removed=removed)
    return int(removed)


def generate_reminders(engine: Engine) -> None:
    generate_reminders_at(engine, utcnow())


def build_jobs(settings: Settings) -> list[Callable[[Engine], None]]:
    """Trabajos del worker, ligados a su configuración. Primero las facturas (para que los avisos del mismo ciclo
    ya vean los periodos nuevos) y después los avisos."""

    def generate_bills(engine: Engine) -> None:
        generate_bills_at(engine, utcnow(), horizon_days=settings.bill_generation_horizon_days)

    def purge_auth(engine: Engine) -> None:
        purge_auth_data_at(engine, retention_days=settings.auth_retention_days)

    return [generate_bills, generate_reminders, purge_auth]
