import { z } from "zod";

import type {
  ChurchSettings,
  ChurchSettingsBody,
  InviteBody,
  NotificationType,
  RoleName,
} from "@/features/settings/api/use-settings";

export const NOTIFICATION_LABEL: Record<NotificationType, string> = {
  event_reminder: "Recordatorios de eventos",
  special_date_reminder: "Fechas especiales de la familia pastoral",
  task_assigned: "Tareas que me asignan",
  task_due: "Tareas por vencer",
  obligation_due: "Compromisos económicos por vencer",
  bill_due: "Facturas y servicios por vencer",
};

export const ROLE_ORDER: readonly RoleName[] = [
  "church_admin",
  "secretary",
  "pastor",
  "treasurer",
  "deacon",
  "viewer",
];

export const SCOPE_LABEL = { event: "Eventos", task: "Tareas", bill: "Facturas" } as const;

export const churchFormSchema = z.object({
  name: z.string().trim().min(1, "Escriba el nombre.").max(160, "Máximo 160 caracteres."),
  shortName: z.string().trim().min(1, "Escriba el nombre corto.").max(60, "Máximo 60 caracteres."),
  city: z.string().trim().max(100, "Máximo 100 caracteres."),
  reminderTime: z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/, "Indique una hora válida."),
  offsets: z
    .string()
    .trim()
    .min(1, "Indique al menos un día.")
    .superRefine((value, ctx) => {
      const parsed = parseOffsets(value);
      if (parsed === null) {
        ctx.addIssue({
          code: "custom",
          message: "Use números enteros entre 0 y 60, separados por comas.",
        });
      } else if (parsed.length > 6) {
        ctx.addIssue({ code: "custom", message: "Máximo 6 avisos." });
      } else if (new Set(parsed).size !== parsed.length) {
        ctx.addIssue({ code: "custom", message: "No repita días." });
      }
    }),
});
export type ChurchFormValues = z.infer<typeof churchFormSchema>;

/** «7, 3, 1» → [7, 3, 1]; `null` si algún valor no es un entero de 0 a 60. */
export function parseOffsets(text: string): number[] | null {
  const parts = text
    .split(",")
    .map((p) => p.trim())
    .filter((p) => p !== "");
  if (parts.length === 0) return null;
  const numbers = parts.map((p) => (/^\d{1,2}$/.test(p) ? Number(p) : NaN));
  return numbers.some((n) => Number.isNaN(n) || n > 60) ? null : numbers;
}

export function fromChurch(s: ChurchSettings): ChurchFormValues {
  return {
    name: s.name,
    shortName: s.short_name,
    city: s.city ?? "",
    reminderTime: s.reminder_time,
    offsets: s.due_alert_offsets.join(", "),
  };
}

export function toChurchBody(v: ChurchFormValues): ChurchSettingsBody {
  return {
    name: v.name.trim(),
    short_name: v.shortName.trim(),
    city: v.city.trim() || null,
    reminder_time: v.reminderTime,
    due_alert_offsets: parseOffsets(v.offsets) ?? [],
  };
}

export const inviteFormSchema = z.object({
  fullName: z.string().trim().min(1, "Escriba el nombre.").max(160, "Máximo 160 caracteres."),
  email: z
    .string()
    .trim()
    .min(1, "Escriba el correo.")
    .max(254, "Máximo 254 caracteres.")
    .regex(/^[^\s@]+@[^\s@]+\.[^\s@]+$/, "Escriba un correo válido."),
  role: z.enum(["church_admin", "secretary", "pastor", "treasurer", "deacon", "viewer"]),
});
export type InviteFormValues = z.infer<typeof inviteFormSchema>;

export function toInviteBody(v: InviteFormValues): InviteBody {
  return { full_name: v.fullName.trim(), email: v.email.trim(), role: v.role };
}

export const categoryFormSchema = z.object({
  name: z.string().trim().min(1, "Escriba el nombre.").max(80, "Máximo 80 caracteres."),
  color: z
    .string()
    .refine((v) => v === "" || /^#[0-9a-fA-F]{6}$/.test(v), "Use el formato #RRGGBB."),
});
export type CategoryFormValues = z.infer<typeof categoryFormSchema>;
