"""Identidad y multi-tenancy: organizaciones, usuarios, membresías, sesiones, categorías y auditoría.

Incluye RLS forzado, privilegios mínimos por rol y las funciones SECURITY DEFINER del flujo de
autenticación (ADR-0004, ADR-0005, ADR-0006, ADR-0014).

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = ("church_admin", "secretary", "pastor", "treasurer", "deacon", "viewer")
ROLE_LIST = ", ".join(f"'{r}'" for r in ROLES)

_FUNCTIONS = (
    "auth_lookup_user(citext)",
    "auth_resolve_session(bytea, interval)",
    "auth_consume_reset_token(bytea)",
    "admin_create_reset_token(uuid, bytea, timestamptz)",
    "list_active_organizations()",
    "purge_auth_data(interval)",
    "platform_find_organization(text)",
)


def _tenant_rls(table: str) -> None:
    """Patrón de ADR-0004 para una tabla de negocio con ``organization_id``."""
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} "
        "USING (organization_id = app_current_org()) "
        "WITH CHECK (organization_id = app_current_org())"
    )


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")


def _updated_at_trigger(table: str) -> None:
    op.execute(
        f"CREATE TRIGGER {table}_set_updated_at BEFORE UPDATE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def upgrade() -> None:
    # El rol dueño de las funciones SECURITY DEFINER lo crea el aprovisionamiento (requiere superusuario).
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ipuc_definer') THEN
                RAISE EXCEPTION 'Falta el rol ipuc_definer: ejecute infra/docker/postgres/provision_roles.sql';
            END IF;
        END $$
        """
    )

    # ------------------------------------------------------------------ organizations
    op.execute(
        """
        CREATE TABLE organizations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            name text NOT NULL,
            short_name text NOT NULL,
            slug text NOT NULL,
            city text,
            status text NOT NULL DEFAULT 'active',
            timezone text NOT NULL DEFAULT 'America/Bogota',
            currency char(3) NOT NULL DEFAULT 'COP',
            reminder_time time NOT NULL DEFAULT '07:00',
            due_alert_offsets smallint[] NOT NULL DEFAULT '{7,1,0}',
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_organizations_slug UNIQUE (slug),
            CONSTRAINT ck_organizations_name CHECK (length(btrim(name)) > 0),
            CONSTRAINT ck_organizations_short_name CHECK (length(btrim(short_name)) > 0),
            CONSTRAINT ck_organizations_slug CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
            CONSTRAINT ck_organizations_status CHECK (status IN ('active', 'suspended', 'archived')),
            CONSTRAINT ck_organizations_currency CHECK (currency ~ '^[A-Z]{3}$')
        )
        """
    )
    _updated_at_trigger("organizations")

    # ------------------------------------------------------------------ users (global)
    op.execute(
        """
        CREATE TABLE users (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            email citext NOT NULL,
            full_name text NOT NULL,
            password_hash text NOT NULL,
            status text NOT NULL DEFAULT 'active',
            is_platform_admin boolean NOT NULL DEFAULT false,
            last_login_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_users_email UNIQUE (email),
            CONSTRAINT ck_users_full_name CHECK (length(btrim(full_name)) > 0),
            CONSTRAINT ck_users_status CHECK (status IN ('active', 'invited', 'disabled'))
        )
        """
    )
    _updated_at_trigger("users")

    # ------------------------------------------------------------------ memberships (tenant)
    op.execute(
        f"""
        CREATE TABLE memberships (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            role text NOT NULL,
            status text NOT NULL DEFAULT 'active',
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_memberships_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT uq_memberships_user_id_id UNIQUE (user_id, id),
            CONSTRAINT uq_memberships_organization_id_user_id UNIQUE (organization_id, user_id),
            CONSTRAINT ck_memberships_role CHECK (role IN ({ROLE_LIST})),
            CONSTRAINT ck_memberships_status CHECK (status IN ('invited', 'active', 'revoked'))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_memberships_user_active ON memberships (user_id) WHERE status = 'active'"
    )
    _updated_at_trigger("memberships")

    # ------------------------------------------------------------------ user_sessions (global, por usuario)
    op.execute(
        """
        CREATE TABLE user_sessions (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            token_hash bytea NOT NULL,
            active_membership_id uuid,
            ip inet,
            user_agent text,
            created_at timestamptz NOT NULL DEFAULT now(),
            last_seen_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz,
            CONSTRAINT uq_user_sessions_token_hash UNIQUE (token_hash),
            CONSTRAINT ck_user_sessions_token_hash CHECK (octet_length(token_hash) = 32),
            -- La membresía activa debe pertenecer al MISMO usuario de la sesión.
            CONSTRAINT fk_user_sessions_membership FOREIGN KEY (user_id, active_membership_id)
                REFERENCES memberships (user_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_user_sessions_user_active ON user_sessions (user_id) WHERE revoked_at IS NULL"
    )
    op.execute("CREATE INDEX ix_user_sessions_expires_at ON user_sessions (expires_at)")

    # ------------------------------------------------------------------ password_reset_tokens (global)
    op.execute(
        """
        CREATE TABLE password_reset_tokens (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            token_hash bytea NOT NULL,
            created_by_user_id uuid,
            expires_at timestamptz NOT NULL,
            used_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_password_reset_tokens_token_hash UNIQUE (token_hash),
            CONSTRAINT ck_password_reset_tokens_token_hash CHECK (octet_length(token_hash) = 32)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_password_reset_tokens_user ON password_reset_tokens (user_id, created_at)"
    )

    # ------------------------------------------------------------------ login_attempts (sin datos personales en claro)
    op.execute(
        """
        CREATE TABLE login_attempts (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            identifier_hash bytea NOT NULL,
            ip inet,
            succeeded boolean NOT NULL,
            attempted_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_login_attempts_identifier ON login_attempts (identifier_hash, attempted_at)"
    )
    op.execute("CREATE INDEX ix_login_attempts_ip ON login_attempts (ip, attempted_at)")

    # ------------------------------------------------------------------ categories (tenant)
    op.execute(
        """
        CREATE TABLE categories (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            scope text NOT NULL,
            name text NOT NULL,
            color text,
            is_system boolean NOT NULL DEFAULT false,
            sort_order smallint NOT NULL DEFAULT 0,
            archived_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_categories_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_categories_scope CHECK (scope IN ('event', 'task', 'bill')),
            CONSTRAINT ck_categories_name CHECK (length(btrim(name)) > 0),
            CONSTRAINT ck_categories_color CHECK (color IS NULL OR color ~ '^#[0-9a-fA-F]{6}$')
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_categories_org_scope_name ON categories (organization_id, scope, lower(name))"
    )
    _updated_at_trigger("categories")

    # ------------------------------------------------------------------ audit_logs (tenant, append-only)
    op.execute(
        """
        CREATE TABLE audit_logs (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            actor_user_id uuid,
            action text NOT NULL,
            entity_type text NOT NULL,
            entity_id uuid,
            metadata jsonb NOT NULL DEFAULT '{}',
            ip inet,
            request_id text,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_audit_logs_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_audit_logs_action CHECK (length(btrim(action)) > 0)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_audit_logs_org_created ON audit_logs (organization_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX ix_audit_logs_org_entity ON audit_logs (organization_id, entity_type, entity_id)"
    )

    # ================================================================== RLS
    for table in (
        "organizations",
        "users",
        "memberships",
        "user_sessions",
        "password_reset_tokens",
    ):
        _rls(table)
    for table in ("categories", "audit_logs"):
        _tenant_rls(table)
    # (login_attempts no lleva RLS: solo guarda un HMAC del identificador y la IP; ver ADR-0006.)

    # organizations: ven la iglesia activa y aquellas donde el usuario tiene membresía activa (selector de iglesia).
    op.execute(
        "CREATE POLICY org_select ON organizations FOR SELECT USING ("
        "id = app_current_org() OR id IN ("
        "SELECT organization_id FROM memberships WHERE user_id = app_current_user() AND status = 'active'))"
    )
    op.execute(
        "CREATE POLICY org_insert ON organizations FOR INSERT WITH CHECK (id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY org_update ON organizations FOR UPDATE "
        "USING (id = app_current_org()) WITH CHECK (id = app_current_org())"
    )

    # memberships: lectura por iglesia activa o propia («mis iglesias»); escritura solo en la iglesia activa.
    op.execute(
        "CREATE POLICY memberships_select ON memberships FOR SELECT "
        "USING (organization_id = app_current_org() OR user_id = app_current_user())"
    )
    op.execute(
        "CREATE POLICY memberships_insert ON memberships FOR INSERT WITH CHECK (organization_id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY memberships_update ON memberships FOR UPDATE "
        "USING (organization_id = app_current_org()) WITH CHECK (organization_id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY memberships_delete ON memberships FOR DELETE USING (organization_id = app_current_org())"
    )

    # users: la propia fila o quienes tienen membresía en la iglesia activa. Solo se escribe la propia fila.
    op.execute(
        "CREATE POLICY users_select ON users FOR SELECT USING (id = app_current_user() OR EXISTS ("
        "SELECT 1 FROM memberships m WHERE m.user_id = users.id AND m.organization_id = app_current_org()))"
    )
    op.execute(
        "CREATE POLICY users_insert ON users FOR INSERT WITH CHECK (id = app_current_user())"
    )
    op.execute(
        "CREATE POLICY users_update ON users FOR UPDATE "
        "USING (id = app_current_user()) WITH CHECK (id = app_current_user())"
    )

    for table in ("user_sessions", "password_reset_tokens"):
        op.execute(
            f"CREATE POLICY own_rows ON {table} "
            "USING (user_id = app_current_user()) WITH CHECK (user_id = app_current_user())"
        )

    # audit_logs: política más estricta que el patrón (solo SELECT/INSERT; sin UPDATE/DELETE).
    op.execute("DROP POLICY tenant_isolation ON audit_logs")
    op.execute(
        "CREATE POLICY audit_select ON audit_logs FOR SELECT USING (organization_id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY audit_insert ON audit_logs FOR INSERT WITH CHECK (organization_id = app_current_org())"
    )

    # ================================================================== Privilegios (mínimos)
    # Por defecto ipuc_owner concede DML completo a los roles de ejecución; aquí se recorta lo que no deben hacer.
    runtime = "ipuc_app, ipuc_worker"
    for table in ("organizations", "memberships"):
        op.execute(f"REVOKE ALL ON {table} FROM {runtime}")
        op.execute(f"GRANT SELECT ON {table} TO {runtime}")
    op.execute(f"REVOKE ALL ON users FROM {runtime}")
    op.execute("GRANT SELECT ON users TO ipuc_app, ipuc_worker")
    op.execute("GRANT UPDATE (password_hash, last_login_at) ON users TO ipuc_app")
    op.execute(f"REVOKE ALL ON user_sessions FROM {runtime}")
    op.execute("GRANT SELECT, INSERT ON user_sessions TO ipuc_app")
    op.execute(
        "GRANT UPDATE (last_seen_at, revoked_at, active_membership_id) ON user_sessions TO ipuc_app"
    )
    # Los tokens de restablecimiento solo se tocan mediante funciones SECURITY DEFINER.
    op.execute(f"REVOKE ALL ON password_reset_tokens FROM {runtime}")
    op.execute(f"REVOKE ALL ON login_attempts FROM {runtime}")
    op.execute("GRANT SELECT, INSERT ON login_attempts TO ipuc_app")
    op.execute(f"REVOKE ALL ON audit_logs FROM {runtime}")
    op.execute(f"GRANT SELECT, INSERT ON audit_logs TO {runtime}")

    # ================================================================== Funciones SECURITY DEFINER
    def definer(signature: str, body: str, *, grant_to: str) -> None:
        op.execute(body)
        op.execute(f"ALTER FUNCTION {signature} OWNER TO ipuc_definer")
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {grant_to}")

    op.execute("GRANT SELECT ON users, user_sessions, memberships, organizations TO ipuc_definer")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON password_reset_tokens TO ipuc_definer")
    op.execute("GRANT DELETE ON user_sessions, login_attempts TO ipuc_definer")
    op.execute("GRANT SELECT ON login_attempts TO ipuc_definer")

    definer(
        "auth_lookup_user(citext)",
        """
        CREATE FUNCTION auth_lookup_user(p_email citext)
        RETURNS TABLE (id uuid, password_hash text, status text, full_name text, is_platform_admin boolean)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
            SELECT u.id, u.password_hash, u.status, u.full_name, u.is_platform_admin
            FROM users u WHERE u.email = p_email
        $$
        """,
        grant_to="ipuc_app, ipuc_owner",  # ipuc_owner: comandos administrativos (app.cli.admin)
    )
    definer(
        "auth_resolve_session(bytea, interval)",
        """
        CREATE FUNCTION auth_resolve_session(p_token_hash bytea, p_idle interval)
        RETURNS TABLE (
            session_id uuid, user_id uuid, email citext, full_name text, is_platform_admin boolean,
            membership_id uuid, organization_id uuid, role text
        )
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
            SELECT s.id, u.id, u.email, u.full_name, u.is_platform_admin, m.id, o.id, m.role
            FROM user_sessions s
            JOIN users u ON u.id = s.user_id AND u.status = 'active'
            LEFT JOIN (memberships m JOIN organizations o ON o.id = m.organization_id AND o.status = 'active')
                ON m.id = s.active_membership_id AND m.status = 'active'
            WHERE s.token_hash = p_token_hash
              AND s.revoked_at IS NULL
              AND s.expires_at > now()
              AND s.last_seen_at > now() - p_idle
        $$
        """,
        grant_to="ipuc_app",
    )
    definer(
        "auth_consume_reset_token(bytea)",
        """
        CREATE FUNCTION auth_consume_reset_token(p_token_hash bytea)
        RETURNS uuid
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
            UPDATE password_reset_tokens t SET used_at = now()
            WHERE t.token_hash = p_token_hash AND t.used_at IS NULL AND t.expires_at > now()
              AND EXISTS (SELECT 1 FROM users u WHERE u.id = t.user_id AND u.status = 'active')
            RETURNING t.user_id
        $$
        """,
        grant_to="ipuc_app",
    )
    definer(
        "admin_create_reset_token(uuid, bytea, timestamptz)",
        """
        CREATE FUNCTION admin_create_reset_token(p_user_id uuid, p_token_hash bytea, p_expires_at timestamptz)
        RETURNS void
        LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_org uuid := app_current_org();
            v_actor uuid := app_current_user();
        BEGIN
            IF v_org IS NULL OR v_actor IS NULL THEN
                RAISE EXCEPTION 'contexto de tenant requerido' USING ERRCODE = '42501';
            END IF;
            -- Defensa en profundidad: quien emite debe ser church_admin activo de la iglesia activa
            -- y el destinatario debe pertenecer a ella.
            IF NOT EXISTS (SELECT 1 FROM memberships m WHERE m.organization_id = v_org AND m.user_id = v_actor
                           AND m.role = 'church_admin' AND m.status = 'active') THEN
                RAISE EXCEPTION 'solo church_admin puede emitir restablecimientos' USING ERRCODE = '42501';
            END IF;
            IF NOT EXISTS (SELECT 1 FROM memberships m WHERE m.organization_id = v_org AND m.user_id = p_user_id
                           AND m.status = 'active') THEN
                RAISE EXCEPTION 'el usuario no pertenece a la iglesia activa' USING ERRCODE = '42501';
            END IF;
            UPDATE password_reset_tokens SET used_at = now() WHERE user_id = p_user_id AND used_at IS NULL;
            INSERT INTO password_reset_tokens (user_id, token_hash, created_by_user_id, expires_at)
            VALUES (p_user_id, p_token_hash, v_actor, p_expires_at);
        END
        $$
        """,
        grant_to="ipuc_app",
    )
    definer(
        "list_active_organizations()",
        """
        CREATE FUNCTION list_active_organizations()
        RETURNS TABLE (id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$ SELECT o.id FROM organizations o WHERE o.status = 'active' ORDER BY o.created_at $$
        """,
        grant_to="ipuc_worker",
    )
    definer(
        "platform_find_organization(text)",
        """
        CREATE FUNCTION platform_find_organization(p_slug text)
        RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$ SELECT o.id FROM organizations o WHERE o.slug = p_slug $$
        """,
        grant_to="ipuc_owner",  # solo el comando administrativo (rol propietario) puede localizar una iglesia por slug
    )
    definer(
        "purge_auth_data(interval)",
        """
        CREATE FUNCTION purge_auth_data(p_retention interval)
        RETURNS integer
        LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_total integer := 0;
            v_n integer;
        BEGIN
            DELETE FROM user_sessions
            WHERE expires_at < now() - p_retention OR revoked_at < now() - p_retention;
            GET DIAGNOSTICS v_n = ROW_COUNT; v_total := v_total + v_n;
            DELETE FROM password_reset_tokens WHERE expires_at < now() - p_retention;
            GET DIAGNOSTICS v_n = ROW_COUNT; v_total := v_total + v_n;
            DELETE FROM login_attempts WHERE attempted_at < now() - p_retention;
            GET DIAGNOSTICS v_n = ROW_COUNT; v_total := v_total + v_n;
            RETURN v_total;
        END
        $$
        """,
        grant_to="ipuc_worker",
    )


def downgrade() -> None:
    for signature in _FUNCTIONS:
        op.execute(f"DROP FUNCTION {signature}")
    # Estas políticas referencian otras tablas: se eliminan antes para poder borrarlas en cualquier orden.
    op.execute("DROP POLICY org_select ON organizations")
    op.execute("DROP POLICY users_select ON users")
    for table in (
        "audit_logs",
        "categories",
        "login_attempts",
        "password_reset_tokens",
        "user_sessions",
        "memberships",
        "users",
        "organizations",
    ):
        op.execute(f"DROP TABLE {table}")
