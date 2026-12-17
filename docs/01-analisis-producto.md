# 1. Análisis del producto

## 1.1 Problema y objetivo

Hoy los recordatorios, tareas y compromisos de la junta local viven en registros dispersos y
memoria. El secretario no tiene un lugar único donde ver **qué debe hacer, qué está pendiente,
qué fechas se acercan y qué compromisos requieren atención**.

**Objetivo del MVP:** un panel confiable, usado por Secretaría, que sustituya esos registros
manuales; construido sobre una arquitectura multi-tenant para que otras iglesias puedan
incorporarse sin rediseñar el núcleo.

**Criterios de éxito (del DOCX §1, confirmados):**

1. El secretario registra y consulta eventos, tareas y proyectos desde una sola aplicación.
2. Eventos recurrentes y recordatorios se configuran y se ven en el calendario.
3. Cada proyecto tiene responsable, fechas, estado y seguimiento documentado.
4. Pagos y compromisos se registran con trazabilidad y soportes, sin confundirlos con contabilidad.
5. La información de una iglesia no puede ser consultada por otra (verificado con pruebas automáticas).
6. Funciona en escritorio, tableta y móvil mediante navegador.

## 1.2 Principios rectores

| Principio | Consecuencia práctica |
|-----------|----------------------|
| Aislamiento de datos ante todo | `organization_id` en todo; RLS; FKs compuestas; pruebas de fuga entre tenants |
| Lógica en el backend | Saldos, vencimientos, recurrencias, permisos: nunca en React |
| Datos reales o estado vacío | Sin cifras de ejemplo. Un dashboard vacío muestra «sin registros», no datos inventados |
| No inventar alcance | Todo lo no pedido queda en «fuera del MVP» o en decisiones pendientes |
| Privacidad pastoral | Datos de familia pastoral separados, con permiso propio, sin métricas espirituales |
| Sin contabilidad | Las finanzas son registro administrativo de compromisos; los saldos son informativos |

## 1.3 Usuarios y roles

El **usuario operativo inicial es Secretaría**. El modelo ya contempla 7 roles:

| Rol | Naturaleza | Alcance previsto |
|-----|-----------|------------------|
| `platform_admin` | Atributo de la cuenta (`users.is_platform_admin`), **no** una membresía | Alta/suspensión de iglesias y soporte técnico. **Sin acceso a contenido privado** de una iglesia (ver ADR-0007) |
| `church_admin` | Membresía | Administra usuarios, configuración y todo el contenido de su iglesia |
| `secretary` | Membresía — **único rol con UI completa en el MVP** | Gestiona eventos, tareas, proyectos, compromisos, documentos y actas |
| `pastor` | Membresía (arquitectura lista; UI futura) | Lectura de dashboard/calendario/proyectos, familia pastoral |
| `treasurer` | Membresía (futuro) | Compromisos, pagos y soportes |
| `deacon` | Membresía (futuro) | Ver/actualizar solo tareas asignadas y calendarios compartidos |
| `viewer` | Membresía (futuro) | Lectura limitada (sin finanzas ni familia pastoral) |

### Matriz de permisos propuesta (a confirmar — ver decisión D-03)

`R` leer · `W` crear/editar · `—` sin acceso · `own` solo lo asignado a la persona

| Recurso | church_admin | secretary | pastor | treasurer | deacon | viewer |
|---------|:-----------:|:---------:|:------:|:---------:|:------:|:------:|
| Dashboard | R | R | R | R (parcial) | R (parcial) | R (parcial) |
| Eventos / calendario | W | W | R | R | R | R |
| Familia pastoral | W | W* | R | — | — | — |
| Tareas | W | W | R | R | own (W estado) | R |
| Proyectos y actualizaciones | W | W | R | R | — | R |
| Obligaciones y pagos | W | W | R | W | — | — |
| Secretaría (arriendo, servicios) | W | W | R | W | — | — |
| Reuniones y acuerdos | W | W | R | R | R | R |
| Documentos | según entidad a la que se vinculan | | | | | |
| Usuarios y configuración | W | — | — | — | — | — |
| Auditoría | R | — | — | — | — | — |

\* Que Secretaría pueda **editar** familia pastoral es una decisión sensible; el DOCX pide «acceso
restringido» pero también que Secretaría gestione recordatorios de esas fechas. Recomendación:
permiso propio `pastoral:read` / `pastoral:write` asignable por rol, con Secretaría habilitada por
defecto pero revocable por `church_admin`. Los permisos se evalúan **siempre en el backend**.

