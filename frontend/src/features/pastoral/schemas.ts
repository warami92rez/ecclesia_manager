import { z } from "zod";

import type {
  Person,
  PersonBody,
  SpecialDate,
  SpecialDateBody,
} from "@/features/pastoral/api/use-pastoral";
import { REMINDER_CHOICES } from "@/features/calendar/schemas";

export { REMINDER_CHOICES };

export const RELATIONSHIP_LABEL: Record<PersonBody["relationship"], string> = {
  pastor: "Pastor o pastora",
  spouse: "Cónyuge",
  child: "Hijo o hija",
  other: "Otro familiar",
};

export const KIND_LABEL: Record<SpecialDateBody["kind"], string> = {
  birthday: "Cumpleaños",
  wedding_anniversary: "Aniversario de bodas",
  ministry_anniversary: "Aniversario de ministerio",
  recognition: "Reconocimiento",
  other: "Otra fecha",
};

export const MONTHS = [
  "enero",
  "febrero",
  "marzo",
  "abril",
  "mayo",
  "junio",
  "julio",
  "agosto",
  "septiembre",
  "octubre",
  "noviembre",
  "diciembre",
] as const;

/** Días de cada mes; febrero admite 29 (D-04: en años no bisiestos se celebra el 28). */
const DAYS_IN_MONTH = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31] as const;

export const personFormSchema = z.object({
  displayName: z.string().trim().min(1, "Escriba el nombre.").max(120, "Máximo 120 caracteres."),
  relationship: z.enum(["pastor", "spouse", "child", "other"]),
});
export type PersonFormValues = z.infer<typeof personFormSchema>;

export const specialDateFormSchema = z
  .object({
    personId: z.string(),
    kind: z.enum([
      "birthday",
      "wedding_anniversary",
      "ministry_anniversary",
      "recognition",
      "other",
    ]),
    title: z.string().trim().min(1, "Escriba el título.").max(160, "Máximo 160 caracteres."),
    month: z.string().min(1, "Elija el mes."),
    day: z.string().min(1, "Escriba el día."),
    year: z.string(),
    recursAnnually: z.boolean(),
    reminderOffsets: z.array(z.number().int()),
  })
  .superRefine((v, ctx) => {
    const month = Number(v.month);
    const day = Number(v.day);
    if (!Number.isInteger(day) || day < 1 || day > 31) {
      ctx.addIssue({ code: "custom", path: ["day"], message: "Use un día entre 1 y 31." });
    } else if (month >= 1 && month <= 12 && day > DAYS_IN_MONTH[month - 1]!) {
      ctx.addIssue({ code: "custom", path: ["day"], message: "Ese mes no tiene ese día." });
    }
    if (v.year) {
      const year = Number(v.year);
      if (!Number.isInteger(year) || year < 1900 || year > 2200) {
        ctx.addIssue({ code: "custom", path: ["year"], message: "Use un año entre 1900 y 2200." });
      }
    } else if (!v.recursAnnually) {
      ctx.addIssue({
        code: "custom",
        path: ["year"],
        message: "Una fecha que no se repite necesita su año.",
      });
    }
  });
export type SpecialDateFormValues = z.infer<typeof specialDateFormSchema>;

export const emptyPersonForm = (): PersonFormValues => ({ displayName: "", relationship: "other" });
export const personFormFrom = (p: Person): PersonFormValues => ({
  displayName: p.display_name,
  relationship: p.relationship,
});
export const toPersonBody = (v: PersonFormValues): PersonBody => ({
  display_name: v.displayName.trim(),
  relationship: v.relationship,
});

export const emptySpecialDateForm = (): SpecialDateFormValues => ({
  personId: "",
  kind: "birthday",
  title: "",
  month: "",
  day: "",
  year: "",
  recursAnnually: true,
  reminderOffsets: [],
});
export const specialDateFormFrom = (d: SpecialDate): SpecialDateFormValues => ({
  personId: d.person_id ?? "",
  kind: d.kind,
  title: d.title,
  month: String(d.month),
  day: String(d.day),
  year: d.year ? String(d.year) : "",
  recursAnnually: d.recurs_annually,
  reminderOffsets: [...d.reminder_offsets],
});
export const toSpecialDateBody = (v: SpecialDateFormValues): SpecialDateBody => ({
  person_id: v.personId || null,
  kind: v.kind,
  title: v.title.trim(),
  month: Number(v.month),
  day: Number(v.day),
  year: v.year ? Number(v.year) : null,
  recurs_annually: v.recursAnnually,
  reminder_offsets: [...v.reminderOffsets],
});
