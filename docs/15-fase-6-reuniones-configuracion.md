# 15. Informe de la Fase 6 — Reuniones, actas, acuerdos y configuración

Fecha: 2026-12-19 · **Aprobada por la persona responsable el 2026-12-19** (incluye D-20…D-24) · Rama: `claude/awesome-allen-h3fsp4` (no integrada a `master`; producción sigue en la Fase 5).
Cubre M-01…M-03 (E-10), G-01…G-03 (E-13), W-05 y W-07 (E-11) y el widget «Actividad reciente». Ver [ADR-0020](adr/0020-administracion-de-personas-y-configuracion.md).

## Decisiones tomadas por mí (para que las confirme o corrija)

El prompt maestro llama a esta fase «Actas y notificaciones». Antes de empezar no le consulté el alcance exacto; apliqué estas decisiones, todas reversibles:

| ID | Decisión |
|----|----------|
| D-20 | **Alcance de la fase:** actas y acuerdos (M-01…M-03) + Configuración (G-01…G-03) + preferencias de avisos (W-05) + limpieza (W-07) + widget de actividad reciente. |
| D-21 | **Diferidos por la regla de costo D-19:** outbox con reintentos y adaptador de correo (W-03, W-04) —no hay canal de correo, así que una outbox no tendría a quién entregar—; y la **subida de archivos / documentos** (sigue pendiente su decisión de almacenamiento, ADR-0012). No se creó aviso al responsable de un acuerdo (haría falta un tipo de aviso nuevo; se puede añadir si lo quiere). |
| D-22 | **Las actas y los acuerdos no se borran.** Un acta aprobada es inmutable (la base lo impone con un disparador); se puede **reabrir** para corregir (queda auditado quién y cuándo). El seguimiento de un acuerdo es una bitácora inmutable. La auditoría **nunca** guarda el contenido de un acta. |
| D-23 | **La zona horaria de la iglesia no se edita** desde la interfaz (mover la zona alteraría las horas ya guardadas). Se deja por CLI/base de datos. |
| D-24 | **Invitar = crear la cuenta + enlace de un solo uso** (sin correo). Mismo mecanismo ya aprobado para el restablecimiento asistido. |

## Qué funciona (verificado)

| Historia | Resultado | Evidencia |
|----------|-----------|-----------|
| M-01 Actas | ✅ | Crear/editar borrador con asistentes (miembros y personas sin cuenta), desarrollo y decisiones; **aprobar** bloquea la edición (API 409 `meeting_approved` y disparador en la base); **reabrir** la devuelve a borrador; auditoría de cada paso. Lista con filtros (estado, texto) y paginación en servidor |
| M-02 Acuerdos | ✅ | Responsable, fecha límite y estados (pendiente, en curso, cumplido, cancelado); «atrasado» se **deriva** de la fecha; seguimiento con cambio de estado opcional; lista global con filtros (estado, atrasados, responsable, acta, texto) |
| M-03 Acuerdo → tarea | ✅ | Idempotente (índice único parcial `tasks.source_agreement_id`; probado con 4 hilos concurrentes: una sola tarea); copia título, detalle, responsable (si sigue activo) y fecha límite (23:59 hora de la iglesia); enlace en ambos sentidos (la tarea muestra «Acuerdo: …»); un acuerdo cumplido/cancelado no se convierte (409) |
| G-01 Datos de la iglesia | ✅ | Nombre, nombre corto, ciudad, hora de los avisos y días de anticipación (1–6 valores, 0–60) editables solo por `church_admin`; la base limita las columnas editables (`GRANT UPDATE (…)`) |
| G-02 Personas | ✅ | Listar, invitar (enlace de un solo uso que sirve una vez y se muestra una vez), cambiar rol, quitar/devolver acceso, generar enlace de acceso; **invariante «≥ 1 administración activa» en la base** (disparador + candado); nadie se quita el acceso a sí mismo; quien pierde el acceso recibe 403 al instante |
| G-03 Categorías | ✅ | Crear, renombrar, recolorear, archivar/restaurar por tipo (eventos, tareas, facturas); nombre único sin distinguir mayúsculas; las categorías del sistema no se renombran ni se archivan; las archivadas dejan de ofrecerse y lo ya registrado las conserva |
| W-05 Preferencias | ✅ | «Mis avisos»: cada persona silencia tipos de aviso; el generador no inserta el aviso silenciado y sí los de las demás personas (prueba) |
| W-07 Limpieza | ✅ | El worker llama a `purge_auth_data` (sesiones vencidas/revocadas, enlaces vencidos, intentos antiguos); idempotente (prueba) |
| Actividad reciente | ✅ | Widget del inicio para quien tiene `audit:read` (administración): solo acciones de una lista blanca con texto fijo; **excluye lecturas y familia pastoral**; no incluye contenido de registros |
| Pruebas de privacidad | ✅ | Ningún secreto ni enlace llega a la bitácora; el contenido del acta no se audita |

