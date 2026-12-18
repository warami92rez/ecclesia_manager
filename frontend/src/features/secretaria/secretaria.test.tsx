import { describe, expect, it } from "vitest";

import {
  billFormSchema,
  emptyBillForm,
  emptySeriesForm,
  seriesFormSchema,
  toBillBody,
  toSeriesBody,
} from "@/features/secretaria/schemas";

describe("billFormSchema", () => {
  const ok = { ...emptyBillForm(), title: "Agua", categoryId: "c1", dueDate: "2026-03-15" };

  it("acepta una factura sin valor («por confirmar»)", () => {
    expect(billFormSchema.safeParse(ok).success).toBe(true);
    expect(toBillBody(ok).amount).toBeNull();
  });

  it("exige concepto, categoría y vencimiento", () => {
    const r = billFormSchema.safeParse(emptyBillForm());
    expect(r.success).toBe(false);
    const paths = r.error?.issues.map((i) => i.path[0]);
    expect(paths).toEqual(expect.arrayContaining(["title", "categoryId", "dueDate"]));
  });

  it("rechaza valores no válidos y envía el valor como texto", () => {
    expect(billFormSchema.safeParse({ ...ok, amount: "0" }).success).toBe(false);
    expect(billFormSchema.safeParse({ ...ok, amount: "1.250.000" }).success).toBe(false);
    expect(toBillBody({ ...ok, amount: "125000,5" }).amount).toBe("125000.5");
  });
});

describe("seriesFormSchema", () => {
  const ok = {
    ...emptySeriesForm(),
    title: "Energía",
    categoryId: "c1",
    dayOfMonth: "31",
    startDate: "2026-01-01",
  };

  it("acepta una serie mensual válida", () => {
    expect(seriesFormSchema.safeParse(ok).success).toBe(true);
    expect(toSeriesBody(ok)).toMatchObject({ day_of_month: 31, end_date: null });
  });

  it("limita el día entre 1 y 31", () => {
    expect(seriesFormSchema.safeParse({ ...ok, dayOfMonth: "0" }).success).toBe(false);
    expect(seriesFormSchema.safeParse({ ...ok, dayOfMonth: "32" }).success).toBe(false);
    expect(seriesFormSchema.safeParse({ ...ok, dayOfMonth: "abc" }).success).toBe(false);
  });

  it("la fecha final no puede ser anterior al inicio", () => {
    const r = seriesFormSchema.safeParse({ ...ok, endDate: "2025-12-31" });
    expect(r.success).toBe(false);
    expect(r.error?.issues[0]?.path).toEqual(["endDate"]);
  });
});
