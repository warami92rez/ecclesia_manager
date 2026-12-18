import { z } from "zod";

import type { EventBody, EventDetail } from "@/features/calendar/api/use-calendar";
import { dateToIso, isoToLocal, localToIso } from "@/lib/datetime";

/** Anticipaciones de aviso que admite el backend (días antes del evento; 0 = el mismo día). */
export const REMINDER_CHOICES = [
  { value: 30, label: "30 días antes" },
  { value: 14, label: "14 días antes" },
  { value: 7, label: "7 días antes" },
  { value: 1, label: "1 día antes" },
  { value: 0, label: "El mismo día" },
] as const;

/** 0 = lunes … 6 = domingo, como en la API. */
export const WEEKDAYS = [
  { value: 0, short: "L", label: "lunes" },
  { value: 1, short: "M", label: "martes" },
  { value: 2, short: "X", label: "miércoles" },
  { value: 3, short: "J", label: "jueves" },
  { value: 4, short: "V", label: "viernes" },
  { value: 5, short: "S", label: "sábado" },
  { value: 6, short: "D", label: "domingo" },
] as const;

export const REPEAT_CHOICES = [
  { value: "none", label: "No se repite" },
  { value: "weekly", label: "Cada semana" },
  { value: "monthly", label: "Cada mes" },
  { value: "yearly", label: "Cada año" },
] as const;

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const TIME = /^\d{2}:\d{2}$/;

export const eventFormSchema = z
  .object({
    title: z.string().trim().min(1, "Escriba el título.").max(200, "Máximo 200 caracteres."),
    description: z.string().max(4000, "Máximo 4000 caracteres."),
    categoryId: z.string().min(1, "Elija una categoría."),
    allDay: z.boolean(),
    startDate: z.string().regex(DATE, "Elija la fecha de inicio."),
    startTime: z.string(),
    endDate: z.string(),
    endTime: z.string(),
    responsibleId: z.string(),
    repeat: z.enum(["none", "weekly", "monthly", "yearly"]),
    interval: z.string(),
    weekdays: z.array(z.number().int().min(0).max(6)),
    monthlyMode: z.enum(["month_day", "weekday_position"]),
    endMode: z.enum(["never", "until", "count"]),
    until: z.string(),
    count: z.string(),
    reminderOffsets: z.array(z.number().int()),
  })
  .superRefine((v, ctx) => {
    const issue = (path: string, message: string) =>
      ctx.addIssue({ code: "custom", path: [path], message });
    if (!v.allDay && !TIME.test(v.startTime)) issue("startTime", "Elija la hora de inicio.");
    if (v.endDate && !DATE.test(v.endDate)) issue("endDate", "La fecha de fin no es válida.");
    if (v.endTime && !TIME.test(v.endTime)) issue("endTime", "La hora de fin no es válida.");
    if (!v.allDay && v.endDate && !v.endTime) issue("endTime", "Indique también la hora de fin.");
    const end = effectiveEnd(v);
    if (end && DATE.test(v.startDate)) {
      const start = v.allDay ? v.startDate : `${v.startDate}T${v.startTime}`;
      if (end < start) issue("endDate", "El fin no puede ser anterior al inicio.");
    }
    if (v.repeat !== "none") {
      const interval = Number(v.interval);
      if (!Number.isInteger(interval) || interval < 1 || interval > 12) {
        issue("interval", "Use un número entre 1 y 12.");
      }
      if (v.endMode === "until") {
        if (!DATE.test(v.until)) issue("until", "Elija el último día de la repetición.");
        else if (DATE.test(v.startDate) && v.until < v.startDate) {
          issue("until", "No puede ser anterior al inicio del evento.");
        }
      }
      if (v.endMode === "count") {
        const count = Number(v.count);
        if (!Number.isInteger(count) || count < 1 || count > 1000) {
          issue("count", "Use un número entre 1 y 1000.");
        }
      }
    }
  });

export type EventFormValues = z.infer<typeof eventFormSchema>;

/** Fin del evento como texto comparable (`YYYY-MM-DD` o `YYYY-MM-DDTHH:mm`), o null si no tiene fin. */
function effectiveEnd(v: EventFormValues): string | null {
  if (v.allDay) return DATE.test(v.endDate) ? v.endDate : null;
  if (!v.endTime) return null;
  const date = v.endDate || v.startDate;
  return DATE.test(date) ? `${date}T${v.endTime}` : null;
}

export function emptyEventForm(startDate: string, categoryId = ""): EventFormValues {
  return {
    title: "",
    description: "",
    categoryId,
    allDay: false,
    startDate,
    startTime: "10:00",
    endDate: "",
    endTime: "",
    responsibleId: "",
    repeat: "none",
    interval: "1",
    weekdays: [],
    monthlyMode: "month_day",
    endMode: "never",
    until: "",
    count: "10",
    reminderOffsets: [],
  };
}

/** Formulario → cuerpo de la API. Las horas se interpretan en la zona de la iglesia. */
export function toEventBody(v: EventFormValues, timeZone: string): EventBody {
  const end = effectiveEnd(v);
  const startsAt = v.allDay
    ? dateToIso(v.startDate, timeZone)
    : localToIso(`${v.startDate}T${v.startTime}`, timeZone);
  const endsAt =
    end === null ? null : v.allDay ? dateToIso(end, timeZone) : localToIso(end, timeZone);
  if (startsAt === null) throw new Error("Fecha de inicio inválida");
  return {
    title: v.title.trim(),
    description: v.description.trim() || null,
    category_id: v.categoryId,
    starts_at: startsAt,
    ends_at: endsAt,
    all_day: v.allDay,
    responsible_membership_id: v.responsibleId || null,
    recurrence:
      v.repeat === "none"
        ? null
        : {
            frequency: v.repeat,
            interval: Number(v.interval),
            weekdays: v.repeat === "weekly" ? [...v.weekdays].sort((a, b) => a - b) : [],
            monthly_mode: v.repeat === "monthly" ? v.monthlyMode : "month_day",
            until: v.endMode === "until" ? v.until : null,
            count: v.endMode === "count" ? Number(v.count) : null,
          },
    reminder_offsets: [...v.reminderOffsets],
  };
}

/** Evento de la API → valores del formulario (en la zona de la iglesia). */
export function fromEvent(event: EventDetail, timeZone: string): EventFormValues {
  const startLocal = isoToLocal(event.starts_at, timeZone);
  const endLocal = event.ends_at ? isoToLocal(event.ends_at, timeZone) : "";
  const recurrence = event.recurrence;
  return {
    title: event.title,
    description: event.description ?? "",
    categoryId: event.category.id,
    allDay: event.all_day,
    startDate: startLocal.slice(0, 10),
    startTime: event.all_day ? "10:00" : startLocal.slice(11, 16),
    endDate: endLocal ? endLocal.slice(0, 10) : "",
    endTime: endLocal && !event.all_day ? endLocal.slice(11, 16) : "",
    responsibleId: event.responsible?.id ?? "",
    repeat: recurrence?.frequency ?? "none",
    interval: String(recurrence?.interval ?? 1),
    weekdays: recurrence ? [...recurrence.weekdays] : [],
    monthlyMode: recurrence?.monthly_mode ?? "month_day",
    endMode: recurrence?.until ? "until" : recurrence?.count ? "count" : "never",
    until: recurrence?.until ?? "",
    count: String(recurrence?.count ?? 10),
    reminderOffsets: [...event.reminder_offsets],
  };
}
