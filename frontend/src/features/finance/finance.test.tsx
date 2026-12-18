import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  emptyObligationForm,
  obligationFormSchema,
  toObligationBody,
} from "@/features/finance/obligation-schema";
import { PaymentStatusBadge } from "@/features/finance/components/payment-status-badge";
import { PAYMENT_STATUS_LABEL, PAYMENT_STATUS_ORDER } from "@/features/finance/schemas";

describe("obligationFormSchema", () => {
  const ok = {
    ...emptyObligationForm(),
    title: "Arriendo del salón",
    amountTotal: "1250000",
    dueDate: "2026-04-30",
  };

  it("acepta un compromiso válido y envía el monto como texto, nunca como número", () => {
    expect(obligationFormSchema.safeParse(ok).success).toBe(true);
    const body = toObligationBody(ok);
    expect(body.amount_total).toBe("1250000");
    expect(typeof body.amount_total).toBe("string");
    expect(body.project_id).toBeNull();
  });

  it("rechaza monto cero, vacío o con separadores de miles", () => {
    for (const amountTotal of ["", "0", "1.250.000", "-5"]) {
      expect(obligationFormSchema.safeParse({ ...ok, amountTotal }).success).toBe(false);
    }
  });

  it("exige título y vencimiento", () => {
    const r = obligationFormSchema.safeParse(emptyObligationForm());
    const paths = r.error?.issues.map((i) => i.path[0]);
    expect(paths).toEqual(expect.arrayContaining(["title", "amountTotal", "dueDate"]));
  });
});

describe("PaymentStatusBadge", () => {
  it.each(PAYMENT_STATUS_ORDER)("muestra la etiqueta en español de %s", (status) => {
    render(<PaymentStatusBadge status={status} />);
    expect(screen.getByText(PAYMENT_STATUS_LABEL[status])).toBeInTheDocument();
  });
});
