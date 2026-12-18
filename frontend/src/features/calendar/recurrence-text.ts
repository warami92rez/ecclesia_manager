import type { EventDetail } from "@/features/calendar/api/use-calendar";
import { WEEKDAYS } from "@/features/calendar/schemas";

type Recurrence = NonNullable<EventDetail["recurrence"]>;

const UNITS = {
  weekly: ["semana", "semanas"],
  monthly: ["mes", "meses"],
  yearly: ["año", "años"],
} as const;

function formatDay(date: string): string {
  return new Intl.DateTimeFormat("es-CO", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${date}T12:00:00Z`));
}

/** Descripción en español de una repetición. Solo texto: las fechas las calcula el backend. */
export function describeRecurrence(rule: Recurrence | null): string {
  if (!rule) return "No se repite";
  const [, many] = UNITS[rule.frequency];
  const every =
    rule.interval === 1
      ? rule.frequency === "weekly"
        ? "Cada semana"
        : rule.frequency === "monthly"
          ? "Cada mes"
          : "Cada año"
      : `Cada ${rule.interval} ${many}`;
  const parts = [every];
  if (rule.frequency === "weekly" && rule.weekdays.length > 0) {
    const names = rule.weekdays.map((d) => WEEKDAYS.find((w) => w.value === d)?.label ?? "");
    parts.push(`los ${names.join(", ")}`);
  }
  if (rule.frequency === "monthly") {
    parts.push(
      rule.monthly_mode === "weekday_position"
        ? "el mismo día de la semana"
        : "el mismo día del mes",
    );
  }
  if (rule.until) parts.push(`hasta el ${formatDay(rule.until)}`);
  else if (rule.count) parts.push(`${rule.count} veces`);
  return parts.join(", ");
}
