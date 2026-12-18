import { describe, expect, it } from "vitest";

import {
  emptySpecialDateForm,
  specialDateFormSchema,
  toSpecialDateBody,
} from "@/features/pastoral/schemas";

const base = { ...emptySpecialDateForm(), title: "Cumpleaños", month: "2", day: "29" };
const issues = (v: typeof base) => {
  const r = specialDateFormSchema.safeParse(v);
  return r.success ? [] : r.error.issues.map((i) => String(i.path[0]));
};

describe("fechas especiales", () => {
  it("admite el 29 de febrero (D-04) y rechaza días que el mes no tiene", () => {
    expect(issues(base)).toEqual([]);
    expect(issues({ ...base, month: "4", day: "31" })).toEqual(["day"]);
    expect(issues({ ...base, day: "30" })).toEqual(["day"]);
  });

  it("una fecha que no se repite necesita el año", () => {
    expect(issues({ ...base, recursAnnually: false })).toEqual(["year"]);
    expect(issues({ ...base, recursAnnually: false, year: "2026" })).toEqual([]);
  });

  it("el año es opcional y está acotado", () => {
    expect(issues({ ...base, year: "1850" })).toEqual(["year"]);
    expect(toSpecialDateBody(base).year).toBeNull();
  });

  it("el cuerpo solo lleva nombres y fechas: ni notas ni datos de contacto", () => {
    expect(Object.keys(toSpecialDateBody(base)).sort()).toEqual([
      "day",
      "kind",
      "month",
      "person_id",
      "recurs_annually",
      "reminder_offsets",
      "title",
      "year",
    ]);
  });
});
