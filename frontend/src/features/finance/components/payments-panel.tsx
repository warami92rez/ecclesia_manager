"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { MoneyText } from "@/components/shared/money-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/features/auth/problem";
import { MONEY_ERROR, MONEY_HELP, parseMoneyInput } from "@/lib/money";
import { todayIn } from "@/lib/datetime";
import type { components } from "@/types/api";

export type Payment = components["schemas"]["PaymentOut"];
export type PaymentInput = components["schemas"]["PaymentBody"];

const paymentSchema = z.object({
  amount: z.string().refine((v) => parseMoneyInput(v) !== null, MONEY_ERROR),
  paidOn: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Elija la fecha del pago."),
  reference: z.string().max(120, "Máximo 120 caracteres."),
  notes: z.string().max(1000, "Máximo 1000 caracteres."),
});
type PaymentValues = z.infer<typeof paymentSchema>;

/** Una operación de escritura de la pantalla padre (registrar o anular): ejecuta y avisa cuando termina bien. */
export type Operation<Input> = {
  run: (input: Input, done: () => void) => void;
  pending: boolean;
  error: unknown;
};

type Props = {
  payments: Payment[];
  /** Lo calcula el backend; aquí solo se presenta. */
  paid: string;
  balance: string | null;
  canWrite: boolean;
  /** Si no se puede registrar un pago, el motivo para mostrar (estado, valor por confirmar, ya pagada…). */
  blockedReason: string | null;
  timeZone: string;
  register: Operation<PaymentInput>;
  voidPayment: Operation<{ paymentId: string; reason: string }>;
};

export function PaymentsPanel({
  payments,
  paid,
  balance,
  canWrite,
  blockedReason,
  timeZone,
  register,
  voidPayment,
}: Props) {
  const [voiding, setVoiding] = useState<Payment | null>(null);
  const [reason, setReason] = useState("");
  const {
    register: field,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<PaymentValues>({
    resolver: zodResolver(paymentSchema),
    defaultValues: { amount: "", paidOn: todayIn(timeZone), reference: "", notes: "" },
  });

  const submit = handleSubmit((v) =>
    register.run(
      {
        amount: parseMoneyInput(v.amount) ?? v.amount,
        paid_on: v.paidOn,
        reference: v.reference.trim() || null,
        notes: v.notes.trim() || null,
      },
      () => reset({ amount: "", paidOn: todayIn(timeZone), reference: "", notes: "" }),
    ),
  );

  const closeVoid = () => {
    setVoiding(null);
    setReason("");
  };

  return (
    <section aria-labelledby="payments-title" className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="payments-title" className="font-semibold">
          Pagos
        </h3>
        <p className="text-muted-foreground text-sm">
          Pagado: <MoneyText value={paid} /> · Saldo:{" "}
          {balance === null ? "por confirmar" : <MoneyText value={balance} />}
        </p>
      </div>

      {payments.length === 0 ? (
        <p className="text-muted-foreground text-sm">Aún no hay pagos registrados.</p>
      ) : (
        <ul className="divide-y rounded-md border text-sm">
          {payments.map((p) => (
            <li key={p.id} className="flex flex-wrap items-start justify-between gap-3 p-3">
              <div className="min-w-0 space-y-1">
                <p className={p.voided ? "text-muted-foreground line-through" : "font-medium"}>
                  <MoneyText value={p.amount} />{" "}
                  <span className="text-muted-foreground font-normal">
                    · <DateText value={p.paid_on} />
                  </span>
                </p>
                {p.reference && <p className="text-muted-foreground">Ref.: {p.reference}</p>}
                {p.notes && <p className="text-muted-foreground">{p.notes}</p>}
                {p.registered_by && (
                  <p className="text-muted-foreground text-xs">Registró {p.registered_by}</p>
                )}
                {p.voided && (
                  <p className="flex flex-wrap items-center gap-2">
                    <StatusBadge tone="neutral">Anulado</StatusBadge>
                    <span className="text-muted-foreground">Motivo: {p.void_reason}</span>
                  </p>
                )}
              </div>
              {canWrite && !p.voided && (
                <Button
                  size="sm"
                  variant="outline"
                  aria-label={`Anular el pago de ${p.paid_on}`}
                  onClick={() => setVoiding(p)}
                >
                  Anular
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      {canWrite &&
        (blockedReason ? (
          <Alert>{blockedReason}</Alert>
        ) : (
          <form
            onSubmit={submit}
            noValidate
            className="space-y-3 rounded-md border p-3"
            aria-label="Registrar un pago"
          >
            <p className="text-sm font-medium">Registrar un pago</p>
            {register.error != null && (
              <Alert variant="destructive">{problemMessage(register.error)}</Alert>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <FormField label="Valor pagado" hint={MONEY_HELP} error={errors.amount?.message}>
                {(c) => (
                  <Input inputMode="decimal" autoComplete="off" {...c} {...field("amount")} />
                )}
              </FormField>
              <FormField label="Fecha del pago" error={errors.paidOn?.message}>
                {(c) => <Input type="date" max={todayIn(timeZone)} {...c} {...field("paidOn")} />}
              </FormField>
              <FormField label="Referencia" hint="Opcional." error={errors.reference?.message}>
                {(c) => <Input maxLength={120} {...c} {...field("reference")} />}
              </FormField>
              <FormField label="Notas" hint="Opcional." error={errors.notes?.message}>
                {(c) => <Textarea rows={2} {...c} {...field("notes")} />}
              </FormField>
            </div>
            <div className="flex justify-end">
              <Button type="submit" disabled={register.pending}>
                {register.pending ? "Registrando…" : "Registrar pago"}
              </Button>
            </div>
          </form>
        ))}

      <Dialog open={voiding !== null} onOpenChange={(open) => !open && closeVoid()}>
        <DialogContent>
          <DialogTitle className="text-lg font-semibold">Anular pago</DialogTitle>
          <DialogDescription className="text-muted-foreground mt-2 text-sm">
            El pago no se borra: queda anulado con su motivo y el saldo se recalcula.
          </DialogDescription>
          <div className="mt-4 space-y-3">
            {voidPayment.error != null && (
              <Alert variant="destructive">{problemMessage(voidPayment.error)}</Alert>
            )}
            <FormField label="Motivo de la anulación">
              {(c) => (
                <Textarea
                  rows={3}
                  maxLength={500}
                  {...c}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              )}
            </FormField>
          </div>
          <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <DialogClose asChild>
              <Button variant="outline" disabled={voidPayment.pending}>
                Cancelar
              </Button>
            </DialogClose>
            <Button
              variant="destructive"
              disabled={voidPayment.pending || !reason.trim()}
              onClick={() => {
                if (voiding)
                  voidPayment.run({ paymentId: voiding.id, reason: reason.trim() }, closeVoid);
              }}
            >
              {voidPayment.pending ? "Anulando…" : "Anular pago"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </section>
  );
}
