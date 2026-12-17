import { describe, expect, it } from "vitest";

import { problemMessage, safeNextPath } from "@/features/auth/problem";

describe("safeNextPath", () => {
  it.each([
    ["/tareas", "/tareas"],
    ["/calendario?mes=3", "/calendario?mes=3"],
    [null, "/"],
    [undefined, "/"],
    ["", "/"],
    ["https://evil.example", "/"],
    ["//evil.example", "/"],
    ["/\\evil.example", "/"],
    ["javascript:alert(1)", "/"],
  ])("%s → %s", (input, expected) => {
    expect(safeNextPath(input)).toBe(expected);
  });
});

describe("problemMessage", () => {
  it("traduce los códigos conocidos", () => {
    expect(problemMessage({ code: "invalid_credentials" })).toBe(
      "Correo o contraseña incorrectos.",
    );
    expect(problemMessage({ code: "too_many_attempts" })).toMatch(/Demasiados intentos/);
  });

  it("muestra el detalle de contraseña débil redactado por el backend", () => {
    expect(problemMessage({ code: "weak_password", detail: "Es demasiado común." })).toBe(
      "Es demasiado común.",
    );
  });

  it("traduce los códigos de permisos y sesión", () => {
    expect(problemMessage({ code: "forbidden" })).toMatch(/No tiene permiso/);
    expect(problemMessage({ code: "wrong_current_password" })).toMatch(/contraseña actual/);
    expect(problemMessage({ code: "internal_error", detail: "traza" })).not.toContain("traza");
  });

  it("no muestra detalles arbitrarios del servidor ni errores desconocidos", () => {
    const msg = problemMessage({ code: "codigo_desconocido", detail: "traza secreta" });
    expect(msg).not.toContain("traza");
    expect(problemMessage(undefined)).toBe(msg);
    expect(problemMessage(new Error("network"))).toBe(msg);
  });
});
