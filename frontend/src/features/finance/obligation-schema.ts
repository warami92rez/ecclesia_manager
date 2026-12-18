import { z } from "zod";

import type { Obligation, ObligationBody } from "@/features/finance/api/use-finance";
import { MONEY_ERROR, parseMoneyInput } from "@/lib/money";

export const obligationFormSchema = z.object({
  title: z.string().trim().min(1, "Escriba el título.").max(200, "Máximo 200 caracteres."),
  counterparty: z.string().max(200, "Máximo 200 caracteres."),
  reference: z.string().max(120, "Máximo 120 caracteres."),
  amountTotal: z.string().refine((v) => parseMoneyInput(v) !== null, MONEY_ERROR),
  dueDate: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Elija la fecha de vencimiento."),
  projectId: z.string(),
  notes: z.string().max(2000, "Máximo 2000 caracteres."),
});

export type ObligationFormValues = z.infer<typeof obligationFormSchema>;

export function emptyObligationForm(): ObligationFormValues {
  return {
    title: "",
    counterparty: "",
    reference: "",
    amountTotal: "",
    dueDate: "",
    projectId: "",
    notes: "",
  };
}

export function toObligationBody(v: ObligationFormValues): ObligationBody {
  return {
    title: v.title.trim(),
    counterparty: v.counterparty.trim() || null,
    reference: v.reference.trim() || null,
    amount_total: parseMoneyInput(v.amountTotal) ?? v.amountTotal,
    due_date: v.dueDate,
    project_id: v.projectId || null,
    notes: v.notes.trim() || null,
  };
}

export function fromObligation(o: Obligation): ObligationFormValues {
  return {
    title: o.title,
    counterparty: o.counterparty ?? "",
    reference: o.reference ?? "",
    amountTotal: o.amount_total.replace(/\.00$/, ""),
    dueDate: o.due_date,
    projectId: o.project?.id ?? "",
    notes: o.notes ?? "",
  };
}
