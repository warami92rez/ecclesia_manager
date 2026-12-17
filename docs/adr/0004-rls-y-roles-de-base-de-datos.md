# ADR-0004 — RLS, roles de base de datos y contexto por transacción

**Estado:** Implementado en la Fase 2 *(prompt + ajustes descritos abajo)*

## Contexto
El filtrado en la aplicación puede fallar. PostgreSQL Row-Level Security añade una barrera independiente, **solo si** el
rol de conexión no la ignora (superusuarios, `BYPASSRLS` y propietarios sin `FORCE` la omiten). Railway crea por defecto
un usuario superusuario.

## Decisión
1. **Tres roles:** `ipuc_owner` (migraciones; propietario), `ipuc_app` (API) e `ipuc_worker` (worker). Los dos últimos:
   sin superusuario, sin `BYPASSRLS`, sin `CREATE`, con privilegios DML mínimos.
2. **`ENABLE` + `FORCE ROW LEVEL SECURITY`** y política `tenant_isolation` en cada tabla de negocio:
   `organization_id = app_current_org()` con `USING` y `WITH CHECK`.
3. **Contexto por transacción:** al iniciar cada transacción, `SELECT set_config('app.current_org', :org, true)` y
   `app.current_user` (el `true` lo hace local a la transacción). Sin contexto ⇒ `NULL` ⇒ cero filas (falla cerrado).
4. **Tablas globales** con políticas propias y **funciones `SECURITY DEFINER` mínimas** para el flujo previo al contexto
   (`auth_lookup_user`, `auth_resolve_session`) y para el worker (`list_active_organizations`). Cada función fija
   `search_path` y se otorga `EXECUTE` solo al rol que la necesita.
5. **El worker** recorre las iglesias activas y fija el contexto de cada una; no hay rol con `BYPASSRLS`.
6. **`platform_admin` no omite RLS**; ver ADR-0007.
7. **Verificaciones automáticas:** (a) prueba que falla si una tabla con `organization_id` carece de RLS forzado o de
   `UNIQUE (organization_id, id)`; (b) `/health/ready` comprueba que el rol de conexión no es superusuario/`BYPASSRLS`;
   (c) pruebas directas con `ipuc_app` intentando leer/escribir otra iglesia, con y sin contexto, y tras `COMMIT`/`ROLLBACK`.
8. Las contraseñas de los roles se aprovisionan por script con secretos de entorno; no se escriben en migraciones.

## Alternativas
- *Solo filtros en repositorios*: sin red de seguridad.
- *Un rol con `BYPASSRLS` para el worker*: más simple pero amplía el radio de daño; descartado.
- *`SET` de sesión (no local)*: riesgo de contaminar conexiones del pool; descartado.
- *Pooler externo en modo *transaction* (PgBouncer)*: compatible con `set_config(..., true)`; no se usa en el MVP.

## Consecuencias
- (+) Un error de código no basta para filtrar datos entre iglesias.
- (−) Más complejidad en migraciones (políticas a mano) y en pruebas (requieren PostgreSQL real y rol sin privilegios).
- (−) Cada transacción emite 1–2 `set_config` adicionales (coste despreciable).

## Implementación (Fase 2)
- **Cuarto rol `ipuc_definer`** (`NOLOGIN`, `BYPASSRLS`), creado por `provision_roles.sql`; es **dueño de las funciones
  `SECURITY DEFINER`** para que puedan leer las tablas globales sin que ni la API ni el worker tengan `BYPASSRLS`.
  `ipuc_owner` es miembro de `ipuc_definer` para poder crearlas en las migraciones. Nunca se usa para conectar.
- **Funciones** (`search_path` fijado, `EXECUTE` revocado a `PUBLIC`): `auth_lookup_user`, `auth_resolve_session`,
  `auth_consume_reset_token` y `admin_create_reset_token` (API; esta última exige `church_admin` en la organización activa y
  que el destino pertenezca a ella, y falla con `42501` si no), `list_active_organizations` y `purge_auth_data` (worker),
  `platform_find_organization` (CLI/owner).
- **Mínimo privilegio por tabla:** `ipuc_app`/`ipuc_worker` solo `SELECT` en `organizations` y `memberships`; `users`:
  `SELECT` + `UPDATE(password_hash, last_login_at)`; `user_sessions`: `SELECT`, `INSERT`, `UPDATE(last_seen_at, revoked_at,
  active_membership_id)`; `password_reset_tokens`: sin acceso directo; `login_attempts`: `SELECT`, `INSERT`; `audit_logs`: solo
  `SELECT` e `INSERT` (append-only). Una FK compuesta `(user_id, active_membership_id) → memberships(user_id, id)` impide que
  una sesión apunte a la membresía de otro usuario.
- **Pruebas:** `tests/security/` verifica con `ipuc_app` real el aislamiento, las políticas, las FK compuestas y los
  privilegios, y que `ipuc_definer` es `NOLOGIN` y el único dueño de las funciones.
- **Riesgo asumido (R-23):** `ipuc_definer` ignora RLS; se limita por diseño a funciones pequeñas y revisadas.
- Railway: el superusuario `postgres` por defecto **no** debe usarse en la aplicación (ver R-02).
