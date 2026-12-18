# 13. Informe de la Fase 4 — Calendario, familia pastoral y tareas

Fecha: 2026-12-18 · **Aprobada por la persona responsable el 2026-12-18** · Rama: `claude/awesome-allen-h3fsp4`. Cubre E-04 (C-01…C-08), E-05 (P-01…P-04), E-06 (K-01…K-06) y el núcleo
de E-11 (W-01, W-02) del backlog. Ver también [ADR-0009](adr/0009-fechas-zonas-horarias-recurrencia.md),
[ADR-0010](adr/0010-outbox-notificaciones-worker.md) y [ADR-0018](adr/0018-privacidad-familia-pastoral.md).

## Decisiones tomadas (con sus valores recomendados, aprobados al iniciar la fase)

| ID | Decisión aplicada |
|----|-------------------|
| D-04 | Una fecha del 29 de febrero se celebra el 28 en años no bisiestos |
| D-05 | Avisos de eventos: responsable ∪ usuarios con rol `secretary`; fechas especiales: solo roles con `pastoral:read`; vencimiento de tareas `{7,1,0}` días (`organizations.due_alert_offsets`) |
| D-06 | Turnos de aseo/apertura/cierre = tareas puntuales creadas a mano (sin recurrencia de tareas) |
| D-07 | De un evento que se repite solo se puede **cancelar una ocurrencia** o **editar/cancelar toda la serie** |
| D-11 | Categorías semilla aceptadas (eventos: Culto, Reunión, Actividad especial, Otro) |
| D-12 | Worker mínimo y bandeja in-app entran en la Fase 4 (ajuste de secuencia del doc 07 §7.1) |
| Nueva | FullCalendar **6.1.22** y no 7.x: la 7.x cambia de arquitectura (paquete `@full-ui/headless-calendar`, polyfill `temporal-polyfill`) y sus plugins siguen en 6.x. Se fija la línea estable 6.1.22 con versiones exactas. Corrige lo anotado en el spike F-07 |

## Qué funciona (verificado)

| Historia | Resultado | Evidencia |
|----------|-----------|-----------|
| C-01 Eventos únicos | ✅ | CRUD, cancelar, completar y reabrir; horas siempre en la zona de la iglesia; 31 pruebas de integración de calendario |
| C-02 Recurrencia | ✅ | RRULE acotado (semanal/mensual/anual, intervalo ≤12, `UNTIL` ≤10 años, `COUNT` ≤1000); expansión **solo en el backend**, por rango ≤366 días y ≤2000 ocurrencias; 37 pruebas unitarias (bisiestos, fin de mes, 5.º día de la semana → último, ida y vuelta) |
| C-03 Vistas | ✅ | FullCalendar solo dibuja (mes, semana, agenda; filtro por categoría). Se usa `timeZone="UTC"` con horas «de pared» de la iglesia para que lo mostrado no dependa de la zona del navegador. En móvil abre en Agenda |
| C-04 Formulario | ✅ | React Hook Form + Zod; errores por campo; conversión ida y vuelta probada (14 pruebas) |
| C-05/C-06 Avisos 30/14/7/1/0 | ✅ | Idempotencia por `dedupe_key` único + `ON CONFLICT DO NOTHING`; no se disparan avisos anteriores a la creación de la regla ni de ocurrencias ya iniciadas; 21 pruebas, incluida la doble ejecución |
| C-07 Marcar como realizado | ✅ | Solo eventos que no se repiten; auditado |
| C-08 Vertical | ✅ | Playwright: crear evento → calendario → pasada del worker → bandeja → marcar leído → ir al calendario |
| P-01…P-04 Familia pastoral | ✅ | Permiso propio `pastoral:*`; sin campos de desempeño/asistencia/notas; lectura auditada (`pastoral.viewed`); 29-feb; año opcional; aparece en el calendario y el panel **solo** con permiso y con contenido mínimo («N años»). El rol de consulta recibe 403 en API y aviso de acceso en la interfaz (e2e) |
| K-01…K-06 Tareas | ✅ | 5 estados con tabla de transiciones **en el backend**; lista con filtros, búsqueda y paginación en servidor; tablero Kanban con arrastre **y** selector de estado (teclado/lector/táctil), actualización optimista con reversión; vencidas derivadas en el backend y coherentes con el panel; el diácono solo ve y mueve las suyas |
| W-01/W-02 Worker y bandeja | ✅ (núcleo) | Worker con `--once`; bandeja con lista, marcar leída/todas y contador real en la campana (sin push ni correo: D-19). Avisos de fechas pastorales ocultos a quien no tiene `pastoral:read` |
| Panel de inicio | ✅ | Próximos eventos (14 días), fechas especiales (30 días), tareas abiertas/vencidas con datos reales; el resto sigue «no disponible» |

Además: `GET /api/v1/organization/settings` (solo lectura) entrega zona horaria y hora de aviso para que la interfaz capture y muestre las horas de la iglesia
sin suponerlas.

### Resultados de las pruebas (ejecución final)

