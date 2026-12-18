import { describe, expect, it } from "vitest";

import type { EventDetail } from "@/features/calendar/api/use-calendar";

import { emptyEventForm, eventFormSchema, fromEvent, toEventBody } from "./schemas";

const TZ = "America/Bogota";
const CATEGORY = "11111111-1111-4111-8111-111111111111";

const valid = () => ({ ...emptyEventForm("2026-03-01", CATEGORY), title: "Culto dominical" });
const errorsOf = (values: ReturnType<typeof valid>) => {
  const result = eventFormSchema.safeParse(values);
  return result.success
    ? {}
    : Object.fromEntries(result.error.issues.map((i) => [i.path[0], i.message]));
};

describe("eventFormSchema", () => {
  it("acepta un evento sencillo", () => {
    expect(eventFormSchema.safeParse(valid()).success).toBe(true);
  });

  it("exige título y categoría", () => {
    const errors = errorsOf({ ...valid(), title: "   ", categoryId: "" });
    expect(errors.title).toBeDefined();
    expect(errors.categoryId).toBeDefined();
  });

  it("el fin no puede ser anterior al inicio", () => {
    expect(errorsOf({ ...valid(), endTime: "09:00" }).endDate).toMatch(/anterior/);
    expect(errorsOf({ ...valid(), endTime: "11:00" })).toEqual({});
  });

  it("si hay fecha de fin con hora, la hora es obligatoria", () => {
    expect(errorsOf({ ...valid(), endDate: "2026-03-02" }).endTime).toBeDefined();
  });

  it("en un evento de todo el día no se exige hora", () => {
    expect(errorsOf({ ...valid(), allDay: true, startTime: "" })).toEqual({});
  });

  it("valida intervalo, último día y número de repeticiones", () => {
    const base = { ...valid(), repeat: "weekly" as const };
    expect(errorsOf({ ...base, interval: "13" }).interval).toBeDefined();
    expect(errorsOf({ ...base, endMode: "until" as const, until: "" }).until).toBeDefined();
    expect(
      errorsOf({ ...base, endMode: "until" as const, until: "2026-02-01" }).until,
    ).toBeDefined();
    expect(errorsOf({ ...base, endMode: "count" as const, count: "0" }).count).toBeDefined();
    expect(errorsOf({ ...base, endMode: "count" as const, count: "1001" }).count).toBeDefined();
    expect(errorsOf({ ...base, endMode: "count" as const, count: "12" })).toEqual({});
  });

  it("ignora los campos de repetición cuando no se repite", () => {
    expect(
      errorsOf({ ...valid(), repeat: "none", interval: "99", endMode: "count", count: "0" }),
    ).toEqual({});
  });
});

describe("toEventBody", () => {
  it("convierte la hora de Bogotá a un instante UTC", () => {
    const body = toEventBody({ ...valid(), endTime: "12:00" }, TZ);
    expect(body.starts_at).toBe("2026-03-01T15:00:00.000Z");
    expect(body.ends_at).toBe("2026-03-01T17:00:00.000Z");
    expect(body.recurrence).toBeNull();
    expect(body.responsible_membership_id).toBeNull();
  });

  it("un evento de todo el día usa la medianoche local y no manda horas", () => {
    const body = toEventBody({ ...valid(), allDay: true, endDate: "2026-03-03" }, TZ);
    expect(body.all_day).toBe(true);
    expect(body.starts_at).toBe("2026-03-01T05:00:00.000Z");
    expect(body.ends_at).toBe("2026-03-03T05:00:00.000Z");
  });

  it("envía la repetición semanal con los días ordenados y sin lógica de fechas propia", () => {
    const body = toEventBody(
      {
        ...valid(),
        repeat: "weekly",
        weekdays: [6, 2],
        interval: "2",
        endMode: "count",
        count: "8",
      },
      TZ,
    );
    expect(body.recurrence).toEqual({
      frequency: "weekly",
      interval: 2,
      weekdays: [2, 6],
      monthly_mode: "month_day",
      until: null,
      count: 8,
    });
  });

  it("los días de la semana solo viajan en repeticiones semanales", () => {
    const body = toEventBody(
      { ...valid(), repeat: "monthly", weekdays: [1], monthlyMode: "weekday_position" },
      TZ,
    );
    expect(body.recurrence?.weekdays).toEqual([]);
    expect(body.recurrence?.monthly_mode).toBe("weekday_position");
  });

  it("copia el responsable y los avisos", () => {
    const body = toEventBody({ ...valid(), responsibleId: "r-1", reminderOffsets: [7, 1] }, TZ);
    expect(body.responsible_membership_id).toBe("r-1");
    expect(body.reminder_offsets).toEqual([7, 1]);
  });
});

describe("fromEvent", () => {
  const event: EventDetail = {
    id: "e1",
    title: "Reunión de líderes",
    description: null,
    category: { id: CATEGORY, name: "Reunión", color: null },
    starts_at: "2026-03-01T15:00:00Z",
    ends_at: "2026-03-01T17:00:00Z",
    all_day: false,
    timezone: TZ,
    recurrence: {
      frequency: "monthly",
      interval: 1,
      weekdays: [],
      monthly_mode: "weekday_position",
      until: "2026-12-31",
      count: null,
    },
    responsible: { id: "m1", full_name: "Ana" },
    status: "scheduled",
    reminder_offsets: [7],
    created_at: "2026-02-01T00:00:00Z",
    updated_at: "2026-02-01T00:00:00Z",
  };

  it("muestra la hora de pared de la iglesia y no la del navegador", () => {
    const values = fromEvent(event, TZ);
    expect(values).toMatchObject({
      startDate: "2026-03-01",
      startTime: "10:00",
      endTime: "12:00",
      repeat: "monthly",
      monthlyMode: "weekday_position",
      endMode: "until",
      until: "2026-12-31",
      responsibleId: "m1",
      reminderOffsets: [7],
    });
  });

  it("ida y vuelta: lo que se carga y se guarda es lo mismo", () => {
    const body = toEventBody(fromEvent(event, TZ), TZ);
    expect(body.starts_at).toBe("2026-03-01T15:00:00.000Z");
    expect(body.ends_at).toBe("2026-03-01T17:00:00.000Z");
    expect(body.recurrence?.until).toBe("2026-12-31");
  });
});
