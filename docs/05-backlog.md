# 5. Backlog priorizado

**Prioridad:** P0 = imprescindible para el primer uso real · P1 = necesario para el MVP completo · P2 = deseable, después del MVP.
**Tamaño:** S (≤ ½ jornada) · M (≈ 1 jornada) · L (varias jornadas) — relativo, **no** es un compromiso de plazo.
**Fase:** la del plan ([07](07-plan-implementacion.md)).

## Definición de terminado (aplica a cada historia)

Una historia está terminada solo si cumple **todo**:

1. Persistencia real en PostgreSQL y migración Alembic revisada.
2. Endpoint(s) con validación de entrada, **permiso explícito** y manejo de errores uniforme.
3. Aislamiento por tenant verificado (prueba de acceso cruzado donde aplica).
4. Auditoría registrada si la operación es financiera, de permisos o sensible.
5. Frontend conectado a la API (sin datos simulados), con estados *cargando / vacío / error* y responsive.
6. Pruebas automáticas (unitarias/integración; E2E si es flujo principal) en verde.
7. Ruff, MyPy, ESLint, `tsc` sin errores; sin `type: ignore`/`eslint-disable` injustificados.
8. Documentación (README, ADR, OpenAPI) actualizada.

---

## E-01 · Fundaciones (Fase 1)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| F-01 | Monorepo, `.gitignore`, `.editorconfig`, convenciones | Estructura de doc 03 creada; `README` con instrucciones de arranque | P0 | S |
| F-02 | Docker Compose local (Postgres, backend, worker, frontend) | `docker compose up` levanta todo; datos persisten en volumen; roles `ipuc_app`/`ipuc_worker` creados | P0 | M |
| F-03 | Backend FastAPI base: config por entorno, logging JSON, errores RFC 9457, `/health/live`, `/health/ready` | `ready` falla si no hay BD; logs JSON con `request_id`; OpenAPI en `/docs` | P0 | M |
| F-04 | SQLAlchemy 2 + Alembic + primera migración (extensiones, funciones, trigger `updated_at`) | `alembic upgrade head` / `downgrade base` funcionan en BD vacía; CI lo ejecuta | P0 | M |
| F-05 | Frontend Next.js base: Tailwind, shadcn/ui, tema, cliente API tipado desde OpenAPI | `npm run build` y `tsc` limpios; script `gen:api` genera tipos; rewrite `/api/*` funciona | P0 | M |
| F-06 | Tooling de calidad: Ruff, MyPy, pytest, ESLint, Prettier, Vitest, Playwright | Comandos documentados; CI en GitHub Actions verde | P0 | M |
| F-07 | **Spike de compatibilidad de versiones** | Lockfiles creados; se confirma TypeScript 6.0.x con typescript-eslint/eslint-config-next; FullCalendar 7 + React 19 renderiza mes/semana/lista; rewrite de Next transmite cookies y cuerpos de hasta el límite de subida | P0 | S |

## E-02 · Multi-tenancy y autenticación (Fase 2) — ✅ entregada, ver [informe](10-fase-2-multitenancy-auth.md)

