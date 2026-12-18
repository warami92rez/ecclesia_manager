"use client";

import { useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { DateText } from "@/components/shared/date-text";
import { MoneyText } from "@/components/shared/money-text";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { problemMessage } from "@/features/auth/problem";
import {
  useCancelObligation,
  useObligation,
  useRegisterObligationPayment,
  useVoidObligationPayment,
} from "@/features/finance/api/use-finance";
import { PaymentStatusBadge } from "@/features/finance/components/payment-status-badge";
import { PaymentsPanel, type Operation } from "@/features/finance/components/payments-panel";
import { INFORMATIVE_NOTE } from "@/features/finance/schemas";
import { notifyApiError, notifySuccess } from "@/services/notify";

type Props = { obligationId: string; timeZone: string; onEdit: () => void };

export function ObligationDetailView({ obligationId, timeZone, onEdit }: Props) {
  const canWrite = useMe().permissions.includes("finance:write");
  const detail = useObligation(obligationId);
  const register = useRegisterObligationPayment(obligationId);
  const voidPayment = useVoidObligationPayment(obligationId);
  const cancel = useCancelObligation(obligationId);
  const [confirmCancel, setConfirmCancel] = useState(false);

  if (detail.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando la obligación…
      </p>
    );
  }
  if (detail.isError) return <Alert variant="destructive">{problemMessage(detail.error)}</Alert>;
  const o = detail.data;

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
    o.status === "cancelled"
      ? "La obligación está cancelada: no admite pagos."
      : o.payment_status === "paid"
        ? "La obligación está pagada por completo."
        : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <PaymentStatusBadge status={o.payment_status} />
      </div>
      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Concepto</dt>
          <dd className="font-medium">{o.title}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">A quién se le debe</dt>
          <dd>{o.counterparty ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Valor total</dt>
          <dd className="font-medium">
            <MoneyText value={o.amount_total} />
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Vence</dt>
          <dd>
            <DateText value={o.due_date} />
          </dd>
        </div>
        {o.reference && (
          <div>
            <dt className="text-muted-foreground">Referencia</dt>
            <dd>{o.reference}</dd>
          </div>
        )}
        {o.project && (
          <div>
            <dt className="text-muted-foreground">Proyecto</dt>
            <dd>{o.project.name}</dd>
          </div>
        )}
        {o.notes && (
          <div className="sm:col-span-2">
            <dt className="text-muted-foreground">Notas</dt>
            <dd className="whitespace-pre-line">{o.notes}</dd>
          </div>
        )}
      </dl>
      <p className="text-muted-foreground text-xs">{INFORMATIVE_NOTE}</p>

      <PaymentsPanel
        payments={o.payments}
        paid={o.paid}
        balance={o.balance}
        canWrite={canWrite}
        blockedReason={blocked}
        timeZone={timeZone}
        register={registerOp}
        voidPayment={voidOp}
      />

      {canWrite && o.status === "active" && (
        <div className="flex flex-wrap items-center justify-end gap-2 border-t pt-4">
          {cancel.isError && (
            <span className="text-destructive text-sm">{problemMessage(cancel.error)}</span>
          )}
          <Button variant="outline" onClick={onEdit}>
            Editar obligación
          </Button>
          {confirmCancel ? (
            <>
              <span className="text-sm">¿Cancelar esta obligación?</span>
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
                      notifySuccess("Obligación cancelada.");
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
              Cancelar obligación
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
