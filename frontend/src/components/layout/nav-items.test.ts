import { describe, expect, it } from "vitest";

import { NAV_ITEMS, navItemFor, visibleNavItems } from "./nav-items";

// Permisos efectivos por rol, tal como los entrega GET /auth/me (espejo de backend/app/core/permissions.py).
const SECRETARY = [
  "dashboard:read",
  "events:read",
  "events:write",
  "pastoral:read",
  "pastoral:write",
  "tasks:read",
  "tasks:write",
  "projects:read",
  "projects:write",
  "finance:read",
  "finance:write",
  "secretaria:read",
  "secretaria:write",
  "meetings:read",
  "meetings:write",
  "documents:read",
  "documents:write",
];
const DEACON = [
  "dashboard:read",
  "events:read",
  "tasks:read_own",
  "tasks:update_own",
  "meetings:read",
];

describe("barra lateral", () => {
  it("tiene exactamente 10 ítems, con rutas y nombres únicos", () => {
    expect(NAV_ITEMS).toHaveLength(10);
    expect(new Set(NAV_ITEMS.map((i) => i.href)).size).toBe(10);
    expect(new Set(NAV_ITEMS.map((i) => i.label)).size).toBe(10);
  });

  it("Secretaría ve los 10 ítems", () => {
    expect(visibleNavItems(SECRETARY)).toHaveLength(10);
  });

  it("un diácono solo ve lo que su rol permite (sin finanzas ni familia pastoral)", () => {
    const labels = visibleNavItems(DEACON).map((i) => i.label);
    expect(labels).toEqual([
      "Inicio",
      "Calendario",
      "Tareas",
      "Reuniones y actas",
      "Configuración",
    ]);
  });

  it("sin permisos solo queda Configuración (cuenta propia)", () => {
    expect(visibleNavItems([]).map((i) => i.label)).toEqual(["Configuración"]);
  });

  it("encuentra el ítem de una ruta, incluidas las anidadas", () => {
    expect(navItemFor("/")?.label).toBe("Inicio");
    expect(navItemFor("/tareas")?.label).toBe("Tareas");
    expect(navItemFor("/tareas/123")?.label).toBe("Tareas");
    expect(navItemFor("/tareasx")).toBeUndefined();
    expect(navItemFor("/cuenta")).toBeUndefined();
  });
});