> Notas de entrega: T-04 entrega CSP v1 (`unsafe-inline`; *nonce* en Fase 7); T-06 sin UI (Fase 3); T-09 es el marco base y se amplía con cada módulo; T-11 sin endpoint de consulta todavía.

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| T-01 | Esquema `organizations`, `users`, `memberships`, sesiones, resets; roles de BD | Migración con RLS, funciones `SECURITY DEFINER`; prueba de arquitectura de tablas sin RLS en verde | P0 | L |
| T-02 | Contexto de tenant por transacción | Valor no persiste tras `COMMIT/ROLLBACK`; sin contexto ⇒ 0 filas; probado con pool | P0 | M |
| T-03 | Login / logout / `GET /auth/me` | Argon2id; cookie HttpOnly+Secure+SameSite; mensajes uniformes; límite de intentos; hash de token en BD | P0 | L |
| T-04 | CSRF y cabeceras de seguridad | Métodos no seguros sin token ⇒ 403; cabeceras (CSP, HSTS, nosniff, frame-ancestors) presentes | P0 | M |
| T-05 | Recuperación de contraseña | **Restablecimiento asistido** (D-01): `church_admin`/CLI genera enlace de un solo uso con caducidad, hash en BD, auditado; invalida sesiones. Sin correo en producción | P0 | M |
| T-06 | Gestión de sesiones | Listar sesiones activas, cerrar una/otras; cambio de organización activa validado | P1 | M |
| T-07 | RBAC por permisos | `core/permissions.py` única fuente; `require_permission` en cada ruta; prueba que falla si una ruta carece de auth | P0 | M |
| T-08 | Comando administrativo para crear iglesia + admin + semillas (categorías) | Idempotente; registra auditoría; no existe endpoint público de alta | P0 | M |
| T-09 | **Suite de aislamiento multi-tenant** (marco reutilizable) | Para cada recurso: A no puede leer/listar/editar/borrar/vincular/descargar datos de B; inyección de `organization_id` en body/query ignorada; pruebas directas de RLS con `ipuc_app` | P0 | L |
| T-10 | Protección de rutas en frontend | Sin sesión ⇒ redirección a login; sesión expirada manejada; sin tokens en `localStorage` | P0 | S |
| T-11 | Auditoría base (servicio + tabla) | Eventos de login, cambio de rol, reset; consulta solo `church_admin` | P1 | M |

## E-03 · Interfaz y dashboard (Fase 3) — ✅ entregada, ver [informe](12-fase-3-interfaz-dashboard.md)

> Notas de entrega: **U-06 (gráficas) se difiere** a las fases 4–5: sin datos reales serían ejes vacíos. U-05 queda con todos los widgets en `unavailable`/vacío hasta que cada módulo aporte su *provider*. U-03: `MoneyText` se estrena en Finanzas (Fase 5).

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| U-01 | Sistema de diseño: tokens (azul oscuro, dorado discreto, grises), tipografía, iconografía | Documentado; contraste AA verificado; componentes base shadcn tematizados | P0 | M |
| U-02 | Layout: sidebar de 10 ítems, header (iglesia activa, usuario, notificaciones), *drawer* móvil | Navegación completa y responsive; ítem activo; accesible por teclado | P0 | M |
| U-03 | Componentes compartidos: `PageHeader`, `EmptyState`, `StatusBadge`, `MoneyText`, `DateText`, `DataTable`, `ConfirmDialog`, `FormField` | Usados por ≥ 2 módulos; con pruebas Vitest | P0 | M |
| U-04 | `GET /dashboard/summary` + pantalla Inicio | Datos reales de BD; **estados vacíos honestos** cuando el módulo aún no tiene registros; ninguna cifra ficticia | P0 | M |
| U-05 | Dashboard: tarjetas y listas (eventos próximos, fechas especiales, tareas pendientes/vencidas, proyectos activos, compromisos por vencer, servicios pendientes, actividad reciente) | Cada widget enlaza a su módulo; se completan a medida que llegan Fases 4–6 | P0 | L |
| U-06 | Gráficas sencillas (Recharts) solo donde aporten (p. ej. tareas por estado, vencimientos por semana) | Máx. 2 gráficas; accesibles (resumen textual) | P1 | S |
| U-07 | Pantalla de error/403/404 y *toasts* de error de API | Mensajes en español comprensibles | P0 | S |

## E-04 · Calendario y recordatorios (Fase 4)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| C-01 | Modelo + CRUD de eventos únicos | Crear/editar/cancelar; zona horaria de la iglesia; validación de fechas | P0 | M |
| C-02 | Recurrencia (RRULE) y expansión por rango | Semanal, mensual, anual; límites; bisiestos y cambios de hora probados; excepciones por ocurrencia cancelada | P0 | L |
| C-03 | Vistas FullCalendar: mes, semana, agenda; filtro por categoría | Datos de `GET /calendar/occurrences`; sin lógica de recurrencia en frontend; responsive | P0 | L |
| C-04 | Formulario de evento (RHF + Zod) con categoría, responsable, recordatorios | Validación espejo del backend; errores por campo | P0 | M |
| C-05 | Reglas de recordatorio 30/14/7/1/0 días | Se guardan por evento; no se aceptan offsets fuera del conjunto | P0 | S |
| C-06 | **Generación de recordatorios idempotente** (servicio puro + reloj inyectable) | Mismo escenario ejecutado N veces ⇒ 1 notificación; no se disparan recordatorios anteriores a la creación de la regla | P0 | M |
| C-07 | Marcar evento como atendido/completado | Estado y auditoría | P1 | S |
| C-08 | Vertical completo (DOCX §14): crear evento → calendario → recordatorio → bandeja → marcar atendido | Prueba E2E Playwright | P0 | M |

