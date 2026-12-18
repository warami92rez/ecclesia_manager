import { StatusBadge, type StatusTone } from "@/components/shared/status-badge";
import { PAYMENT_STATUS_LABEL, type PaymentStatus } from "@/features/finance/schemas";

const TONE: Record<PaymentStatus, StatusTone> = {
  pending: "neutral",
  partial: "warning",
  paid: "success",
  overdue: "danger",
  cancelled: "neutral",
};

export function PaymentStatusBadge({ status }: { status: PaymentStatus }) {
  return <StatusBadge tone={TONE[status]}>{PAYMENT_STATUS_LABEL[status]}</StatusBadge>;
}