### Permisos aplicados

| Rol | Reuniones y acuerdos | Configuración |
|-----|----------------------|---------------|
| church_admin, secretary | leer/escribir (convertir en tarea requiere además `tasks:write`) | Solo `church_admin` ve Iglesia, Categorías y Personas |
| treasurer, pastor, viewer, deacon | leer | Solo «Mis avisos» |

### Resultados de las pruebas (ejecución final)

| Suite | Resultado |
|-------|-----------|
| Backend `pytest` (PostgreSQL 16 real) | **485 pasan, 0 fallan** (+60 respecto de la Fase 5: 16 reuniones, 28 configuración, 16 de seguridad) |
| Backend `ruff check` / `ruff format --check` / `mypy` (141 archivos) | Sin errores |
| Frontend `eslint` / `tsc --noEmit` / `prettier --check` / `next build` | Sin errores |
| Frontend `vitest` | **217 pasan** (27 archivos) |
| Playwright e2e (API real + PostgreSQL real + Next de producción) | **95 pasan, 25 omitidas por diseño** (las que crean datos corren solo en escritorio) |
| axe-core (WCAG 2.0/2.1 A y AA) | 0 violaciones en `/reuniones` y `/configuracion` (cuatro pestañas), escritorio y móvil, y tras el flujo completo |
| Sin desbordes horizontales | 375, 768 y 1280 px en las dos pantallas nuevas |
| Migración `0005` | Aplicada sobre una base en `0004`; ciclo `downgrade`/`upgrade` probado en la base de desarrollo |
| Aislamiento entre iglesias | 16 pruebas nuevas: RLS por tabla, claves foráneas compuestas, ajustes y membresías de otra iglesia, `admin_invite_user` |

El e2e vertical cubre: crear acta → asistentes → acuerdo → seguimiento con cambio de estado → convertir en tarea (y verla en Tareas) → aprobar (sin «Editar») → reabrir; un rol de consulta que ve pero no escribe; «Mis avisos»; la administración edita la iglesia (validación y guardado), crea y archiva una categoría, **invita a una persona que abre el enlace, elige su contraseña, ingresa y no puede reutilizar el enlace**, y le quita el acceso; y el widget de actividad.

## Defectos encontrados y corregidos durante la fase

1. **Pruebas dependientes de la hora del día (ya existentes):** las pruebas de finanzas, facturas y proyectos calculaban «hoy» con la zona del sistema (UTC) mientras la aplicación usa la de la iglesia (Bogotá); entre las 00:00 y las 05:00 UTC fallaban 19 pruebas con «pago futuro». Ahora usan `tests/support.local_today()`. **No era un defecto de la aplicación.**
2. **Etiquetas accesibles** (axe `label-content-name-mismatch`): «Quitar el acceso a X» no contenía el texto visible «Quitar acceso»; se corrigió.
3. **Pruebas que revocaban al único administrador:** el nuevo disparador las rechaza (correcto); la prueba de sesión usa ahora una secretaría.
4. Un test de privilegios que esperaba rechazar `UPDATE memberships SET role` se actualizó: rol y estado ahora sí son editables por diseño; `user_id`/`organization_id` siguen protegidos (probado).

