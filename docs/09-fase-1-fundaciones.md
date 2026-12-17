# 9. Informe de la Fase 1 — Fundaciones

Fecha: 2026-12-17 · Rama: `claude/awesome-allen-h3fsp4`. Cubre las historias F-01 … F-07 del backlog.

## Qué funciona (verificado)

| Historia | Resultado | Evidencia |
|----------|-----------|-----------|
| F-01 Monorepo y convenciones | ✅ | Estructura del doc 03, `.gitignore`, `.editorconfig`, `.gitattributes` |
| F-03 Backend base | ✅ | Config por entorno, logging JSON con `request_id`, errores RFC 9457 sin filtrar detalles, `/health/live`, `/health/ready` (falla si no hay BD **o si el rol ignora RLS**), OpenAPI en `/api/v1/docs` |
| F-04 SQLAlchemy 2 + Alembic + migración 0001 | ✅ | `0001`: `citext`, `app_current_org()`, `app_current_user()`, `set_updated_at()`. Ciclo `upgrade → downgrade base → upgrade` probado |
| Roles de BD (ADR-0004) | ✅ | `provision_roles.sql` idempotente; `ipuc_app`/`ipuc_worker` sin superusuario, sin `BYPASSRLS`, sin `CREATE`; público sin acceso; probado con conexiones reales |
| Worker (esqueleto) | ✅ | Bucle con apagado ordenado; **se niega a arrancar con un rol que ignore RLS** |
| F-05 Frontend base | ✅ | Next 16.5, Tailwind 4 con tokens (azul oscuro, dorado discreto), componentes shadcn-style, cliente API tipado desde OpenAPI, proxy `/api/*`, página de estado con datos reales |
| F-06 Calidad | ✅ | Ruff, MyPy `strict`, pytest, ESLint 10, `tsc`, Prettier, Vitest, Playwright; 2 workflows de CI |
| F-07 Spike | ✅ | [spike-f07.md](runbooks/spike-f07.md): versiones, proxy, calendario |
| Contrato API ↔ frontend | ✅ | `openapi.json` y `src/types/api.d.ts` generados y verificados sin diferencias |
| F-02 Docker Compose | ⚠ **Parcial** | Ver «Lo que NO se pudo verificar» |

### Resultados de las pruebas (ejecución final)

| Suite | Resultado |
|-------|-----------|
| Backend `pytest` (PostgreSQL 16 real, clúster desechable) | **43 pasan, 0 fallan, 0 omitidas** (`REQUIRE_DB_TESTS=1`) |
| Backend `ruff check` / `ruff format --check` / `mypy` (strict, 39 archivos) | Sin errores |
| Frontend `eslint` / `tsc --noEmit` / `prettier --check` | Sin errores |
| Frontend `vitest` | **6 pasan** |
| Playwright e2e (API real + PostgreSQL real + proxy; escritorio y móvil) | **8 pasan** |
| `next build` (producción) | Compila; ruta `/healthz` y proxy |

Pruebas de seguridad/infra incluidas: roles sin privilegios; el rol administrador es detectado como inseguro; `ready` y el
worker rechazan un superusuario; el contexto de tenant es `NULL` por defecto y **no sobrevive a `COMMIT`/`ROLLBACK`** en una
conexión reutilizada del pool (riesgo R-03); una excepción interna no filtra SQL ni mensajes; `X-Request-ID` inválido se
sustituye; reglas de capas (por AST) y negativa a ejecutar pruebas en un clúster que contenga bases ajenas.

## Defectos encontrados y corregidos durante la fase

1. **Contraseñas de roles pisadas entre pruebas:** los roles son globales del clúster, y una segunda BD de pruebas reprovisionaba
   las contraseñas. Ahora comparten contraseñas por ejecución y las pruebas **se niegan** a correr en clústeres con otras BD.
2. **Log duplicado por petición:** `configure_logging` reactivaba `uvicorn.access`. Corregido, con prueba.
3. **Bases de datos en `SQL_ASCII`** (clúster creado con otra configuración regional) → psycopg devolvía `bytes`. `CREATE DATABASE` ahora fuerza `UTF8`.
4. **Conflictos de versiones** (TypeScript, `httpx`): ver spike; ADR-0015 corregido.
5. **Truncado silencioso del proxy** de Next.js en cuerpos grandes: mitigado y documentado (ADR-0005/0012).

## Lo que NO se pudo verificar (honestidad)

- **Imágenes Docker y `docker compose up`:** esta sesión no tiene daemon de Docker. `docker compose config` valida el archivo, y se probó
  por separado el servidor `standalone` de Next.js y el arranque de uvicorn/alembic, pero **los Dockerfiles no se construyeron**.
  Verificar en su máquina (`docker compose up --build`) o en CI.
- **Workflows de GitHub Actions:** escritos, no ejecutados. Sus pasos se reprodujeron localmente (lint, tipos, pruebas, diferencia de contrato).
- **Railway:** no se creó ni modificó nada (Fase 7). El comportamiento de la red privada (IPv6) queda por verificar; la documentación
  consultada sugiere que algunos servicios deben escuchar en IPv6. Por eso el host de escucha se configurará en la Fase 7.
- **CLI de shadcn:** `ui.shadcn.com` no está permitido en esta sesión; los componentes base se escribieron a mano.
- **Pruebas e2e en CI:** requieren el sistema levantado; el workflow `ci-e2e.yml` se añadirá cuando Compose esté verificado.

## Archivos creados (resumen)

- Raíz: `docker-compose.yml`, `.gitignore`, `.editorconfig`, `.gitattributes`, `.github/workflows/ci-backend.yml`, `ci-frontend.yml`
- `infra/`: `docker/postgres/provision_roles.sql`, `00-provision-roles.sh`, `scripts/provision_db_roles.sh`
- `backend/`: `pyproject.toml`, `uv.lock`, `Dockerfile`, `alembic/` (env, plantilla, `0001`), `app/` (core, api, schemas, workers, cli, models), `tests/` (43 pruebas)
- `frontend/`: configuración de Next/TS/ESLint/Prettier/Vitest/Playwright, `src/` (proxy, app, componentes, features/system, servicios, tipos generados), `e2e/`, `Dockerfile`, `openapi.json`, `package-lock.json`
- `docs/`: ADR corregidos, riesgos, decisiones, `runbooks/spike-f07.md`, `runbooks/desarrollo-local.md`, este informe

## Qué falta (siguiente fase)

**Fase 2 — Multi-tenancy y autenticación:** tablas `organizations/users/memberships/sesiones/categorías/audit_logs` con RLS y FKs compuestas,
`core/tenancy.py`, Argon2id, login/logout/reset, CSRF, RBAC, comando de alta de iglesia, suite de aislamiento. Requiere antes sus decisiones
**D-01** (proveedor y dominio de correo, para la recuperación de contraseña), **D-02** (datos de la iglesia piloto) y **D-03** (matriz de permisos).
