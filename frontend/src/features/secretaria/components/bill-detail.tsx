"use client";

import { useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { DateText } from "@/components/shared/date-text";
import { MoneyText } from "@/components/shared/money-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { problemMessage } from "@/features/auth/problem";
import { PaymentStatusBadge } from "@/features/finance/components/payment-status-badge";
import { PaymentsPanel, type Operation } from "@/features/finance/components/payments-panel";
import { INFORMATIVE_NOTE } from "@/features/finance/schemas";
import {
  useBill,
  useCancelBill,
  useRegisterBillPayment,
  useVoidBillPayment,
} from "@/features/secretaria/api/use-secretaria";
import { notifyApiError, notifySuccess } from "@/services/notify";

type Props = { billId: string; timeZone: string; onEdit: () => void };

export function BillDetailView({ billId, timeZone, onEdit }: Props) {
  const canWrite = useMe().permissions.includes("secretaria:write");
  const detail = useBill(billId);
  const register = useRegisterBillPayment(billId);
  const voidPayment = useVoidBillPayment(billId);
  const cancel = useCancelBill(billId);
  const [confirmCancel, setConfirmCancel] = useState(false);

  if (detail.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando la factura…
      </p>
    );
  }
  if (detail.isError) return <Alert variant="destructive">{problemMessage(detail.error)}</Alert>;
  const b = detail.data;

  const registerOp: Operation<Parameters<typeof register.mutate>[0]> = {
    run: (input, done) =>
      register.mutate(input, {
        onSuccess: () => {
          notifySuccess("Pago registrado.");
          done();
        },
      }),
    pending: register.isPending,
    error: register.error,
  };
  const voidOp: Operation<{ paymentId: string; reason: string }> = {
    run: (input, done) =>
      voidPayment.mutate(input, {
        onSuccess: () => {
          notifySuccess("Pago anulado.");
          done();
        },
      }),
    pending: voidPayment.isPending,
    error: voidPayment.error,
  };
  const blocked =
    b.status === "cancelled"
      ? "La factura está cancelada: no admite pagos."
      : b.amount_pending
        ? "Falta el valor facturado. Use «Editar factura» para registrarlo y luego podrá registrar pagos."
        : b.payment_status === "paid"
          ? "La factura está pagada por completo."
          : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <PaymentStatusBadge status={b.payment_status} />
        {b.amount_pending && b.status === "active" && (
          <StatusBadge tone="warning">Valor por confirmar</StatusBadge>
        )}
      </div>
      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Concepto</dt>
          <dd className="font-medium">{b.title}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Categoría</dt>
          <dd>{b.category.name}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Proveedor</dt>
          <dd>{b.provider ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Periodo</dt>
          <dd>
            <DateText value={b.period_start} /> → <DateText value={b.period_end} />
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Vence</dt>
          <dd>
            <DateText value={b.due_date} />
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Valor facturado</dt>
          <dd className="font-medium">
            {b.amount ? <MoneyText value={b.amount} /> : "Por confirmar"}
            {b.amount_pending && b.expected_amount && (
              <span className="text-muted-foreground font-normal">
                {" "}
                (esperado <MoneyText value={b.expected_amount} />)
              </span>
            )}
          </dd>
        </div>
        {b.invoice_number && (
          <div>
            <dt className="text-muted-foreground">Número de factura</dt>
            <dd>{b.invoice_number}</dd>
          </div>
        )}
        {b.notes && (
          <div className="sm:col-span-2">
            <dt className="text-muted-foreground">Notas</dt>
            <dd className="whitespace-pre-line">{b.notes}</dd>
          </div>
        )}
      </dl>
      <p className="text-muted-foreground text-xs">{INFORMATIVE_NOTE}</p>

      <PaymentsPanel
        payments={b.payments}
        paid={b.paid}
        balance={b.balance}
        canWrite={canWrite}
        blockedReason={blocked}
        timeZone={timeZone}
        register={registerOp}
        voidPayment={voidOp}
      />

      {canWrite && b.status === "active" && (
        <div className="flex flex-wrap items-center justify-end gap-2 border-t pt-4">
          <Button variant="outline" onClick={onEdit}>
            Editar factura
          </Button>
          {confirmCancel ? (
            <>
              <span className="text-sm">¿Cancelar esta factura?</span>
              <Button variant="outline" onClick={() => setConfirmCancel(false)}>
                No
              </Button>
              <Button
                variant="destructive"
                disabled={cancel.isPending}
                onClick={() =>
                  cancel.mutate(undefined, {
                    onSuccess: () => {
                      setConfirmCancel(false);
                      notifySuccess("Factura cancelada.");
                    },
                    onError: (e) => {
                      setConfirmCancel(false);
                      notifyApiError(e);
                    },
                  })
                }
              >
                Sí, cancelar
              </Button>
            </>
          ) : (
            <Button variant="outline" onClick={() => setConfirmCancel(true)}>
              Cancelar factura
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
