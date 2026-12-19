import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { Tabs } from "@/components/shared/tabs";
import {
  categoryFormSchema,
  churchFormSchema,
  inviteFormSchema,
  parseOffsets,
  toChurchBody,
} from "@/features/settings/schemas";

describe("parseOffsets", () => {
  it("acepta enteros de 0 a 60 separados por comas", () => {
    expect(parseOffsets("7, 3,1 ,0")).toEqual([7, 3, 1, 0]);
  });
  it("rechaza lo que no es un día válido", () => {
    for (const bad of ["", "a", "1, x", "61", "-1", "1.5", ","]) {
      expect(parseOffsets(bad)).toBeNull();
    }
  });
});

describe("churchFormSchema", () => {
  const ok = {
    name: "IPUC Barrios Unidos",
    shortName: "Barrios Unidos",
    city: "",
    reminderTime: "08:00",
    offsets: "7, 3, 1",
  };
  it("valida los datos y arma el cuerpo de la petición", () => {
    expect(churchFormSchema.safeParse(ok).success).toBe(true);
    expect(toChurchBody(ok)).toMatchObject({ city: null, due_alert_offsets: [7, 3, 1] });
  });
  it.each([
    { name: " " },
    { reminderTime: "25:00" },
    { offsets: "3, 3" },
    { offsets: "1,2,3,4,5,6,7" },
    { offsets: "99" },
  ])("rechaza %o", (patch) => {
    expect(churchFormSchema.safeParse({ ...ok, ...patch }).success).toBe(false);
  });
});

describe("inviteFormSchema y categoryFormSchema", () => {
  it("pide nombre, correo válido y rol", () => {
    const ok = { fullName: "Ana Pérez", email: "ana@ejemplo.org", role: "viewer" as const };
    expect(inviteFormSchema.safeParse(ok).success).toBe(true);
    expect(inviteFormSchema.safeParse({ ...ok, email: "sin-arroba" }).success).toBe(false);
    expect(inviteFormSchema.safeParse({ ...ok, role: "platform_admin" }).success).toBe(false);
  });
  it("el color es opcional pero debe ser #RRGGBB", () => {
    expect(categoryFormSchema.safeParse({ name: "Aseo", color: "" }).success).toBe(true);
    expect(categoryFormSchema.safeParse({ name: "Aseo", color: "#126a40" }).success).toBe(true);
    expect(categoryFormSchema.safeParse({ name: "Aseo", color: "rojo" }).success).toBe(false);
  });
});

function Demo() {
  const [active, setActive] = useState("a");
  return (
    <Tabs
      label="Secciones"
      tabs={[
        { id: "a", label: "Primera" },
        { id: "b", label: "Segunda" },
        { id: "c", label: "Tercera" },
      ]}
      active={active}
      onChange={setActive}
    >
      <p>Contenido {active}</p>
    </Tabs>
  );
}

describe("Tabs", () => {
  it("cambia con clic y con las flechas, y solo la activa entra en el tabulador", async () => {
    const user = userEvent.setup();
    render(<Demo />);
    expect(screen.getByRole("tab", { name: "Primera" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Segunda" })).toHaveAttribute("tabindex", "-1");
    await user.click(screen.getByRole("tab", { name: "Segunda" }));
    expect(screen.getByText("Contenido b")).toBeInTheDocument();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Tercera" })).toHaveFocus();
    expect(screen.getByText("Contenido c")).toBeInTheDocument();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Primera" })).toHaveFocus();
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Tercera" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveAccessibleName("Tercera");
  });
});
