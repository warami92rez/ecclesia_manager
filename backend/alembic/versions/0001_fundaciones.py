"""Fundaciones: extensión citext y funciones auxiliares de tenant y de auditoría de fila.

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # citext: correos insensibles a mayúsculas (tabla users, Fase 2). Extensión "trusted" desde PG 13.
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    # Contexto de tenant/usuario fijado por transacción con set_config(..., true) (ADR-0004).
    # Sin contexto devuelven NULL: las políticas RLS no devuelven filas (falla cerrado).
    op.execute(
        """
        CREATE FUNCTION app_current_org() RETURNS uuid
        LANGUAGE sql STABLE
        AS $$ SELECT nullif(current_setting('app.current_org', true), '')::uuid $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app_current_user() RETURNS uuid
        LANGUAGE sql STABLE
        AS $$ SELECT nullif(current_setting('app.current_user', true), '')::uuid $$
        """
    )

    # Trigger genérico para mantener updated_at en tablas modificables.
    op.execute(
        """
        CREATE FUNCTION set_updated_at() RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END
        $$
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION set_updated_at()")
    op.execute("DROP FUNCTION app_current_user()")
    op.execute("DROP FUNCTION app_current_org()")
    op.execute("DROP EXTENSION IF EXISTS citext")
