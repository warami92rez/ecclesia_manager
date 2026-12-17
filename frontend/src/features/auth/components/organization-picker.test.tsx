import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Me } from "@/features/auth/api/use-session";

import { OrganizationPicker } from "./organization-picker";

const org = (id: string, name: string) => ({ id, name, short_name: name });
const ME: Me = {
  user: {
    id: "u",
    email: "sec@iglesia.org",
    full_name: "Secretaría Barrios",
    is_platform_admin: false,
  },
  organization: null,
  role: null,
  permissions: [],
  memberships: [
    { membership_id: "m1", organization: org("o1", "IPUC Barrios Unidos"), role: "secretary" },
    { membership_id: "m2", organization: org("o2", "Otra Iglesia"), role: "viewer" },
  ],
  csrf_token: "c",
};

describe("OrganizationPicker", () => {
  it("lista las iglesias con el rol en español y elige una", async () => {
    const onSelect = vi.fn();
    render(<OrganizationPicker me={ME} onSelect={onSelect} onLogout={vi.fn()} />);
    expect(screen.getByText("Elija una iglesia")).toBeInTheDocument();
    expect(screen.getByText("Consulta")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Otra Iglesia/ }));
    expect(onSelect).toHaveBeenCalledWith("m2");
  });

  it("sin membresías explica que debe contactar a su administrador", () => {
    render(
      <OrganizationPicker me={{ ...ME, memberships: [] }} onSelect={vi.fn()} onLogout={vi.fn()} />,
    );
    expect(screen.getByText(/no pertenece a ninguna iglesia activa/)).toBeInTheDocument();
  });

  it("muestra el error y permite cerrar sesión", async () => {
    const onLogout = vi.fn();
    render(
      <OrganizationPicker
        me={ME}
        onSelect={vi.fn()}
        onLogout={onLogout}
        error="No pertenece a esa iglesia."
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("No pertenece a esa iglesia.");
    await userEvent.click(screen.getByRole("button", { name: /Cerrar sesión/ }));
    expect(onLogout).toHaveBeenCalledOnce();
  });
});