## 1.4 Alcance por módulo (MVP)

| # | Módulo | Capacidades confirmadas | Prio. | Notas de alcance |
|---|--------|------------------------|:----:|------------------|
| 1 | Dashboard | Eventos próximos, fechas especiales próximas, tareas pendientes y vencidas, proyectos activos, compromisos por vencer, servicios públicos pendientes, actividad reciente | P0 | Un endpoint `GET /dashboard/summary` agrega datos reales; indicadores aparecen según los módulos existan |
| 2 | Calendario | CRUD de eventos, únicos y recurrentes, categorías, responsable, recordatorios (30/14/7/1/mismo día), vistas mes/semana/agenda, zona horaria por iglesia | P0 | Cancelar una ocurrencia y cancelar la serie. «Editar solo esta ocurrencia» → ver D-07 |
| 3 | Familia pastoral | Cumpleaños, aniversario, años de ministerio, fechas especiales, reconocimientos, recurrencia anual, recordatorios | P0 | Tabla y permiso propios. Sin indicadores de rendimiento |
| 4 | Tareas | CRUD con categoría, responsable, inicio, límite, prioridad, estado, observaciones; lista y Kanban | P0 | 5 estados fijos; categorías configurables por iglesia |
| 5 | Proyectos | CRUD, responsable, fechas, estado, presupuesto/meta opcional, actualizaciones, compromisos y documentos vinculados | P0 | Los ejemplos (sillas, techo…) son **datos de la iglesia**, no semillas del sistema |
| 6 | Finanzas administrativas | Obligaciones, pagos parciales/totales, saldos, referencias, soportes | P1 | `NUMERIC(14,2)`, COP, saldos calculados en backend |
| 7 | Secretaría | Arriendo casa pastoral, servicios públicos, facturas, periodos, vencimientos, estados de pago, comprobantes | P1 | Factura recurrente → ocurrencias por periodo |
| 8 | Actas y acuerdos | Reunión, participantes, desarrollo, decisiones, acuerdos con responsable/fecha/seguimiento; acuerdo → tarea | P1 | Conversión idempotente (un acuerdo genera como máximo una tarea) |
| 9 | Notificaciones | Bandeja in-app, recordatorios programados, correo; worker independiente; outbox | P1 | WhatsApp fuera del MVP |
| 10 | Auditoría | Quién creó/modificó/consultó registros sensibles | P1 | Append-only |
| 11 | Auth y organización | Login, logout, recuperación de contraseña, gestión de sesiones, rutas protegidas | P0 | Argon2id; cookies HttpOnly/Secure/SameSite |
| 12 | Documentos | Subir/descargar/listar adjuntos vinculados a una entidad | P1 | Almacenamiento S3 privado |
| 13 | Configuración | Datos de la iglesia, zona horaria, usuarios/roles (church_admin), preferencias de notificación | P1 | UI mínima en MVP |

### Fuera del MVP (explícito)

Contabilidad de partida doble, conciliación, facturación electrónica, nómina · apps nativas ·
WhatsApp/SMS/push · portal de miembros · asistencia, diezmos/ofrendas por persona o perfiles
espirituales · integraciones bancarias/pasarelas/suscripciones · jerarquías distritales ·
**onboarding autoservicio de nuevas iglesias** (en el MVP las iglesias se crean por un comando
administrativo; el modelo ya lo soporta).

## 1.5 Requisitos no funcionales

| Área | Requisito |
|------|-----------|
| Seguridad | Argon2id; sesiones server-side en cookie HttpOnly+Secure+SameSite; CSRF; RBAC en cada endpoint; RLS; límite de intentos de login; cabeceras de seguridad; secretos solo en variables de entorno |
| Privacidad | Minimización de datos; familia pastoral aislada; sin listas de diezmo ni clasificaciones espirituales; auditoría de accesos sensibles |
| Integridad | UUID, FKs, CHECKs, FKs compuestas por tenant, transacciones en pagos y conversión acuerdo→tarea |
| Fiabilidad | Outbox idempotente, reintentos con backoff, backups de PostgreSQL con restauración probada |
| Usabilidad | Español (es-CO), responsive móvil/tablet/escritorio, estados vacíos útiles, errores comprensibles, accesibilidad AA razonable |
| Observabilidad | Logs JSON estructurados con `request_id`, health checks `/health/live` y `/health/ready` |
| Mantenibilidad | Monolito modular, capas separadas, tipos del frontend generados desde OpenAPI, ruff+mypy+eslint en CI |
| Rendimiento | Carga baja (una iglesia, decenas de usuarios): se prioriza corrección. Índices compuestos desde `organization_id` |

