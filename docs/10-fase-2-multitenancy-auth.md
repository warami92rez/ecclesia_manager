# 10. Informe de la Fase 2 — Multi-tenancy y autenticación

Fecha: 2026-12-17 · Rama: `claude/awesome-allen-h3fsp4`. Cubre las historias T-01 … T-11 del backlog.

## Qué funciona (verificado)

| Historia | Resultado | Evidencia |
|----------|-----------|-----------|
| T-01 Esquema de identidad y tenancy | ✅ | Migración `0002`: `organizations`, `users` (correo `citext`), `memberships`, `user_sessions`, `password_reset_tokens`, `login_attempts`, `categories`, `audit_logs`. RLS `ENABLE`+`FORCE`, `UNIQUE(organization_id,id)`, FK compuestas. `upgrade → downgrade → upgrade` probado |
| T-02 Contexto de tenant por transacción | ✅ | `core/tenancy.py`; sin contexto ⇒ 0 filas; no sobrevive a `COMMIT`/`ROLLBACK` (probado con pool) |
| T-03 Login / logout / `GET /auth/me` | ✅ | Argon2id, cookie opaca `HttpOnly` + `SameSite=Lax` (`__Host-` con `COOKIE_SECURE`), solo SHA-256 en BD, mensajes uniformes, hash ficticio para usuarios inexistentes, límite de intentos (429 + `Retry-After`) |
| T-04 CSRF y cabeceras | ✅ | `Origin` contra `X-Forwarded-Host`/`Host` + `X-CSRF-Token` derivado por HMAC; CSP v1, HSTS, `Permissions-Policy`, `nosniff`, `frame-ancestors 'none'`, `no-store` en `/api/v1/` |
| T-05 Restablecimiento asistido (D-01) | ✅ | `church_admin` (endpoint) o CLI generan enlace de un solo uso (hash en BD, caducidad 120 min, el nuevo invalida el anterior); completar revoca sesiones; política de contraseña; auditado |
| T-06 Sesiones | ✅ (API) | Listar, cerrar una, cerrar otras, cambiar organización activa. **UI diferida a la Fase 3** |
| T-07 RBAC | ✅ | `core/permissions.py` única fuente; `require_permission`; prueba que enumera todas las rutas del OpenAPI y falla si alguna carece de autenticación |
| T-08 Alta administrativa | ✅ | `python -m app.cli.admin create-organization / create-user / reset-link`; idempotente; con semillas de categorías (task 7, event 4, bill 6); contraseña por `getpass`/stdin, nunca por argumento; sin endpoint público |
| T-09 Suite de aislamiento | ✅ (base) | `tests/security/test_tenant_isolation.py` con `ipuc_app` real: lectura/escritura cruzada, inyección de `organization_id`, usuario sin contexto, tras `COMMIT`/`ROLLBACK`. Marco reutilizable para cada módulo nuevo |
| T-10 Protección de rutas en frontend | ✅ | `src/proxy.ts` redirige a `/login?next=` sin cookie; `safeNextPath` (sin *open redirect*); sin tokens en `localStorage`; token de reset retirado de la URL |
| T-11 Auditoría base | ✅ (escritura) | `AuditService` (rechaza claves con password/token/secret/hash/cookie); eventos de login, fallo, logout, reset, cambio de contraseña y organización. **Consulta de auditoría (endpoint/UI): Fase 3+** |

### Resultados de las pruebas (ejecución final, tras el último cambio de código)

| Suite | Resultado |
|-------|-----------|
| Backend `pytest` (PostgreSQL 16 real, clúster desechable, `REQUIRE_DB_TESTS=1`) | **160 pasan, 0 fallan, 0 omitidas** (6 arquitectura, 53 unitarias, 65 integración, 36 seguridad) |
| Backend `ruff check` / `ruff format --check` / `mypy --strict` (67 archivos) | Sin errores |
| Frontend `eslint` / `tsc --noEmit` / `prettier --check` | Sin errores |
| Frontend `vitest` | **34 pasan** (7 archivos) |
| Contrato `openapi.json` / `api.d.ts` | Sin diferencias |
| `next build` (producción) | Compila |
| Playwright e2e (uvicorn como `ipuc_app` + Next standalone + PostgreSQL real; escritorio y móvil) | **28 pasan**, repetible; incluye prueba de cabeceras y ausencia de violaciones de CSP |

## Defectos encontrados y corregidos durante la fase

