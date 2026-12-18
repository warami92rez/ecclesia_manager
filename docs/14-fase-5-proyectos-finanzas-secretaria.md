# 14. Informe de la Fase 5 — Proyectos, finanzas y Secretaría

Fecha: 2026-12-18 · **Pendiente de aprobación de la persona responsable** · Rama: `claude/awesome-allen-h3fsp4` (no integrada a `master`). Cubre E-07 (J-01…J-04),
E-08 (N-01…N-04) y E-09 (S-01…S-05) del backlog. Ver [ADR-0011](adr/0011-dinero-saldos-pagos.md) y [ADR-0012](adr/0012-documentos-almacenamiento-privado.md).

## Decisiones aplicadas

| ID | Decisión |
|----|----------|
| D-08 | **Sí**: las «actividades» de un proyecto son tareas con `tasks.project_id` opcional (confirmado por usted). Un proyecto archivado no admite tareas nuevas |
| D-09 | Un pago que excede el saldo se **rechaza** (422 `payment_exceeds_balance`); tampoco se aceptan pagos con fecha futura ni mientras el valor de una factura es «por confirmar» |
| D-16 / N-05 / J-03 (archivos) | Se construyó todo **menos la subida de archivos** (comprobantes y documentos): queda diferida hasta que usted decida el almacenamiento y su costo (D-19, ADR-0012). Los pagos y facturas ya guardan referencia y notas |
| D-17 | El sistema no precarga cifras ni proyectos: todo lo ve vacío hasta que la iglesia lo registre |
| Nueva | Colores: el verde de «éxito» se oscureció de `#17794a` a `#126a40` porque el distintivo «Pagada» daba 4,4:1 (axe exige 4,5:1) |

## Qué funciona (verificado)

| Historia | Resultado | Evidencia |
|----------|-----------|-----------|
| J-01 Proyectos | ✅ | CRUD, archivar/restaurar, responsable, fechas validadas (límite ≥ inicio), meta o presupuesto opcional (tipo y valor van juntos), nombre único por iglesia entre proyectos no archivados |
| J-02 Novedades | ✅ | Bitácora inmutable con copia del estado (`status_snapshot`); publicar una novedad puede cambiar el estado del proyecto; orden cronológico inverso |
| J-03 Vistas relacionadas | ✅ parcial | Detalle con compromisos vinculados (comprometido / pagado / saldo, calculados en el backend, rotulados «informativo») y actividades (tareas). **Documentos vinculados: pendiente** (subida de archivos diferida) |
| J-04 Actividades = tareas | ✅ | `tasks.project_id`; filtro `?project_id=` en lista y tablero; columna «Proyecto» y selector en el formulario de tarea (solo con `projects:read`) |
| N-01 Obligaciones | ✅ | `NUMERIC(14,2)`, COP, importes como **cadena** en JSON (la API rechaza números JSON); sin `float` en ningún punto |
| N-02 Pagos | ✅ | Registro transaccional con bloqueo de la fila padre (`SELECT … FOR UPDATE`); prueba de concurrencia con 4 hilos: nunca se excede el saldo; saldo y estado (pendiente/parcial/pagada/vencida/cancelada) **derivados**, nada almacenado |
| N-03 Anulación | ✅ | Los pagos son inmutables (el rol de la aplicación solo puede actualizar `voided_*`); anular exige motivo; el saldo se recalcula; auditado |
| N-04 Pantalla de Finanzas | ✅ | Resumen (saldo por pagar, vencido, vencen en 7 días, pagado este mes), filtros, lista paginada en servidor, detalle con pagos; rótulo «Informativo — no es contabilidad» |
| N-05 Soportes | ⏸ Diferido | Ver D-16 |
| S-01 Facturas recurrentes | ✅ | Regla mensual validada (`FREQ=MONTHLY;BYMONTHDAY=n`, el día se ajusta al fin de mes: 31 → 28/29/30); pausar, reanudar, finalizar; valor esperado opcional |
| S-02 Generación idempotente | ✅ | Worker (`generate_bills`) crea los periodos dentro del horizonte (`BILL_GENERATION_HORIZON_DAYS`, 60 por defecto); `INSERT … ON CONFLICT` sobre el índice único parcial; ejecutar dos veces no duplica (pruebas y e2e con dos pasadas). Tope de 60 periodos por pasada y serie |
| S-03 Facturas puntuales | ✅ | `recurring_bill_id` nulo |
| S-04 Valor y pago | ✅ | «Por confirmar» hasta registrar el valor; sin valor no se puede pagar (422 `amount_unknown`); luego pago con las mismas reglas |
| S-05 Alertas | ✅ | Vencimientos `{7,1,0}` días: obligaciones → usuarios con `finance:write`; facturas → usuarios con `secretaria:write`; idempotentes; la bandeja oculta los avisos de un módulo a quien no puede leerlo; los avisos enlazan a `/finanzas` y `/secretaria` |
| Panel de inicio | ✅ | Los widgets «Proyectos activos», «Compromisos por vencer» y «Servicios y facturas pendientes» ya traen datos reales (ventana de 30 días) con contador de vencidos. Solo «Actividad reciente» sigue sin proveedor (Fase 6) |