## 1.6 Historias de usuario (del DOCX) y su cobertura

| ID | Historia | Cubierta por (backlog) |
|----|----------|-----------------------|
| US-01 | Fecha especial anual con recordatorios | E-05 (familia pastoral), E-04 |
| US-02 | Tareas vencidas y próximas | E-06, E-03 |
| US-03 | Turnos de aseo (fecha, hora, responsable, estado) | E-06 (categoría «Aseo»); recurrencia de turnos → D-06 |
| US-04 | Seguimiento de proyecto | E-07 |
| US-05 | Registrar factura de servicio | E-09 |
| US-06 | Registrar acuerdo de reunión | E-10 |
| US-07 | Aislamiento entre iglesias | E-02 (transversal) |
| US-08 | Recordatorio recibido una sola vez | E-11 |

## 1.7 Supuestos

1. Una persona de Secretaría opera el sistema; el volumen de datos es pequeño.
2. La iglesia **no dispone por ahora** de un dominio propio (D-01): el correo saliente tendrá entregabilidad incierta y la recuperación de contraseña admite restablecimiento asistido.
3. Moneda única COP por iglesia en el MVP; el campo `currency` existe por diseño pero no hay conversión.
4. La UI está solo en español; no se construye infraestructura de i18n.
5. Los datos históricos (proyectos, saldos, fechas) los aporta y **verifica** la iglesia; el sistema
   no precarga ninguno.

## 1.8 Reconciliación DOCX vs prompt maestro

| Tema | DOCX | Prompt maestro | Resolución |
|------|------|----------------|------------|
| Roles | `secretary, pastor, treasurer, deacon, viewer` en el CHECK | Añade `platform_admin` y `church_admin` | Prompt. `platform_admin` va en `users`, no en `memberships` (ADR-0007) |
| Hash de contraseña | «Argon2id o bcrypt» | Argon2id | Argon2id (`argon2-cffi`) |
| Sidebar | 7 ítems | 10 ítems (añade Finanzas, Reuniones y actas, Documentos) | Prompt. Documentos requiere una pantalla de biblioteca de documentos (P1) |
| Estados de tarea | `open, in_progress, blocked, completed, cancelled` | Pendiente, En progreso, Bloqueada, Completada, Cancelada | Se usa `pending` en lugar de `open` para que coincida con «Pendiente» |
| Programador | «Worker / Railway Cron» | Worker independiente del servidor HTTP | Worker de ejecución continua (ADR-0010); sin Railway Cron |
| Recordatorios | Tabla `event_reminders` con `channel`, `recipient` | 30/14/7/1/mismo día; no duplicar | Tabla `reminder_rules` (compartida por eventos y fechas pastorales); canal y destinatarios se resuelven por preferencias (ADR-0010) |
| Documentos | `entity_type + entity_id` polimórfico | FKs íntegras entre organizaciones | Tabla `document_links` con FKs tipadas y CHECK «exactamente una» (ADR-0012) |
| Importes en pagos | `payments` solo de `obligations` | Servicios públicos con «estados de pago» | `payments` apunta a una obligación **o** a una ocurrencia de factura (ADR-0011) |
| `notifications` | Una sola tabla cola/outbox | Bandeja in-app + correo con reintentos | Dos tablas: `notifications` (bandeja) y `notification_deliveries` (outbox por canal) |
| Proyectos: «actividades» | Mencionadas en §2 | No listadas | **No se asumen.** Opción barata: `tasks.project_id` opcional → D-08 |
| Fase de piloto | Fase 6 «Piloto y estabilización» | Fase 7 «Pruebas y despliegue» | Prompt. El piloto con datos reales queda a cargo de la iglesia tras la Fase 7 |
| Auditoría | «Básica», P1 | Entidad `audit_logs` en el modelo | Entidad incluida; instrumentación en Fases 2, 5 y 6 |
| Estimación | 7–10 semanas de trabajo parcial | Sin plazos | No se prometen fechas; se da tamaño relativo por fase (doc 07) |
