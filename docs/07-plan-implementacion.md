# 7. Plan de implementación

Se trabaja **por fases con aprobación entre fases** (prompt §12). No se prometen fechas: el tamaño es
relativo (S/M/L/XL) y depende de su disponibilidad para aprobar y de las respuestas a
[08-decisiones-pendientes.md](08-decisiones-pendientes.md).

## 7.1 Resumen

| Fase | Contenido | Tamaño | Backlog | Salida verificable |
|------|-----------|:------:|---------|--------------------|
| 0 | Descubrimiento y planificación (**esta entrega**) | S | — | Documentos 01–08 + ADR |
| 1 | Fundaciones | M | E-01 | `docker compose up` levanta todo; CI verde; health checks; spike de versiones superado |
| 2 | Multi-tenancy y autenticación | L | E-02 | Login/logout/reset; RBAC; RLS probado con rol sin privilegios; suite de aislamiento v1 |
| 3 | Interfaz y dashboard | M | E-03 | Layout responsive, sidebar de 10 ítems, dashboard con datos reales (o vacíos honestos) |
| 4 | Calendario, familia pastoral y tareas | XL | E-04, E-05, E-06, núcleo E-11 | Vertical: evento recurrente → recordatorio → bandeja; Kanban; pastoral con permisos |
| 5 | Proyectos, finanzas y secretaría | L | E-07, E-08, E-09, E-12 | Obligaciones con pagos parciales y saldos correctos; facturas; documentos con acceso seguro |
| 6 | Actas y notificaciones | M | E-10, E-11, E-13 | Acuerdo→tarea; worker (solo bandeja in-app; correo deshabilitado), reintentos e idempotencia; configuración |
| 7 | Pruebas y despliegue | L | E-14 | Staging en Railway desde cero; E2E; revisión de seguridad; backup restaurado |

### Ajuste de secuencia que recomiendo (requiere su aprobación)

El prompt ubica el **worker** en la Fase 6, pero «recordatorios» ya forman parte de la Fase 4 y el vertical del DOCX
(§14) es *crear evento → calendario → recordatorio → marcar atendido*. Recomiendo:

- **Fase 4** incluye el **worker mínimo** y la **bandeja in-app** (outbox con canal in-app), de modo que el
  recordatorio sea real de extremo a extremo y se pruebe la idempotencia desde el inicio.
- **Fase 6** añade reintentos con *backoff*, preferencias y el resto (actas).

Alternativa: respetar el prompt al pie de la letra (Fase 4 solo guarda reglas de recordatorio y Fase 6 las envía).
Costo: el flujo «recordatorio» no sería verificable hasta la Fase 6.

### Nota sobre el dashboard (Fase 3)

El dashboard se construye antes que sus fuentes de datos (calendario, tareas…). Para no inventar cifras, en la Fase 3
los widgets consultan la API real y muestran **estados vacíos** («Aún no hay eventos próximos») hasta que cada módulo
exista. Cada fase posterior completa sus widgets y sus pruebas.

## 7.2 Detalle por fase

### Fase 1 — Fundaciones
1. Estructura del monorepo, `.gitignore`, `.editorconfig`, README de arranque.
2. Docker Compose: PostgreSQL 16 (+ script de roles), backend, worker (esqueleto), frontend, Mailpit.
3. Backend: `create_app`, configuración, logging JSON, errores RFC 9457, health checks, OpenAPI.
4. SQLAlchemy 2.x + Alembic; migración 0001 (funciones, triggers auxiliares).
5. Frontend: Next.js + Tailwind + shadcn/ui; cliente API con tipos generados.
6. CI: ruff, mypy, pytest (PostgreSQL de servicio), eslint, tsc, vitest, build.
7. **Spike F-07** (versiones, cookies, proxy, FullCalendar 7).
**Salida:** `docker compose up` + `pytest` + `npm test` + CI en verde; informe del spike.

### Fase 2 — Multi-tenancy y autenticación
1. Migraciones: organizations, users, memberships, sesiones, resets, intentos, categorías, `audit_logs`; RLS y funciones.
2. `core/tenancy.py`, `core/security.py`, `core/permissions.py`; dependencias de FastAPI.
3. Endpoints de auth (login, logout, me, reset, sesiones, cambio de organización); CSRF.
4. Comando administrativo de alta de iglesia.
5. Páginas de login/recuperación; protección de rutas.
6. **Suite de aislamiento v1** y pruebas de seguridad (authn/authz/RLS/ruta sin auth).
**Salida:** informe de pruebas de seguridad; demostración de que `ipuc_app` no lee otra iglesia ni por SQL directo.

### Fase 3 — Interfaz y dashboard
Sistema de diseño, layout, sidebar, header, componentes compartidos, `GET /dashboard/summary`, estados vacíos, 403/404/500, pruebas de componentes, revisión responsive en 3 anchos.

### Fase 4 — Calendario, familia pastoral y tareas
Eventos y recurrencia → FullCalendar → recordatorios (+ worker/bandeja si se aprueba el ajuste) → pastoral con permiso propio → tareas lista/Kanban → dashboard. Prueba E2E del vertical.

### Fase 5 — Proyectos, finanzas y secretaría
Proyectos y actualizaciones → obligaciones/pagos/saldos → facturas recurrentes y periodos → documentos (S3 privado, subida/descarga segura) → alertas de vencimiento → dashboard.

### Fase 6 — Actas y notificaciones
Reuniones, acuerdos, conversión a tarea → outbox de correo con reintentos → plantillas → preferencias → configuración e invitación de usuarios → limpieza periódica.

### Fase 7 — Pruebas y despliegue
E2E completo (desktop/móvil), revisión de seguridad, optimización de índices, Dockerfiles de producción, `railway` config-as-code, variables, migración previa al despliegue, backups + restauración probada, runbooks y manual de uso. Despliegue en Railway **solo con su autorización explícita** (no se ejecutan operaciones en servicios remotos sin ella).

## 7.3 Puerta de salida de cada fase (prompt §12)

Al terminar cada fase entrego, antes de pedir aprobación:

1. Resultado de ejecutar **todas** las pruebas (salida real, no resumen optimista).
2. Errores encontrados y corregidos, y los que **permanecen**.
3. README y ADR actualizados.
4. Lista de archivos creados/modificados.
5. Qué funciona y qué falta (honestamente, incluido lo no verificado).
6. Solicitud de aprobación para la siguiente fase.

## 7.4 Seguridad operativa durante el desarrollo

- Ningún secreto en el repositorio; `.env.example` sin valores reales; escaneo de secretos en CI.
- No se ejecutan operaciones destructivas ni cambios en Railway sin autorización explícita; las herramientas
  de Railway disponibles en la sesión se usarán solo en la Fase 7 y con confirmación previa.
- Las ramas y el repositorio: se trabaja en `claude/awesome-allen-h3fsp4`; no se crean PR sin que se pida.