## E-05 · Familia pastoral (Fase 4)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| P-01 | Permiso propio `pastoral:*` | Rol sin permiso recibe 403 y no ve el ítem; aparecen **solo** en el calendario de quien tiene permiso | P0 | S |
| P-02 | CRUD de personas y fechas especiales (cumpleaños, aniversario, ministerio, reconocimiento) | Año opcional; cálculo de «N años» en backend; recurrencia anual; 29-feb según D-04 | P0 | M |
| P-03 | Recordatorios de fechas especiales | Reutiliza `reminder_rules`; probado sin duplicados | P0 | S |
| P-04 | Auditoría de consultas a familia pastoral | `pastoral.viewed` registrado | P1 | S |

## E-06 · Tareas (Fase 4)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| K-01 | CRUD de tareas con 5 estados, prioridad, categoría, responsable | Reglas de transición en backend; `completed_at` coherente | P0 | M |
| K-02 | Vista de lista con filtros (estado, responsable, prioridad, vencimiento) y búsqueda | Paginación en servidor | P0 | M |
| K-03 | Tablero Kanban con arrastrar y soltar | Mover = cambiar estado vía API; alternativa accesible por teclado/menú; optimista con reversión ante error | P0 | L |
| K-04 | Vencidas / próximas | Derivado en backend; coincide con el dashboard (US-02) | P0 | S |
| K-05 | Turnos de aseo/apertura/cierre como tareas con hora y responsable | Cubre US-03 con tareas puntuales; recurrencia automática → D-06 | P0 | S |
| K-06 | Aviso de asignación y de vencimiento | Notificación in-app idempotente | P1 | S |

## E-07 · Proyectos (Fase 5 — entregada; J-03 sin documentos, ver informe 14)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| J-01 | CRUD de proyectos (responsable, fechas, estado, objetivo, presupuesto/meta opcional) | Sin cifras precargadas; validación de fechas | P0 | M |
| J-02 | Actualizaciones (bitácora inmutable) | Cada una guarda `status_snapshot`; orden cronológico inverso | P0 | S |
| J-03 | Compromisos y documentos vinculados al proyecto | Vistas relacionadas; totales informativos calculados en backend | P0 | M |
| J-04 | (Condicional D-08) Actividades = tareas con `project_id` | Solo si se aprueba | P2 | S |

## E-08 · Finanzas administrativas (Fase 5 — entregada; N-05 diferida, ver informe 14)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| N-01 | CRUD de obligaciones (importe, vencimiento, referencia, proyecto) | `NUMERIC(14,2)`; importes como cadena en JSON; sin `float` | P1 | M |
| N-02 | Registrar pago parcial/total | Transaccional con bloqueo; rechaza exceso (D-09); saldo y estado derivados correctos (pruebas con parciales, exactos, anulados) | P1 | L |
| N-03 | Anular pago con motivo | Inmutabilidad; auditoría; saldo se recalcula | P1 | S |
| N-04 | Pantalla de finanzas: obligaciones, pagos, vencimientos, «informativo — no es contabilidad» | Totales claramente etiquetados | P1 | M |
| N-05 | Soportes (documentos) en obligación/pago | Subida/descarga con permisos | P1 | M |

## E-09 · Secretaría (Fase 5 — entregada; comprobantes diferidos, ver informe 14)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| S-01 | CRUD de facturas recurrentes (arriendo, servicios) | RRULE mensual validada | P1 | M |
| S-02 | Generación idempotente de periodos (`bill_occurrences`) | Ejecutar dos veces no duplica; horizonte configurable | P1 | M |
| S-03 | Facturas puntuales | `recurring_bill_id` nulo permitido | P1 | S |
| S-04 | Registro de valor facturado y pago con comprobante | «Valor por confirmar» hasta que se registre; US-05 | P1 | M |
| S-05 | Alertas de vencimiento | Offsets por iglesia; aparecen en dashboard y bandeja | P1 | S |