| Suite | Resultado |
|-------|-----------|
| Backend `pytest` (PostgreSQL 16 real, `REQUIRE_DB_TESTS=1`) | **331 pasan, 0 fallan, 0 omitidas** (+159 respecto de la Fase 3) |
| Backend `ruff check` / `ruff format --check` / `mypy --strict` (109 archivos) | Sin errores |
| Frontend `eslint` / `tsc --noEmit` / `prettier --check` / `next build` | Sin errores |
| Frontend `vitest` | **168 pasan** (21 archivos) |
| Contrato `openapi.json` / `api.d.ts` | Regenerado; sin diferencias pendientes |
| Playwright e2e (API real + PostgreSQL real + Next de producción) | **69 pasan, 15 omitidas por diseño** (las pruebas que crean datos corren solo en escritorio), repetido 4 veces seguidas sin fallos |
| axe-core (WCAG 2.0/2.1 A y AA) | 0 violaciones en `/`, `/calendario`, `/tareas`, `/familia-pastoral`, `/notificaciones`, `/cuenta`, login y menú móvil, **con datos reales cargados** |
| Sin desbordes horizontales | 375, 768 y 1280 px en las 4 pantallas nuevas |
| Migración `0003` | Aplicada con éxito sobre una base ya existente en `0002` (además de las pruebas sobre base nueva) |
| Revisión visual (capturas a 375/768/1280) | Revisadas: calendario (mes y agenda), tablero y formulario |

## Defectos encontrados y corregidos durante la fase

1. **Fuga entre responsables (tareas):** un diácono que filtraba por otro responsable veía igualmente sus propias tareas (el alcance descartaba el filtro). Lo halló una prueba; el alcance ahora sustituye el filtro.
2. **Capas:** `schemas` importaba `services.recurrence`; el módulo pasó a `core/recurrence.py` (la prueba de arquitectura lo exigió).
3. **Bucle de renderizado en el calendario:** FullCalendar vuelve a informar el rango al redibujar y se encadenaban actualizaciones de estado; ahora solo se actualiza si el rango cambió.
4. **Accesibilidad de FullCalendar** (axe, 5 reglas): el enlace «+N más» (atributo ARIA no permitido), contraste de los días de otros meses, celdas con nombre accesible incompleto, botones con iconos sin texto y filas de la agenda sin elemento interactivo. Corregido con roles/estilos/texto; los títulos de la agenda son botones reales.
5. **Nombre accesible de «Marcar como leída»** no contenía el texto visible (WCAG 2.5.3).
6. **Prueba de esquema demasiado estricta:** el verificador de claves foráneas compuestas marcaba cualquier FK entre tablas con tenant; ahora exige `organization_id` en ambos lados (corrección legítima, no se relajó la regla).
7. **Arrastre en e2e intermitente** (1 de 3 veces con carga): el salto único del ratón no siempre inicia el arrastre HTML5; la prueba usa movimientos intermedios. La funcionalidad no cambió.

## Archivos principales

Backend: `alembic/versions/0003_*`, `models/{calendar,pastoral,tasks,notifications}.py`, `core/recurrence.py`, `schemas/{calendar,pastoral,tasks,notifications,lookups}.py`,
`repositories/*`, `services/{calendar,pastoral,tasks,notifications,reminders,lookups,dashboard}.py`, `api/v1/{calendar,pastoral,tasks,notifications,lookups}.py`,
`workers/{jobs,main}.py`. Pruebas: `tests/unit/test_recurrence.py`, `tests/integration/test_{calendar,pastoral,tasks,reminders,notifications,dashboard,worker}.py`,
`tests/security/test_tenant_isolation_phase4.py`.
Frontend: `features/{calendar,tasks,pastoral,notifications,lookups}/`, `lib/datetime.ts`, `components/ui/{select,textarea}.tsx`, páginas
`/calendario`, `/tareas`, `/familia-pastoral`, `/notificaciones`. E2E: `e2e/fase4.spec.ts`.

## Lo que falta o no está verificado (honesto)

- ⚠ **El worker no está desplegado en Railway.** El código y la bandeja están, pero **en producción no se generarán recordatorios** hasta que exista un servicio worker
  (o una tarea programada que ejecute `python -m app.workers.main --once`). Eso consume recursos del plan de Railway (costo) y requiere su decisión (D-19: nada con costo sin su visto bueno).
  Hasta entonces, el calendario, las tareas, la familia pastoral y los avisos por **asignación de tarea** (que se crean al instante) sí funcionan.
- **Desplegar esta fase a producción** implica integrar a `master` (Railway redespliega y aplica la migración `0003` automáticamente). No se ha hecho: se espera su aprobación.
- **Zona horaria con cambio de hora (DST):** probado en pruebas unitarias con zonas de ejemplo, pero la iglesia usa Bogotá (sin DST); no hay verificación en producción.
- **Docker/imagen del worker:** no se construyó la imagen (sin daemon de Docker en el entorno).
- **Arrastre en pantallas táctiles:** el arrastre HTML5 no funciona al tacto; la alternativa es el selector de estado de cada tarjeta (probada). No se probó en un dispositivo real.
- **Pruebas de carga y rendimiento** con muchas ocurrencias: solo se verificaron los topes (366 días, 2000 ocurrencias).
- **Hora de aviso** (`reminder_time`, 07:00 por defecto) y avisos de vencimiento solo se cambian hoy por base de datos; la pantalla de Configuración llega más adelante.
- Correo/WhatsApp: no integrados (D-01, D-18, D-19).
- Gráficas (U-06): siguen diferidas.

## Decisiones que quedan para usted

1. **¿Aprueba la Fase 4?** (puerta de salida, doc 07 §7.3).
2. **¿Despliego un worker en Railway?** (costo de recursos; alternativa: tarea programada cada hora con `--once`). Sin esto no hay recordatorios en producción.
3. ¿Integro esta fase a `master` ahora (redespliega Railway y migra la base de producción) para que pruebe el calendario y las tareas?
4. Pendientes anteriores: correo de Secretaría y persona que recupera la cuenta (D-02); D-08…D-10 antes de las fases 5 y 7.
