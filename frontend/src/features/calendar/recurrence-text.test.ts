import { describe, expect, it } from "vitest";

import { describeRecurrence } from "./recurrence-text";

const rule = (over: Partial<NonNullable<Parameters<typeof describeRecurrence>[0]>>) => ({
  frequency: "weekly" as const,
  interval: 1,
  weekdays: [],
  monthly_mode: "month_day" as const,
  until: null,
  count: null,
  ...over,
});

describe("describeRecurrence", () => {
  it("sin repetición", () => expect(describeRecurrence(null)).toBe("No se repite"));

  it("semanal con días", () => {
    expect(describeRecurrence(rule({ weekdays: [1, 6] }))).toBe("Cada semana, los martes, domingo");
  });

  it("cada 2 meses, el mismo día de la semana, hasta una fecha", () => {
    const text = describeRecurrence(
      rule({
        frequency: "monthly",
        interval: 2,
        monthly_mode: "weekday_position",
        until: "2026-12-31",
      }),
    );
    expect(text).toContain("Cada 2 meses");
    expect(text).toContain("el mismo día de la semana");
    expect(text).toContain("31 de diciembre de 2026");
  });

  it("anual con número de veces", () => {
    expect(describeRecurrence(rule({ frequency: "yearly", count: 5 }))).toBe("Cada año, 5 veces");
  });
});