### Permisos (matriz aplicada)

| Rol | Proyectos | Finanzas | Secretaría |
|-----|-----------|----------|------------|
| church_admin, secretary | leer/escribir | leer/escribir | leer/escribir |
| treasurer | leer | leer/escribir | leer/escribir |
| pastor | leer | leer | leer |
| viewer | leer | — | — |
| deacon | — | — | — |

### Resultados de las pruebas (ejecución final)

| Suite | Resultado |
|-------|-----------|
| Backend `pytest` (PostgreSQL 16 real, `REQUIRE_DB_TESTS=1`) | **425 pasan, 0 fallan** (+94 respecto de la Fase 4); repetido dos veces seguidas |
| Backend `ruff check` / `ruff format --check` / `mypy --strict` (129 archivos) | Sin errores |
| Frontend `eslint` / `tsc --noEmit` / `prettier --check` / `next build` | Sin errores |
| Frontend `vitest` | **201 pasan** (25 archivos) |
| Contrato `openapi.json` / `api.d.ts` | Regenerado; sin diferencias pendientes |
| Playwright e2e (API real + PostgreSQL real + Next de producción) | **74 pasan, 20 omitidas por diseño** (las que crean datos corren solo en escritorio) en la suite completa; las 5 nuevas de la Fase 5 pasan en escritorio |
| axe-core (WCAG 2.0/2.1 A y AA) | 0 violaciones en `/proyectos`, `/finanzas`, `/secretaria` (escritorio y móvil, con datos) y en los diálogos de detalle |
| Sin desbordes horizontales | 375, 768 y 1280 px en las 3 pantallas nuevas |
| Migración `0004` | Aplicada sobre una base ya existente en `0003`; ciclo `upgrade`/`downgrade` probado |
| Aislamiento entre iglesias | 15 pruebas nuevas (proyectos, obligaciones, pagos, series, facturas, avisos) |
| Revisión visual | Capturas de las 3 pantallas y del detalle revisadas (375 y 1280 px) |

El e2e vertical cubre: crear proyecto → publicar novedad → crear tarea vinculada → crear obligación → pago parcial → intento de exceso rechazado → anulación con motivo y saldo
restaurado → serie de facturas → pasada del worker (dos veces) → «por confirmar» → valor → pago → factura puntual → panel de inicio → rol de solo lectura sin acceso a finanzas ni Secretaría.

## Defectos encontrados y corregidos durante la fase

1. **Entrada del importe en OpenAPI:** el esquema decía `string | number`; ahora la entrada se declara solo como cadena (coincide con lo que valida el servidor).
2. **Detalle de proyecto sin nombre:** el diálogo no mostraba cuál proyecto era; ahora lo encabeza. Lo halló la prueba e2e.
3. **Resumen de Finanzas con lista de definición inválida** (axe `definition-list`/`dlitem`): pasó a un grupo con párrafos.
4. **Contraste del distintivo «Pagada»** 4,4:1 → color de éxito oscurecido (ver arriba).
5. **Worker:** `generate_bills` leía la configuración global y no era comprobable; se pasó a `build_jobs(settings)`.
6. **Pruebas de concurrencia:** abrir un `TestClient` con *lifespan* por hilo filtraba conexiones; ahora los hilos comparten la aplicación.
7. **Orden de proyectos:** los archivados salían primero; ahora van al final.
8. **Prueba de alertas:** la tesorería también recibe alertas de Secretaría (tiene `secretaria:write`); la prueba usa un rol sin ese permiso.