## Desviaciones del diseño de la Fase 0 (doc 04)

- `memberships`: `ipuc_app` ahora puede `UPDATE (role, status)` (antes ninguna columna) y existe el disparador `memberships_keep_admin`.
- `organizations`: `UPDATE` de columnas concretas y `ck_organizations_due_offsets`.
- Nuevas tablas `meetings`, `meeting_participants`, `agreements`, `agreement_updates`, `notification_mutes`; nueva columna `tasks.source_agreement_id`; nueva función `admin_invite_user` (ADR-0020).
- El worker no tiene acceso a actas ni acuerdos; solo puede leer `notification_mutes`.

## Archivos principales

Backend: `alembic/versions/0005_*`, `models/{meetings,notifications}.py`, `schemas/{meetings,admin}.py`, `repositories/{meetings,admin,notifications}.py`, `services/{meetings,admin,dashboard,tasks}.py`,
`api/v1/{meetings,settings}.py`, `workers/jobs.py`. Pruebas: `tests/integration/test_{meetings,admin}.py`, `tests/security/test_tenant_isolation_phase6.py`.
Frontend: `features/{meetings,settings}/`, `components/shared/tabs.tsx`, páginas `/reuniones`, `/configuracion`. E2E: `e2e/fase6.spec.ts`, `e2e/fase6-layout.spec.ts`.

## Lo que falta o no está verificado (honesto)

- ⏸ **Correo, outbox y reintentos (W-03/W-04):** no construidos (D-19). Los avisos son solo de bandeja.
- ⏸ **Documentos y archivos adjuntos** (E-12): siguen pendientes de su decisión de almacenamiento.
- ⚠ **Producción sigue en la Fase 5.** Integrar a `master` aplicará la migración `0005` (que crea una función `SECURITY DEFINER` y concede `UPDATE` de columnas concretas) y redesplegará. No se ha probado sobre datos reales de producción.
- ⚠ **El worker sigue sin estar desplegado en Railway:** tampoco correrá la limpieza (los intentos de ingreso y sesiones vencidas se acumulan hasta entonces) ni las facturas/alertas. Decisión de costo suya (D-19).
- **Exportar o imprimir un acta (PDF):** no está construido ni figuraba como historia del backlog.
- **Aviso al responsable de un acuerdo:** no existe (no hay tipo de aviso para ello); el responsable ve sus acuerdos en la lista y, si convierte en tarea, recibe el aviso de tarea asignada.
- **Quitar el acceso no cierra la sesión del navegador:** la persona queda con una cookie sin membresía activa y recibe 403 en todo; no se probó el comportamiento de la pantalla en ese estado más allá de las pruebas de API.
- **Concurrencia entre dos administradores** que se degradan a la vez: cubierta por el candado y el disparador en la base, pero probada con una sola conexión (no con carrera real).
- **Pantallas táctiles reales:** no probadas en un dispositivo físico (se emuló Pixel 7).
- **Plataforma:** el alta de iglesias y de `platform_admin` sigue siendo por CLI.

## Decisiones que quedan para usted

1. **¿Aprueba la Fase 6?** (puerta de salida). Si la aprueba, sigue la Fase 7 (pruebas finales y despliegue).
2. **¿Confirma o corrige** D-20…D-24 (alcance, diferidos, inmutabilidad de actas, zona horaria no editable, invitación por enlace)?
3. **¿Integro la Fase 6 a `master`** (redespliega y migra producción) para que la pruebe?
4. **¿Despliego un worker?** (costo) — ahora también limpia sesiones e intentos; sin él, las facturas recurrentes y los avisos no se generan en producción.
5. Pendientes anteriores: almacenamiento de archivos (ADR-0012), D-02 (correo de Secretaría), D-10 (staging) antes de la Fase 7.
