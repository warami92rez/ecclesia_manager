import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type {
  DashboardSummary,
  DashboardWidget,
} from "@/features/dashboard/api/use-dashboard-summary";

import { DashboardView } from "./dashboard-view";

const widget = (
  over: Partial<DashboardWidget> & Pick<DashboardWidget, "key">,
): DashboardWidget => ({
  state: "unavailable",
  count: 0,
  overdue_count: 0,
  items: [],
  ...over,
});

const summary = (widgets: DashboardWidget[]): DashboardSummary => ({
  generated_at: "2026-12-17T15:00:00Z",
  timezone: "America/Bogota",
  widgets,
});

describe("DashboardView", () => {
  it("muestra el estado de carga", () => {
    render(<DashboardView state={{ kind: "loading" }} />);
    expect(screen.getByRole("status")).toHaveTextContent("Cargando");
  });

  it("ante un error ofrece reintentar", async () => {
    const retry = vi.fn();
    render(<DashboardView state={{ kind: "error", retry }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("No se pudo cargar");
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("un módulo no disponible lo dice y NO muestra cifras", () => {
    render(
      <DashboardView state={{ kind: "ready", summary: summary([widget({ key: "tasks" })]) }} />,
    );
    const card = screen.getByRole("region", { name: "Tareas pendientes y vencidas" });
    expect(
      within(card).getByText(/cuando el módulo de tareas esté disponible/),
    ).toBeInTheDocument();
    expect(within(card).queryByText("0")).toBeNull();
  });

  it("un módulo sin registros muestra el estado vacío honesto", () => {
    render(
      <DashboardView
        state={{
          kind: "ready",
          summary: summary([widget({ key: "upcoming_events", state: "empty" })]),
        }}
      />,
    );
    expect(screen.getByText("Aún no hay eventos próximos.")).toBeInTheDocument();
  });

  it("con registros muestra total, filas con enlace y «Ver todos» si hay más", () => {
    const items = [
      {
        id: "1",
        title: "Culto de oración",
        detail: "Templo",
        date: "2026-12-20",
        href: "/calendario/1",
      },
      { id: "2", title: "Reunión de junta", detail: null, date: null, href: "/calendario/2" },
    ];
    render(
      <DashboardView
        state={{
          kind: "ready",
          summary: summary([widget({ key: "upcoming_events", state: "ready", count: 5, items })]),
        }}
      />,
    );
    const card = screen.getByRole("region", { name: "Próximos eventos" });
    expect(within(card).getByLabelText("5 en total")).toBeInTheDocument();
    expect(within(card).getByRole("link", { name: /Culto de oración/ })).toHaveAttribute(
      "href",
      "/calendario/1",
    );
    expect(within(card).getByRole("link", { name: "Ver todos (5)" })).toHaveAttribute(
      "href",
      "/calendario",
    );
    expect(within(card).getByText(/20 de dic de 2026/)).toBeInTheDocument();
  });

  it("el título de cada widget enlaza a su módulo (salvo actividad reciente)", () => {
    render(
      <DashboardView
        state={{
          kind: "ready",
          summary: summary([widget({ key: "projects" }), widget({ key: "recent_activity" })]),
        }}
      />,
    );
    expect(screen.getByRole("link", { name: "Proyectos activos" })).toHaveAttribute(
      "href",
      "/proyectos",
    );
    expect(screen.queryByRole("link", { name: "Actividad reciente" })).toBeNull();
  });

  it("sin widgets explica que el rol no tiene resúmenes", () => {
    render(<DashboardView state={{ kind: "ready", summary: summary([]) }} />);
    expect(screen.getByText(/no tiene resúmenes disponibles/)).toBeInTheDocument();
  });

  it("indica cuándo se actualizó en la zona horaria de la iglesia", () => {
    render(
      <DashboardView state={{ kind: "ready", summary: summary([widget({ key: "tasks" })]) }} />,
    );
    expect(screen.getByText(/Actualizado/).textContent).toMatch(/10:00/);
  });
});
