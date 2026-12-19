"""Reuniones, actas y acuerdos; configuración de la iglesia, usuarios y preferencias de avisos (Fase 6).

Tablas de tenant con ``organization_id``, ``UNIQUE (organization_id, id)``, claves foráneas compuestas y RLS forzado
(ADR-0004). Un acuerdo genera como máximo una tarea (``tasks.source_agreement_id`` único). Un acta aprobada no se
puede editar (disparador); el seguimiento de un acuerdo es una bitácora inmutable.

Configuración (ADR-0020): la administración de la iglesia puede editar los ajustes de ``organizations`` (columnas
concretas), cambiar rol/estado de las membresías (con un disparador que impide quedarse sin ``church_admin`` activo) y
**invitar** personas mediante la función ``SECURITY DEFINER`` ``admin_invite_user``, que crea la cuenta sin contraseña
utilizable y un enlace de un solo uso (no hay correo en producción: D-01/D-19).

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    "notification_mutes",
    "agreement_updates",
    "agreements",
    "meeting_participants",
    "meetings",
)

_NOTIFICATION_TYPES = (
    "'event_reminder', 'special_date_reminder', 'task_assigned', 'task_due', "
    "'obligation_due', 'bill_due'"
)


def _tenant_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} "
        "USING (organization_id = app_current_org()) "
        "WITH CHECK (organization_id = app_current_org())"
    )


def _updated_at_trigger(table: str) -> None:
    op.execute(
        f"CREATE TRIGGER {table}_set_updated_at BEFORE UPDATE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def upgrade() -> None:
    # ------------------------------------------------------------------ meetings
    op.execute(
        """
        CREATE TABLE meetings (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            title text NOT NULL,
            held_at timestamptz NOT NULL,
            development text,
            decisions text,
            status text NOT NULL DEFAULT 'draft',
            approved_at timestamptz,
            approved_by uuid REFERENCES users (id) ON DELETE RESTRICT,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_meetings_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_meetings_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_meetings_status CHECK (status IN ('draft', 'approved')),
            CONSTRAINT ck_meetings_approval CHECK (
                (status = 'approved') = (approved_at IS NOT NULL AND approved_by IS NOT NULL))
        )
        """
    )
    op.execute("CREATE INDEX ix_meetings_org_held ON meetings (organization_id, held_at DESC)")
    _updated_at_trigger("meetings")
    # Un acta aprobada es un registro: no se edita su contenido (para corregirla hay que reabrirla, y queda auditado).
    op.execute(
        """
        CREATE FUNCTION meetings_lock_approved() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.status = 'approved' AND NEW.status = 'approved' AND (
                NEW.title IS DISTINCT FROM OLD.title OR NEW.held_at IS DISTINCT FROM OLD.held_at
                OR NEW.development IS DISTINCT FROM OLD.development
                OR NEW.decisions IS DISTINCT FROM OLD.decisions) THEN
                RAISE EXCEPTION 'un acta aprobada no se puede editar' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER meetings_lock_approved BEFORE UPDATE ON meetings "
        "FOR EACH ROW EXECUTE FUNCTION meetings_lock_approved()"
    )

    # ------------------------------------------------------------------ meeting_participants
    op.execute(
        """
        CREATE TABLE meeting_participants (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            meeting_id uuid NOT NULL,
            membership_id uuid,
            display_name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_meeting_participants_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_meeting_participants_name CHECK (length(btrim(display_name)) > 0),
            CONSTRAINT fk_meeting_participants_meeting FOREIGN KEY (organization_id, meeting_id)
                REFERENCES meetings (organization_id, id) ON DELETE CASCADE,
            CONSTRAINT fk_meeting_participants_membership FOREIGN KEY (organization_id, membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE SET NULL (membership_id)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_meeting_participants_name ON meeting_participants "
        "(organization_id, meeting_id, lower(display_name))"
    )

    # ------------------------------------------------------------------ agreements
    op.execute(
        """
        CREATE TABLE agreements (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            meeting_id uuid NOT NULL,
            title text NOT NULL,
            description text,
            owner_membership_id uuid,
            due_date date,
            status text NOT NULL DEFAULT 'open',
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_agreements_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_agreements_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_agreements_status CHECK (
                status IN ('open', 'in_progress', 'completed', 'cancelled')),
            CONSTRAINT fk_agreements_meeting FOREIGN KEY (organization_id, meeting_id)
                REFERENCES meetings (organization_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_agreements_owner FOREIGN KEY (organization_id, owner_membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE SET NULL (owner_membership_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_agreements_org_status_due ON agreements (organization_id, status, due_date)"
    )
    op.execute("CREATE INDEX ix_agreements_org_meeting ON agreements (organization_id, meeting_id)")
    _updated_at_trigger("agreements")

    # ------------------------------------------------------------------ agreement_updates (inmutables)
    op.execute(
        """
        CREATE TABLE agreement_updates (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            agreement_id uuid NOT NULL,
            body text NOT NULL,
            status_snapshot text NOT NULL,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_agreement_updates_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_agreement_updates_body CHECK (length(btrim(body)) > 0),
            CONSTRAINT ck_agreement_updates_status CHECK (
                status_snapshot IN ('open', 'in_progress', 'completed', 'cancelled')),
            CONSTRAINT fk_agreement_updates_agreement FOREIGN KEY (organization_id, agreement_id)
                REFERENCES agreements (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_agreement_updates_agreement_created ON agreement_updates "
        "(organization_id, agreement_id, created_at DESC)"
    )

    # ------------------------------------------------------------------ tasks.source_agreement_id (M-03)
    op.execute("ALTER TABLE tasks ADD COLUMN source_agreement_id uuid")
    op.execute(
        "ALTER TABLE tasks ADD CONSTRAINT fk_tasks_source_agreement "
        "FOREIGN KEY (organization_id, source_agreement_id) "
        "REFERENCES agreements (organization_id, id) ON DELETE RESTRICT"
    )
    # Un acuerdo genera como máximo una tarea (idempotencia de la conversión).
    op.execute(
        "CREATE UNIQUE INDEX uq_tasks_source_agreement ON tasks (organization_id, source_agreement_id) "
        "WHERE source_agreement_id IS NOT NULL"
    )

    # ------------------------------------------------------------------ notification_mutes (W-05)
    # Presencia de fila = esa persona silenció ese tipo de aviso (la bandeja es el único canal, D-19).
    op.execute(
        f"""
        CREATE TABLE notification_mutes (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            membership_id uuid NOT NULL,
            type text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_notification_mutes_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT uq_notification_mutes UNIQUE (organization_id, membership_id, type),
            CONSTRAINT ck_notification_mutes_type CHECK (type IN ({_NOTIFICATION_TYPES})),
            CONSTRAINT fk_notification_mutes_membership FOREIGN KEY (organization_id, membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE CASCADE
        )
        """
    )

    for table in _TABLES:
        _tenant_rls(table)

    # ------------------------------------------------------------------ privilegios mínimos
    # Las actas y los acuerdos no se borran desde la aplicación; el seguimiento solo se inserta.
    op.execute("REVOKE ALL ON meetings, agreements, agreement_updates FROM ipuc_app, ipuc_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE ON meetings, agreements TO ipuc_app")
    op.execute("GRANT SELECT, INSERT ON agreement_updates TO ipuc_app")
    op.execute("REVOKE ALL ON meeting_participants, notification_mutes FROM ipuc_worker")
    # El worker solo necesita saber qué avisos silenció cada persona para no crearlos.
    op.execute("GRANT SELECT ON notification_mutes TO ipuc_worker")

    # ------------------------------------------------------------------ ajustes de la iglesia (G-01)
    op.execute(
        "ALTER TABLE organizations ADD CONSTRAINT ck_organizations_due_offsets "
        "CHECK (cardinality(due_alert_offsets) BETWEEN 1 AND 6)"
    )
    op.execute(
        "GRANT UPDATE (name, short_name, city, reminder_time, due_alert_offsets) ON organizations TO ipuc_app"
    )

    # ------------------------------------------------------------------ usuarios y roles (G-02)
    op.execute("GRANT UPDATE (role, status) ON memberships TO ipuc_app")
    # Cada iglesia conserva al menos un church_admin activo; el candado consultivo evita que dos administradores
    # se quiten el rol a la vez (condición de carrera).
    op.execute(
        """
        CREATE FUNCTION memberships_keep_admin() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.role = 'church_admin' AND OLD.status = 'active'
               AND (NEW.role <> 'church_admin' OR NEW.status <> 'active') THEN
                PERFORM pg_advisory_xact_lock(hashtextextended(OLD.organization_id::text, 0));
                IF NOT EXISTS (
                    SELECT 1 FROM memberships m
                    WHERE m.organization_id = OLD.organization_id AND m.id <> OLD.id
                      AND m.role = 'church_admin' AND m.status = 'active') THEN
                    RAISE EXCEPTION 'la iglesia debe conservar al menos un administrador activo'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER memberships_keep_admin BEFORE UPDATE ON memberships "
        "FOR EACH ROW EXECUTE FUNCTION memberships_keep_admin()"
    )

    op.execute("GRANT INSERT ON users, memberships TO ipuc_definer")
    op.execute("GRANT INSERT ON password_reset_tokens TO ipuc_definer")
    op.execute(
        """
        CREATE FUNCTION admin_invite_user(
            p_email citext, p_full_name text, p_role text, p_password_hash text,
            p_token_hash bytea, p_expires_at timestamptz)
        RETURNS uuid
        LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_org uuid := app_current_org();
            v_actor uuid := app_current_user();
            v_user uuid := gen_random_uuid();
        BEGIN
            IF v_org IS NULL OR v_actor IS NULL THEN
                RAISE EXCEPTION 'contexto de tenant requerido' USING ERRCODE = '42501';
            END IF;
            -- Defensa en profundidad: solo un church_admin activo de la iglesia activa puede invitar a ella.
            IF NOT EXISTS (SELECT 1 FROM memberships m WHERE m.organization_id = v_org AND m.user_id = v_actor
                           AND m.role = 'church_admin' AND m.status = 'active') THEN
                RAISE EXCEPTION 'solo church_admin puede invitar personas' USING ERRCODE = '42501';
            END IF;
            INSERT INTO users (id, email, full_name, password_hash)
            VALUES (v_user, p_email, p_full_name, p_password_hash);
            INSERT INTO memberships (organization_id, user_id, role) VALUES (v_org, v_user, p_role);
            INSERT INTO password_reset_tokens (user_id, token_hash, created_by_user_id, expires_at)
            VALUES (v_user, p_token_hash, v_actor, p_expires_at);
            RETURN v_user;
        END
        $$
        """
    )
    op.execute(
        "ALTER FUNCTION admin_invite_user(citext, text, text, text, bytea, timestamptz) OWNER TO ipuc_definer"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION admin_invite_user(citext, text, text, text, bytea, timestamptz) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION admin_invite_user(citext, text, text, text, bytea, timestamptz) TO ipuc_app"
    )

    # ------------------------------------------------------------------ limpieza periódica (W-07)
    # purge_auth_data() ya existe desde la 0002; el worker la invoca a diario (ver app.workers.jobs).


def downgrade() -> None:
    op.execute("DROP FUNCTION admin_invite_user(citext, text, text, text, bytea, timestamptz)")
    op.execute("REVOKE INSERT ON users, memberships, password_reset_tokens FROM ipuc_definer")
    op.execute("DROP TRIGGER memberships_keep_admin ON memberships")
    op.execute("DROP FUNCTION memberships_keep_admin()")
    op.execute("REVOKE UPDATE (role, status) ON memberships FROM ipuc_app")
    op.execute(
        "REVOKE UPDATE (name, short_name, city, reminder_time, due_alert_offsets) ON organizations FROM ipuc_app"
    )
    op.execute("ALTER TABLE organizations DROP CONSTRAINT ck_organizations_due_offsets")
    op.execute("ALTER TABLE tasks DROP COLUMN source_agreement_id")
    for table in _TABLES:
        op.execute(f"DROP TABLE {table}")
    op.execute("DROP FUNCTION meetings_lock_approved()")