1. **Downgrade fallaba:** la política `org_select` depende de `memberships`; ahora se eliminan `org_select`/`users_select` antes que las tablas.
2. **204 con cuerpo:** FastAPI rechazaba rutas 204 sin `response_model=None`.
3. **Prueba de rutas vacía (falso verde):** FastAPI 0.168 anida routers y `app.routes` no los lista; la prueba ahora enumera por OpenAPI y exige un mínimo de rutas.
4. **`ResourceWarning` intermitente** (`psycopg.Connection` sin cerrar, con `filterwarnings=error`): causado por conexiones de prueba sin cerrar; reemplazadas por `Seeder.rows()`.
5. **Tipos SQL ambiguos** (`:u::text`, `format('%I', :t)`): ahora `CAST(... AS text)`.
6. **Playwright:** el anunciador de rutas de Next tiene `role=alert` (violación de modo estricto) y la cookie `__Host-` no es válida en `http://`: localizadores y cookie ajustados.
7. **`CSRF` simplificado respecto al diseño de la Fase 0:** se eliminó `csrf_secret_hash`; el token se deriva con HMAC (ver ADR-0005).

## Lo que NO se pudo verificar (honestidad)

- **Docker:** sigue sin haber daemon; imágenes y `docker compose up` no se ejecutaron (R-16). `provision_roles.sql` (ahora con `ipuc_definer`) se probó contra PostgreSQL real, no vía Compose.
- **GitHub Actions:** se añadió `SECRET_KEY` a `ci-backend.yml`; el workflow no se ejecutó (se reprodujeron sus pasos localmente).
- **Railway:** no se creó ni modificó nada. Falta validar, ya desplegado, la IP real que ve el backend tras el proxy (ver R-22).
- **Correo:** no existe (D-01). El restablecimiento es asistido y probado con el enlace devuelto por la CLI/endpoint.
- **CSP:** v1 usa `'unsafe-inline'` en scripts/estilos (Next inyecta scripts en línea); CSP con *nonce* queda para la Fase 7. La CSP solo se emite en producción.
- **No implementado todavía (a propósito):** limpieza periódica (`purge_auth_data` existe y está probada, pero el worker no la invoca: Fase 6), invitaciones y gestión de membresías (Fase 6), edición de datos de la iglesia (la app aún no tiene `UPDATE` en `organizations`), pantallas de contraseña y sesiones (Fase 3).

## Decisiones tomadas en la fase

Ver ADR-0004 (rol `ipuc_definer` y funciones `SECURITY DEFINER`), ADR-0005 (CSRF derivado, nombres de cookie, CSP v1/HSTS),
ADR-0006 (Argon2id calibrado, reset asistido implementado, límite por IP) y ADR-0007 (RBAC implementado).
Modelo de datos actualizado en [04-modelo-datos.md](04-modelo-datos.md) §4.6.

## Archivos creados o modificados (resumen)

- `infra/docker/postgres/provision_roles.sql` (rol `ipuc_definer`)
- `backend/alembic/versions/0002_identidad_y_tenancy.py`
- `backend/app/core/`: `config`, `clock`, `context`, `permissions`, `security`, `seeds`, `tenancy`, `errors`, `db`, `middleware`
- `backend/app/`: `models/{identity,catalog}.py`, `repositories/auth.py`, `services/{audit,auth,platform}.py`, `schemas/auth.py`,
  `api/deps.py`, `api/v1/{auth,users}.py`, `cli/admin.py`
- `backend/tests/`: `support.py`, unit (seguridad, permisos, auditoría, config, HTTP), integración (auth, reset, CLI, protección de rutas), seguridad (aislamiento, invariantes de esquema)
- `frontend/src/`: `proxy.ts`, `features/auth/**`, `components/ui/{input,label,alert}.tsx`, `services/{csrf,api-client}.ts`, páginas `login`, `restablecer-contrasena`, inicio; `next.config.ts` (cabeceras)
- `frontend/e2e/auth.spec.ts`, `openapi.json`, `src/types/api.d.ts`
- `docs/`: este informe, ADR 0004–0007, modelo de datos, backlog, riesgos, runbook

## Qué falta (siguiente fase)

**Fase 3 — Interfaz y dashboard** (sistema de diseño, layout con barra lateral, componentes compartidos, `GET /dashboard/summary`
con estados vacíos honestos), más las pantallas diferidas de cuenta/sesiones y contraseña.
**No se inicia hasta su aprobación.**

## Pendiente del cliente

- **Correo de Secretaría** (solo para el comando de alta; no se envía ningún correo) y **quién recupera la cuenta** (D-02).
