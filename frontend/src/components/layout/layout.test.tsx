import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Me } from "@/features/auth/api/use-session";
import { renderWithClient } from "@/test-utils";

let pathname = "/";
const get = vi.fn();
vi.mock("@/services/api-client", () => ({ api: { GET: (...a: unknown[]) => get(...a) } }));
vi.mock("next/navigation", () => ({
  usePathname: () => pathname,
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

import { Header } from "./header";
import { MobileNav } from "./mobile-nav";
import { ModulePage } from "./module-page";
import { MeProvider } from "./session-context";
import { SidebarNav } from "./sidebar-nav";

const ALL = [
  "dashboard:read",
  "events:read",
  "pastoral:read",
  "tasks:read",
  "projects:read",
  "finance:read",
  "secretaria:read",
  "meetings:read",
  "documents:read",
];

const ME: Me = {
  user: {
    id: "u",
    email: "sec@iglesia.org",
    full_name: "Secretaría Barrios",
    is_platform_admin: false,
  },
  organization: { id: "o", name: "IPUC Barrios Unidos", short_name: "Barrios Unidos" },
  role: "secretary",
  permissions: ALL,
  memberships: [],
  csrf_token: "c",
};

beforeEach(() => {
  pathname = "/";
  get.mockReset();
  get.mockResolvedValue({ data: undefined, error: undefined });
});

describe("SidebarNav", () => {
  it("muestra los 10 ítems con la navegación principal etiquetada", () => {
    render(<SidebarNav permissions={ALL} />);
    const nav = screen.getByRole("navigation", { name: "Principal" });
    expect(within(nav).getAllByRole("link")).toHaveLength(10);
  });

  it("marca la página actual con aria-current y solo esa", () => {
    pathname = "/tareas";
    render(<SidebarNav permissions={ALL} />);
    const current = screen
      .getAllByRole("link")
      .filter((l) => l.getAttribute("aria-current") === "page");
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Tareas");
  });

  it("Inicio solo está activo en la raíz", () => {
    pathname = "/calendario";
    render(<SidebarNav permissions={ALL} />);
    expect(screen.getByRole("link", { name: /Inicio/ })).not.toHaveAttribute("aria-current");
  });

  it("indica con «Pronto» los módulos aún no construidos y no a Inicio", () => {
    render(<SidebarNav permissions={ALL} />);
    expect(
      within(screen.getByRole("link", { name: /Documentos/ })).getByText("Pronto"),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("link", { name: /Calendario/ })).queryByText("Pronto"),
    ).toBeNull();
    expect(within(screen.getByRole("link", { name: /Inicio/ })).queryByText("Pronto")).toBeNull();
  });

  it("oculta lo que el rol no puede ver", () => {
    render(<SidebarNav permissions={["dashboard:read", "tasks:read_own"]} />);
    const labels = screen.getAllByRole("link").map((l) => l.textContent ?? "");
    expect(labels.some((t) => t.includes("Finanzas"))).toBe(false);
    expect(labels.some((t) => t.includes("Tareas"))).toBe(true);
  });

  it("avisa al navegar (para cerrar el cajón móvil)", async () => {
    const onNavigate = vi.fn();
    render(<SidebarNav permissions={ALL} onNavigate={onNavigate} />);
    await userEvent.click(screen.getByRole("link", { name: /Tareas/ }));
    expect(onNavigate).toHaveBeenCalledOnce();
  });
});

describe("Header", () => {
  it("muestra la iglesia, la persona, el rol y los accesos a cuenta y notificaciones", () => {
    renderWithClient(<Header me={ME} organizationName="IPUC Barrios Unidos" onLogout={vi.fn()} />);
    expect(screen.getByText("IPUC Barrios Unidos")).toBeInTheDocument();
    expect(screen.getByText("Secretaría Barrios")).toBeInTheDocument();
    expect(screen.getAllByText("Secretaría").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: "Notificaciones" })).toHaveAttribute(
      "href",
      "/notificaciones",
    );
    expect(screen.getByRole("link", { name: /Secretaría Barrios/ })).toHaveAttribute(
      "href",
      "/cuenta",
    );
  });

  it("no muestra contador mientras el servidor no lo informa", () => {
    renderWithClient(<Header me={ME} organizationName="IPUC" onLogout={vi.fn()} />);
    const bell = screen.getByRole("link", { name: "Notificaciones" });
    expect(bell.textContent).toBe("");
  });

  it("muestra el número de avisos sin leer que informa el servidor", async () => {
    get.mockResolvedValue({ data: { items: [], unread_count: 3 } });
    renderWithClient(<Header me={ME} organizationName="IPUC" onLogout={vi.fn()} />);
    await waitFor(() =>
      expect(screen.getByRole("link", { name: "Notificaciones: 3 sin leer" })).toBeInTheDocument(),
    );
  });

  it("cierra la sesión", async () => {
    const onLogout = vi.fn();
    renderWithClient(<Header me={ME} organizationName="IPUC" onLogout={onLogout} />);
    await userEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    expect(onLogout).toHaveBeenCalledOnce();
  });
});

describe("MobileNav", () => {
  it("abre el cajón como diálogo modal con la navegación y se cierra con Esc", async () => {
    render(<MobileNav organizationName="IPUC Barrios Unidos" permissions={ALL} />);
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Abrir menú" }));
    const dialog = screen.getByRole("dialog", { name: "Menú de navegación" });
    expect(within(dialog).getByRole("navigation", { name: "Principal" })).toBeInTheDocument();
    expect(within(dialog).getByRole("link", { name: "Mi cuenta" })).toHaveAttribute(
      "href",
      "/cuenta",
    );
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("se cierra al elegir una sección", async () => {
    render(<MobileNav organizationName="IPUC" permissions={ALL} />);
    await userEvent.click(screen.getByRole("button", { name: "Abrir menú" }));
    await userEvent.click(screen.getByRole("link", { name: /Proyectos/ }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("ModulePage / PermissionGate", () => {
  it("con permiso muestra el módulo como «próximamente», sin datos de ejemplo", () => {
    render(
      <MeProvider value={ME}>
        <ModulePage href="/calendario" />
      </MeProvider>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Calendario" })).toBeInTheDocument();
    expect(screen.getByText(/disponible próximamente/)).toBeInTheDocument();
  });

  it("sin permiso muestra el aviso de acceso en lugar del módulo", () => {
    render(
      <MeProvider value={{ ...ME, role: "deacon", permissions: ["dashboard:read"] }}>
        <ModulePage href="/finanzas" />
      </MeProvider>,
    );
    expect(screen.getByText("No tiene acceso a esta sección")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1, name: "Finanzas" })).toBeNull();
    expect(screen.getByRole("link", { name: "Volver al inicio" })).toHaveAttribute("href", "/");
  });

  it("falla de forma explícita si la ruta no tiene ítem de navegación", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(() => render(<ModulePage href="/inexistente" />)).toThrow(/Ruta sin ítem/);
    spy.mockRestore();
  });
});
