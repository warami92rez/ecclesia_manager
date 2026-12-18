import { describe, expect, it } from "vitest";

import {
  addDays,
  dateToIso,
  formatDateTime,
  isoToDate,
  isoToLocal,
  localToIso,
  todayIn,
  zoneOffsetMinutes,
} from "./datetime";

const BOGOTA = "America/Bogota";

describe("datetime (zona de la iglesia)", () => {
  it("Bogotá está 5 horas detrás de UTC, sin horario de verano", () => {
    expect(zoneOffsetMinutes(new Date("2026-03-01T15:00:00Z"), BOGOTA)).toBe(-300);
    expect(zoneOffsetMinutes(new Date("2026-07-01T15:00:00Z"), BOGOTA)).toBe(-300);
  });

  it("convierte la hora de pared de Bogotá a UTC y de vuelta", () => {
    expect(localToIso("2026-03-01T10:00", BOGOTA)).toBe("2026-03-01T15:00:00.000Z");
    expect(isoToLocal("2026-03-01T15:00:00Z", BOGOTA)).toBe("2026-03-01T10:00");
  });

  it("no depende de la zona del navegador: una iglesia en otra zona se convierte con su desfase", () => {
    expect(localToIso("2026-01-15T09:30", "Europe/Madrid")).toBe("2026-01-15T08:30:00.000Z");
    expect(localToIso("2026-07-15T09:30", "Europe/Madrid")).toBe("2026-07-15T07:30:00.000Z");
  });

  it("una hora de noche en Bogotá cae al día siguiente en UTC pero conserva su fecha local", () => {
    const iso = localToIso("2026-03-01T21:00", BOGOTA)!;
    expect(iso).toBe("2026-03-02T02:00:00.000Z");
    expect(isoToDate(iso, BOGOTA)).toBe("2026-03-01");
  });

  it("rechaza texto que no es fecha-hora", () => {
    expect(localToIso("mañana", BOGOTA)).toBeNull();
    expect(dateToIso("2026-3-1", BOGOTA)).toBeNull();
  });

  it("la medianoche local de una fecha es 05:00 UTC", () => {
    expect(dateToIso("2026-03-01", BOGOTA)).toBe("2026-03-01T05:00:00.000Z");
  });

  it("suma días cruzando mes, año y bisiesto", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2028-02-28", 1)).toBe("2028-02-29");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });

  it("«hoy» usa la zona de la iglesia, no la del navegador", () => {
    expect(todayIn(BOGOTA, new Date("2026-03-02T03:00:00Z"))).toBe("2026-03-01");
  });

  it("formatea en español de Colombia", () => {
    expect(formatDateTime("2026-03-01T15:00:00Z", BOGOTA)).toMatch(/mar/i);
    expect(formatDateTime("2026-03-01T15:00:00Z", BOGOTA, true)).not.toMatch(/\d:\d\d/);
  });
});
