import type { components } from "@/types/api";

export type PaymentStatus = components["schemas"]["ObligationOut"]["payment_status"];

export const PAYMENT_STATUS_LABEL: Record<PaymentStatus, string> = {
  pending: "Pendiente",
  partial: "Pago parcial",
  paid: "Pagada",
  overdue: "Vencida",
  cancelled: "Cancelada",
};

export const PAYMENT_STATUS_ORDER: readonly PaymentStatus[] = [
  "pending",
  "partial",
  "overdue",
  "paid",
  "cancelled",
];

export const INFORMATIVE_NOTE = "Informativo — no es contabilidad.";
