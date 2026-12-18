# ADR-0010 — Notificaciones: outbox, idempotencia y worker

**Estado:** Propuesto *(prompt: worker independiente, outbox o equivalente, idempotencia y reintentos)*

## Decisión
- **Worker de ejecución continua** (servicio Railway propio): bucle cada ~60 s; apagado ordenado; sin puerto público.
  No se usa Railway Cron (menos control de concurrencia/reintentos y de pruebas).
- **Dos etapas, ambas idempotentes:**
  1. *Generación:* por cada iglesia activa (contexto RLS fijado), se calculan los avisos cuyo `fire_at ≤ ahora` y se insertan
     en `notifications` con `dedupe_key` y `ON CONFLICT (organization_id, dedupe_key) DO NOTHING`. Se ignoran disparos
     anteriores a `reminder_rules.created_at` y de ocurrencias ya pasadas. Para cada canal habilitado se crea una fila en
     `notification_deliveries` (**outbox**) en la **misma transacción**.
  2. *Entrega:* se reclaman lotes `status IN ('pending','failed') AND next_attempt_at <= ahora` con
     `FOR UPDATE SKIP LOCKED`, se marca `sending` con `locked_until` (lease) y se confirma antes de llamar al proveedor;
     tras el envío se marca `sent` o, si falla, `failed` con *backoff* exponencial; tras N intentos pasa a `dead`
     (visible para revisión). Los `sending` con lease vencido se recuperan.
- **Clave de idempotencia:** `type:rule_id:occurrence_date:offset:recipient_membership_id`.
- **Semántica de entrega:** *al menos una vez*. Un correo podría duplicarse solo si el proceso cae entre el envío y la
  confirmación; se registra `provider_message_id` y se documenta.
- **Canales:** bandeja in-app (la propia fila de `notifications`) — **único canal activo en producción** (decisión D-01/D-18: sin correo ni WhatsApp por ahora). `email` queda modelado pero deshabilitado por configuración; WhatsApp: futuro (nuevo valor de `channel`), solo si resulta gratuito.
- **Contenido mínimo:** títulos y enlaces; sin volcar descripciones, actas ni importes en correos.
- **Escalabilidad:** varias réplicas son seguras (`SKIP LOCKED`); en el MVP, una.
- Las mismas piezas generan alertas de **vencimiento** (facturas, obligaciones, tareas) y generan periodos de facturas
  recurrentes (`bill_occurrences`) de forma idempotente.

## Alternativas
- *Celery/Redis*: infraestructura adicional sin necesidad.
- *Enviar correo dentro de la petición HTTP*: pierde mensajes ante fallos y bloquea al usuario.
- *Programar un job por recordatorio*: más estado que mantener; el cálculo por ventana es más simple y reproducible.

## Consecuencias
(+) Reproducible y comprobable con reloj inyectable; (+) sin dependencias nuevas. (−) Consulta periódica de reglas por
iglesia (volumen pequeño); si crece, se indexa por `next_fire_at` calculado.

## Estado tras la Fase 4
Implementado el núcleo: tabla `notifications` (bandeja in-app, `dedupe_key` único, `ON CONFLICT DO NOTHING`), worker con una pasada por iglesia en su propia transacción con contexto de tenant (RLS) y `--once`. **Sin** outbox de correo ni reintentos todavía (canal de correo diferido: D-01/D-19; llega con la Fase 6 si se aprueba). El rol `ipuc_app` solo puede insertar, leer y marcar `read_at`; no puede borrar ni reescribir avisos. El worker no está desplegado en Railway.
