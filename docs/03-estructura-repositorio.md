# 3. Estructura del repositorio

Monorepo (ADR-0002). Los nombres de carpetas respetan la propuesta del prompt maestro.
Árbol **objetivo**: se crea por fases. Fases 1–2 entregadas (cimientos, identidad, autenticación); el resto, en las fases siguientes.

```
ipuc-barrios-unidos/                 (este repositorio: warami92rez/ecclesia_manager)
├── README.md
├── docker-compose.yml               # postgres + backend + worker + frontend (+ mailpit en desarrollo)
├── .gitignore  .editorconfig  .gitattributes
├── .github/
│   └── workflows/
│       ├── ci-backend.yml           # ruff, mypy, pytest (con postgres de servicio)
│       ├── ci-frontend.yml          # eslint, tsc, vitest, build
│       └── ci-e2e.yml               # playwright contra docker compose
├── docs/                            # esta documentación, ADR, runbooks
│   ├── adr/
│   └── runbooks/                    # despliegue, backup/restauración, alta de iglesia
├── infra/
│   ├── docker/
│   │   └── postgres/                # provision_roles.sql (idempotente; local, CI y Railway) y 00-provision-roles.sh
│   ├── railway/                     # (Fase 7) railway.<servicio>.toml (config-as-code) y notas de variables
│   └── scripts/                     # provision_db_roles.sh (Fase 1); backup_check.sh (Fase 7)
├── backend/
│   ├── pyproject.toml               # dependencias, ruff, mypy, pytest
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/                # migraciones escritas a mano (RLS, políticas, triggers)
│   ├── .env.example
│   ├── app/
│   │   ├── main.py                  # create_app(): routers, middlewares, manejo de errores
│   │   ├── api/
│   │   │   ├── deps.py              # get_db_with_tenant, current_user, require_permission
│   │   │   └── v1/                  # auth.py organizations.py users.py calendar.py events.py
│   │   │                            # pastoral.py tasks.py projects.py obligations.py bills.py
│   │   │                            # meetings.py agreements.py documents.py notifications.py
│   │   │                            # dashboard.py audit.py health.py
│   │   ├── core/
│   │   │   ├── config.py            # pydantic-settings (variables de entorno)
│   │   │   ├── db.py                # engine, sessionmaker, transacción por request
│   │   │   ├── tenancy.py           # TenantContext, set_config por transacción
│   │   │   ├── security.py          # Argon2id, tokens, hash de sesión, CSRF
│   │   │   ├── permissions.py       # roles → permisos (única fuente de verdad)
│   │   │   ├── clock.py             # reloj inyectable
│   │   │   ├── logging.py  errors.py  middleware.py  storage.py  email.py   (storage/email: fases 5–6)
│   │   ├── cli/                     # export_openapi.py (Fase 1); admin.py: alta de iglesia/usuario y enlaces de reset (Fase 2)
│   │   ├── models/                  # SQLAlchemy 2.x, un archivo por dominio
│   │   ├── schemas/                 # Pydantic v2: *Create, *Update, *Read
│   │   ├── repositories/            # acceso a datos, un archivo por dominio
│   │   ├── services/                # reglas de negocio y casos de uso
│   │   │   └── recurrence.py  balances.py  reminders.py  ...
│   │   └── workers/
│   │       ├── main.py              # punto de entrada del worker (bucle)
│   │       └── jobs/                # generate_reminders.py, deliver_notifications.py, generate_bills.py
│   └── tests/
│       ├── conftest.py  dbtools.py  # postgres real, roles, migraciones por subproceso
│       ├── unit/                    # recurrencia, saldos, estados
│       ├── integration/             # endpoints + BD
│       ├── security/                # authn, authz, aislamiento multi-tenant, RLS directo
│       └── architecture/            # rutas sin auth, tablas sin RLS, dependencias entre capas
├── frontend/
│   ├── package.json  tsconfig.json  next.config.ts  eslint.config.mjs  .prettierrc
│   ├── openapi.json                 # contrato exportado del backend (commiteado; CI verifica que coincide)
│   ├── scripts/gen-api.mjs          # regenera openapi.json y src/types/api.d.ts
│   ├── Dockerfile
│   ├── .env.example
│   ├── playwright.config.ts  vitest.config.ts
│   ├── e2e/                         # pruebas Playwright
│   └── src/
│       ├── proxy.ts                 # reenvía /api/* al backend en tiempo de ejecución (ADR-0005)
│       ├── app/                     # rutas App Router
│       │   ├── (auth)/login  recuperar-contrasena  restablecer
│       │   └── (app)/               # layout con sidebar + header; rutas protegidas
│       │       ├── inicio  calendario  familia-pastoral  tareas  proyectos
│       │       ├── finanzas  secretaria  reuniones  documentos  configuracion
│       ├── components/
│       │   ├── ui/                  # shadcn/ui
│       │   ├── layout/              # Sidebar, Header, PageHeader, EmptyState
│       │   └── shared/              # StatusBadge, MoneyText, DateText, ConfirmDialog, DataTable
│       ├── features/                # un directorio por módulo
│       │   └── tasks/ {components, hooks, api, schemas}   (patrón repetido)
│       ├── hooks/                   # hooks transversales (useSession, useToast, useMediaQuery)
│       ├── services/                # cliente API tipado, manejo de errores y CSRF
│       ├── types/                   # tipos generados desde OpenAPI + tipos de UI
│       └── lib/                     # utilidades puras: formato es-CO, fechas, clases
└── .claude/                         # (opcional) configuración del agente, no es parte del producto
```

## Reglas de dependencia

| Regla | Aplicación |
|-------|-----------|
| `api → services → repositories → models` | Prueba de arquitectura en CI |
| `workers` usan `services`/`repositories`, nunca `api` | Idem |
| Ningún `service` importa `fastapi` | Mantiene la lógica testeable y reutilizable por el worker |
| Frontend: `app → features → components/hooks/services/lib` | `features/*` no se importan entre sí (se comparten vía `components/shared` o `lib`) |
| Frontend: sin SQL ni reglas de saldos/recurrencias/permisos | El frontend solo presenta; las comprobaciones de permiso en UI son cosméticas |
| `types/api.ts` es **generado** | Se regenera con un script desde `/openapi.json`; CI falla si hay diferencias sin commitear |

## Convenciones

- **Ramas:** `main` protegida; trabajo en ramas cortas; PR con CI verde. (Esta sesión usa `claude/awesome-allen-h3fsp4`.)
- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:`…).
- **Nombres:** tablas en plural `snake_case`; columnas en inglés; endpoints `/api/v1/<recurso-en-inglés>`; rutas de UI en español.
- **Migraciones:** una por cambio lógico; nombre descriptivo; revisadas a mano (Alembic *autogenerate* no
  detecta políticas RLS ni triggers).
- **Configuración:** solo por variables de entorno; `.env.example` documentado; nada de secretos en git.
