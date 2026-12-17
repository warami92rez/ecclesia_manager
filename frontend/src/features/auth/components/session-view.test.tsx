import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Me } from "@/features/auth/api/use-session";
import { SessionView } from "@/features/auth/components/session-view";

const BASE: Me = {
  user: {
    id: "u1",
    email: "sec@iglesia.org",
    full_name: "Secretaría Barrios",
    is_platform_admin: false,
  },
  organization: { id: "o1", name: "IPUC Barrios Unidos", short_name: "Barrios Unidos" },
  role: "secretary",
  permissions: ["dashboard:read"],
  memberships: [
    {
      membership_id: "m1",
      organization: { id: "o1", name: "IPUC Barrios Unidos", short_name: "Barrios Unidos" },
      role: "secretary",
    },
  ],
  csrf_token: "csrf",
};

describe("SessionView", () => {
  it("muestra la iglesia activa, la persona y su rol en español", () => {
    render(<SessionView me={BASE} onSelectOrganization={vi.fn()} onLogout={vi.fn()} />);
    expect(screen.getByText("IPUC Barrios Unidos")).toBeInTheDocument();
    expect(screen.getByText(/Secretaría Barrios · sec@iglesia.org/)).toBeInTheDocument();
    expect(screen.getByText("Secretaría")).toBeInTheDocument();
    expect(screen.queryByText(/Elija con cuál/)).not.toBeInTheDocument();
  });

  it("cierra la sesión", async () => {
    const onLogout = vi.fn();
    render(<SessionView me={BASE} onSelectOrganization={vi.fn()} onLogout={onLogout} />);
    await userEvent.click(screen.getByRole("button", { name: /Cerrar sesión/ }));
    expect(onLogout).toHaveBeenCalledOnce();
  });

  it("si hay varias iglesias y ninguna activa, obliga a elegir", async () => {
    const onSelect = vi.fn();
    const me: Me = {
      ...BASE,
      organization: null,
      role: null,
      memberships: [
        ...BASE.memberships,
        {
          membership_id: "m2",
          organization: { id: "o2", name: "Otra Iglesia", short_name: "Otra" },
          role: "viewer",
        },
      ],
    };
    render(<SessionView me={me} onSelectOrganization={onSelect} onLogout={vi.fn()} />);
    expect(screen.getByText("Elija una iglesia")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Otra Iglesia/ }));
    expect(onSelect).toHaveBeenCalledWith("m2");
  });

  it("avisa cuando la cuenta no pertenece a ninguna iglesia activa", () => {
    const me: Me = { ...BASE, organization: null, role: null, memberships: [] };
    render(<SessionView me={me} onSelectOrganization={vi.fn()} onLogout={vi.fn()} />);
    expect(screen.getByText(/no pertenece a ninguna iglesia activa/)).toBeInTheDocument();
  });
});
