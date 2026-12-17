# ADR-0009 — Fechas, zonas horarias y recurrencia

**Estado:** Propuesto

## Decisión
- Instantes en `timestamptz` (UTC). Fechas administrativas sin hora (vencimientos, periodos, cumpleaños) en `date`.
- Zona horaria **por iglesia** (`organizations.timezone`, inicial `America/Bogota`); cada evento copia la zona al crearse.
- Recurrencia como **RRULE RFC 5545** (texto) con `DTSTART = events.starts_at` interpretado en la zona del evento
  (hora de pared estable ante cambios de horario). Librería: `python-dateutil` (`rrule`) + `zoneinfo`. Se validan y acotan
  las reglas (frecuencias permitidas, `COUNT`/`UNTIL`, horizonte máximo de expansión, número máximo de ocurrencias por consulta).
- **La expansión de ocurrencias ocurre en el backend** (`GET /calendar/occurrences?from&to`). FullCalendar recibe eventos ya
  expandidos; no se usa su plugin de RRULE, para no duplicar lógica en TypeScript.
- Excepciones por ocurrencia en `event_exceptions` (MVP: cancelación).
- Fechas anuales (pastorales): `month/day` (+ año opcional); 29-feb según decisión D-04.
- Recordatorios: `fire_at` = (fecha local de la ocurrencia − `offset_days`) a `organizations.reminder_time` local → UTC.
- **Reloj inyectable** en servicios y worker; pruebas con casos de bisiestos, fin de mes, cambio de horario simulado
  (con otra zona) y series largas.

## Alternativas
- *Expandir en el frontend con `@fullcalendar/rrule`*: duplica lógica y no sirve al worker.
- *Materializar todas las ocurrencias en BD*: complica ediciones de serie; se descarta para el MVP.
- *Intervalos locales sin zona*: ambiguo con múltiples iglesias en distintas zonas.

## Consecuencias
La expansión se calcula en cada consulta de rango (bajo volumen, resultado acotado). Si creciera, se puede cachear o
materializar con una ventana móvil sin cambiar el contrato de la API.