## Desviaciones del diseño de la Fase 0 (doc 04)

- `bill_occurrences.created_by` admite `NULL`: así se marcan las facturas generadas por el worker.
- `bill_occurrences` copia `provider` y `category_id` de la serie (o los lleva si es puntual) para que cada factura sea autosuficiente y filtrable.
- `ck_*_currency`: solo COP en proyectos, obligaciones, series, facturas y pagos (ADR-0011).
- `payments`: el rol de la aplicación tiene `SELECT`, `INSERT` y `UPDATE (voided_at, voided_by, void_reason)`; sin `DELETE`. Obligaciones, series y facturas tampoco se pueden borrar (solo cancelar).
- Los permisos del worker sobre estas tablas son mínimos: lee obligaciones, series y pagos; lee e inserta facturas; no toca proyectos.

## Archivos principales

Backend: `alembic/versions/0004_*`, `models/{projects,finance}.py`, `core/billing.py`, `schemas/{money,projects,finance,secretaria}.py`, `repositories/{balances,projects,finance,bills}.py`,
`services/{payments,projects,finance,bills,reminders}.py`, `api/v1/{projects,finance,secretaria}.py`, `workers/jobs.py`. Pruebas: `tests/unit/test_billing.py`, `tests/integration/test_{finance,projects,bills}.py`,
`tests/security/test_tenant_isolation_phase5.py`.
Frontend: `features/{projects,finance,secretaria}/`, `lib/money.ts`, páginas `/proyectos`, `/finanzas`, `/secretaria`. E2E: `e2e/fase5.spec.ts`, `e2e/fase5-layout.spec.ts`.

## Lo que falta o no está verificado (honesto)

- ⏸ **Subida de archivos** (comprobantes N-05, documentos J-03): no está construida; necesita su decisión sobre almacenamiento y costo.
- ⚠ **El worker sigue sin estar desplegado en Railway.** Ahora además genera las facturas de las series: **en producción no aparecerán las facturas mensuales ni las alertas** hasta que exista un
  servicio worker o una tarea programada con `python -m app.workers.main --once` (costo de recursos: decisión suya, D-19). Las facturas puntuales, obligaciones y pagos funcionan sin worker.
- **Desplegar a producción** implica integrar a `master` (Railway redespliega y aplica la migración `0004`). No se ha hecho.
- **Pagos en otra moneda, intereses, mora, abonos que superan el saldo («saldo a favor») y conciliación bancaria:** fuera de alcance, no implementados.
- Los totales de un proyecto solo suman obligaciones vinculadas; lo no registrado no se infiere.
- **Zona horaria / fin de mes:** el ajuste del día 29–31 está probado con unitarias; no hay verificación con un mes real de producción.
- **Pantallas táctiles reales:** no probadas en un dispositivo físico (se emuló Pixel 7).
- **Rendimiento con miles de facturas:** solo se probaron los topes (60 periodos por pasada).
- Correo/WhatsApp: no integrados (D-01, D-18, D-19). Configuración de iglesia (hora de aviso, desplazamientos de vencimiento): sigue por base de datos hasta la Fase 6/7.

## Decisiones que quedan para usted

1. **¿Aprueba la Fase 5?** (puerta de salida, doc 07 §7.3). Si la aprueba, sigue la Fase 6 (actas, acuerdos y notificaciones).
2. **Almacenamiento de archivos** (comprobantes y documentos): ¿bucket de Railway (costo) o seguir sin archivos por ahora? ADR-0012.
3. **¿Despliego un worker en Railway?** (costo) — ahora también necesario para las facturas recurrentes.
4. ¿Integro la Fase 4 y la 5 a `master` (redespliega y migra producción) para que las pruebe?
5. Pendientes anteriores: correo de Secretaría y persona que recupera la cuenta (D-02); D-10 (staging) antes de la Fase 7.