## E-10 · Reuniones y actas (Fase 6 — entregada, ver informe 15)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| M-01 | CRUD de reuniones con participantes, desarrollo y decisiones | Borrador/aprobada | P1 | M |
| M-02 | Acuerdos con responsable, fecha límite y seguimiento | US-06 | P1 | M |
| M-03 | Convertir acuerdo en tarea | Idempotente (`UNIQUE`); copia título/responsable/fecha; enlace bidireccional | P1 | S |

## E-11 · Notificaciones y worker (Fase 6; núcleo desde Fase 4 — W-05 y W-07 entregadas en la 6; W-03/W-04 diferidas por D-19)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| W-01 | Worker independiente con bucle, apagado ordenado y logs | Proceso aparte; no importa `app.api`; reinicia sin pérdida | P0 | M |
| W-02 | Bandeja in-app (listar, marcar leída, contador) | Solo del usuario/iglesia activa | P0 | M |
| W-03 | Outbox de notificaciones con reintentos y *backoff* (canal `email` deshabilitado en producción, D-01) | Estados `pending→sent/failed/dead`; `SKIP LOCKED`; lease; reintento máximo configurable | P1 | L |
| W-04 | Adaptador de correo (SMTP/API) + plantillas en español | **P2 / diferido** (D-01): sin correo en producción; solo si se obtiene dominio. Mailpit en desarrollo | P2 | M |
| W-05 | Preferencias de notificación por usuario | Respetadas por el worker | P1 | S |
| W-06 | Pruebas de duplicados y reintentos | Doble ejecución concurrente ⇒ 1 aviso; fallo de proveedor ⇒ reintento; `dead` visible | P0 | M |
| W-07 | Limpieza periódica (sesiones, tokens, intentos) | Idempotente | P1 | S |

## E-12 · Documentos (Fases 5–6)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| DOC-01 | Subida con validación (tamaño, extensión, MIME por contenido) | Rechazo con mensaje claro; clave de objeto con tenant | P1 | M |
| DOC-02 | Descarga autorizada vía backend | Permiso sobre la entidad vinculada; A no descarga de B (prueba) | P1 | M |
| DOC-03 | Biblioteca de documentos (sidebar) con filtro por entidad | Lista solo documentos accesibles | P1 | M |
| DOC-04 | Borrado lógico + purga por retención | Política documentada | P2 | S |

## E-13 · Configuración (Fase 6 — entregada, ver informe 15)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| G-01 | Datos de la iglesia, zona horaria, hora de recordatorios, offsets de vencimiento | Solo `church_admin` | P1 | S |
| G-02 | Gestión de usuarios y roles de la iglesia | Invitar, cambiar rol, revocar; invariante «≥ 1 admin» | P1 | M |
| G-03 | Categorías (crear/archivar) | Semillas no borrables | P1 | S |

## E-14 · Pruebas, seguridad y despliegue (Fase 7)

| ID | Historia | Criterios de aceptación | Prio | Tam. |
|----|----------|------------------------|:----:|:----:|
| Z-01 | E2E Playwright de flujos principales (desktop + móvil) | Login, evento+recordatorio, Kanban, pago parcial, factura, acta→tarea | P0 | L |
| Z-02 | Revisión de seguridad (OWASP ASVS nivel 2 como guía), dependencias y secretos | Informe con hallazgos corregidos o aceptados | P0 | M |
| Z-03 | Railway: 4 servicios, variables, health checks, migración previa al despliegue | Despliegue en *staging* reproducible desde cero con `docs/runbooks/` | P0 | L |
| Z-04 | Backups y **prueba de restauración documentada** | Restauración a un servicio nuevo verificada | P0 | M |
| Z-05 | Observabilidad mínima y alertas básicas | Logs consultables; alerta de salud caída | P1 | S |
| Z-06 | Manual de uso de Secretaría y runbooks | Entregables en `docs/` | P1 | M |

## Post-MVP (P2, fuera de este alcance)

Recurrencia de tareas (turnos automáticos) · «editar solo esta ocurrencia / esta y siguientes» · WhatsApp · exportaciones (CSV/PDF) ·
importación de datos · onboarding autoservicio de iglesias · 2FA · reportes · adjuntos con antivirus.
