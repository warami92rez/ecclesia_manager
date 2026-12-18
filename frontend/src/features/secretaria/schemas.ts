import { z } from "zod";

import type {
  Bill,
  BillBody,
  BillUpdateBody,
  RecurringBill,
  RecurringBillBody,
  SeriesStatus,
} from "@/features/secretaria/api/use-secretaria";
import { MONEY_ERROR, parseMoneyInput } from "@/lib/money";

export const SERIES_STATUS_LABEL: Record<SeriesStatus, string> = {
  active: "Activa",
  paused: "Pausada",
  ended: "Finalizada",
};

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const optionalMoney = z
  .string()
  .refine((v) => v.trim() === "" || parseMoneyInput(v) !== null, MONEY_ERROR);

// ---------------------------------------------------------------- facturas
export const billFormSchema = z.object({
  title: z.string().trim().min(1, "Escriba el concepto.").max(200, "Máximo 200 caracteres."),
  provider: z.string().max(200, "Máximo 200 caracteres."),
  categoryId: z.string().min(1, "Elija una categoría."),
  invoiceNumber: z.string().max(80, "Máximo 80 caracteres."),
  dueDate: z.string().regex(DATE, "Elija la fecha de vencimiento."),
  amount: optionalMoney,
  notes: z.string().max(2000, "Máximo 2000 caracteres."),
});
export type BillFormValues = z.infer<typeof billFormSchema>;

export function emptyBillForm(): BillFormValues {
  return {
    title: "",
    provider: "",
    categoryId: "",
    invoiceNumber: "",
    dueDate: "",
    amount: "",
    notes: "",
  };
}

export function toBillBody(v: BillFormValues): BillBody {
  return {
    title: v.title.trim(),
    provider: v.provider.trim() || null,
    category_id: v.categoryId,
    invoice_number: v.invoiceNumber.trim() || null,
    due_date: v.dueDate,
    amount: v.amount.trim() ? parseMoneyInput(v.amount) : null,
    notes: v.notes.trim() || null,
  };
}

export function toBillUpdateBody(v: BillFormValues): BillUpdateBody {
  return toBillBody(v);
}

export function fromBill(b: Bill): BillFormValues {
  return {
    title: b.title,
    provider: b.provider ?? "",
    categoryId: b.category.id,
    invoiceNumber: b.invoice_number ?? "",
    dueDate: b.due_date,
    amount: b.amount ? b.amount.replace(/\.00$/, "") : "",
    notes: b.notes ?? "",
  };
}

// ---------------------------------------------------------------- facturas recurrentes
export const seriesFormSchema = z
  .object({
    title: z.string().trim().min(1, "Escriba el concepto.").max(200, "Máximo 200 caracteres."),
    provider: z.string().max(200, "Máximo 200 caracteres."),
    categoryId: z.string().min(1, "Elija una categoría."),
    dayOfMonth: z
      .string()
      .refine((v) => /^\d{1,2}$/.test(v) && +v >= 1 && +v <= 31, "Escriba un día entre 1 y 31."),
    startDate: z.string().regex(DATE, "Elija la fecha de inicio."),
    endDate: z.string(),
    expectedAmount: optionalMoney,
    notes: z.string().max(2000, "Máximo 2000 caracteres."),
  })
  .superRefine((v, ctx) => {
    if (v.endDate && !DATE.test(v.endDate)) {
      ctx.addIssue({ code: "custom", path: ["endDate"], message: "La fecha no es válida." });
    } else if (v.endDate && DATE.test(v.startDate) && v.endDate < v.startDate) {
      ctx.addIssue({
        code: "custom",
        path: ["endDate"],
        message: "La fecha final no puede ser anterior al inicio.",
      });
    }
  });
export type SeriesFormValues = z.infer<typeof seriesFormSchema>;

export function emptySeriesForm(): SeriesFormValues {
  return {
    title: "",
    provider: "",
    categoryId: "",
    dayOfMonth: "",
    startDate: "",
    endDate: "",
    expectedAmount: "",
    notes: "",
  };
}

export function toSeriesBody(v: SeriesFormValues): RecurringBillBody {
  return {
    title: v.title.trim(),
    provider: v.provider.trim() || null,
    category_id: v.categoryId,
    day_of_month: Number(v.dayOfMonth),
    start_date: v.startDate,
    end_date: v.endDate || null,
    expected_amount: v.expectedAmount.trim() ? parseMoneyInput(v.expectedAmount) : null,
    notes: v.notes.trim() || null,
  };
}

export function fromSeries(s: RecurringBill): SeriesFormValues {
  return {
    title: s.title,
    provider: s.provider ?? "",
    categoryId: s.category.id,
    dayOfMonth: String(s.day_of_month),
    startDate: s.start_date,
    endDate: s.end_date ?? "",
    expectedAmount: s.expected_amount ? s.expected_amount.replace(/\.00$/, "") : "",
    notes: s.notes ?? "",
  };
}
