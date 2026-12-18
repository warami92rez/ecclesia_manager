/**
 * Fechas y horas en la zona horaria de la iglesia (p. ej. America/Bogota).
 * El navegador de quien usa la aplicación puede estar en otra zona: toda hora que se captura o se muestra
 * se interpreta en la zona de la iglesia, y al API siempre viaja un instante con zona (UTC).
 * Aquí NO hay lógica de recurrencia: las ocurrencias las calcula únicamente el backend (ADR-0009).
 */

const LOCAL_DATETIME = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/;
const LOCAL_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;

type Parts = { y: number; mo: number; d: number; h: number; mi: number };

function partsAt(instant: Date, timeZone: string): Parts {
  const out: Record<string, number> = {};
  for (const p of new Intl.DateTimeFormat("en-CA", {
    timeZone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).formatToParts(instant)) {
    if (p.type !== "literal") out[p.type] = Number(p.value);
  }
  return { y: out.year!, mo: out.month!, d: out.day!, h: out.hour!, mi: out.minute! };
}

const pad = (n: number, width = 2) => String(n).padStart(width, "0");

/** Desfase de la zona respecto de UTC (minutos) en ese instante. */
export function zoneOffsetMinutes(instant: Date, timeZone: string): number {
  const p = partsAt(instant, timeZone);
  const asUtc = Date.UTC(p.y, p.mo - 1, p.d, p.h, p.mi);
  return Math.round((asUtc - Math.floor(instant.getTime() / 60000) * 60000) / 60000);
}

/** `YYYY-MM-DDTHH:mm` (hora de pared de la iglesia) → instante ISO en UTC. `null` si el texto no es válido. */
export function localToIso(local: string, timeZone: string): string | null {
  const m = LOCAL_DATETIME.exec(local);
  if (!m) return null;
  const [y, mo, d, h, mi] = m.slice(1).map(Number) as [number, number, number, number, number];
  const naive = Date.UTC(y, mo - 1, d, h, mi);
  let utc = naive - zoneOffsetMinutes(new Date(naive), timeZone) * 60000;
  utc = naive - zoneOffsetMinutes(new Date(utc), timeZone) * 60000; // corrige cambios de horario
  const result = new Date(utc);
  return Number.isNaN(result.getTime()) ? null : result.toISOString();
}

/** Medianoche de esa fecha `YYYY-MM-DD` en la zona de la iglesia → ISO UTC. */
export function dateToIso(date: string, timeZone: string): string | null {
  return LOCAL_DATE.test(date) ? localToIso(`${date}T00:00`, timeZone) : null;
}

/** Instante → `YYYY-MM-DDTHH:mm` en la zona de la iglesia (para `<input type="datetime-local">`). */
export function isoToLocal(iso: string, timeZone: string): string {
  const p = partsAt(new Date(iso), timeZone);
  return `${pad(p.y, 4)}-${pad(p.mo)}-${pad(p.d)}T${pad(p.h)}:${pad(p.mi)}`;
}

/** Instante → `YYYY-MM-DD` en la zona de la iglesia (para `<input type="date">`). */
export function isoToDate(iso: string, timeZone: string): string {
  return isoToLocal(iso, timeZone).slice(0, 10);
}

/** Suma días a una fecha `YYYY-MM-DD` (calendario gregoriano, sin zonas). */
export function addDays(date: string, days: number): string {
  const m = LOCAL_DATE.exec(date);
  if (!m) return date;
  const t = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + days));
  return `${pad(t.getUTCFullYear(), 4)}-${pad(t.getUTCMonth() + 1)}-${pad(t.getUTCDate())}`;
}

/** Hoy (`YYYY-MM-DD`) en la zona de la iglesia. */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  return isoToDate(now.toISOString(), timeZone);
}

/** Fecha y hora legibles en español de Colombia, en la zona de la iglesia. */
export function formatDateTime(iso: string, timeZone: string, allDay = false): string {
  return new Intl.DateTimeFormat("es-CO", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    ...(allDay ? {} : { hour: "numeric", minute: "2-digit" }),
    timeZone,
  }).format(new Date(iso));
}
