import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Inbox } from "lucide-react";
import { describe, expect, it, vi } from "vitest";

import { Input } from "@/components/ui/input";

import { ConfirmDialog } from "./confirm-dialog";
import { DataTable, type Column } from "./data-table";
import { DateText } from "./date-text";
import { EmptyState } from "./empty-state";
import { FormField } from "./form-field";
import { MoneyText } from "./money-text";
import { PageHeader } from "./page-header";
import { StatusBadge } from "./status-badge";

describe("PageHeader", () => {
  it("renderiza el único h1, la descripción y las acciones", () => {
    render(
      <PageHeader
        title="Tareas"
        description="Pendientes de la junta"
        actions={<button>Nueva</button>}
      />,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Tareas" })).toBeInTheDocument();
    expect(screen.getByText("Pendientes de la junta")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Nueva" })).toBeInTheDocument();
  });
});

describe("EmptyState", () => {
  it("explica qué falta y ofrece la acción", () => {
    render(
      <EmptyState
        icon={Inbox}
        title="Sin eventos"
        description="Cree el primero"
        action={<a href="/x">Crear</a>}
      />,
    );
    expect(screen.getByText("Sin eventos")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Crear" })).toBeInTheDocument();
  });
});

describe("StatusBadge", () => {
  it.each(["neutral", "success", "warning", "danger"] as const)(
    "el tono %s lleva texto e icono (no depende solo del color)",
    (tone) => {
      const { container } = render(<StatusBadge tone={tone}>Estado</StatusBadge>);
      expect(screen.getByText("Estado")).toBeInTheDocument();
      expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    },
  );
});

describe("MoneyText", () => {
  it("da formato de pesos colombianos sin perder los centavos", () => {
    const { container } = render(<MoneyText value="1500000.50" />);
    expect(container.textContent).toMatch(/1\.500\.000,5/);
    expect(container.textContent).toMatch(/\$/);
  });

  it("formatea enteros y negativos", () => {
    const { container } = render(<MoneyText value="-2500" />);
    expect(container.textContent).toMatch(/-\s?\$\s?2\.500|\$\s?-2\.500/);
  });

  it("muestra un guion si el valor no es un decimal válido (no adivina cifras)", () => {
    for (const bad of ["", "abc", "1e9", "12.345", "NaN"]) {
      const { container, unmount } = render(<MoneyText value={bad} />);
      expect(container.textContent).toBe("—");
      unmount();
    }
  });
});

describe("DateText", () => {
  it("una fecha sin hora no se desplaza por la zona horaria", () => {
    render(<DateText value="2026-03-01" />);
    expect(screen.getByText(/1 de mar de 2026/i)).toBeInTheDocument();
  });

  it("un instante UTC se muestra en la zona de la iglesia (Bogotá, UTC-5)", () => {
    render(<DateText value="2026-03-01T02:30:00Z" withTime />);
    // 02:30 UTC es el 28-feb a las 9:30 p. m. en Bogotá
    const text = screen.getByText(/28 de feb de 2026/i).textContent ?? "";
    expect(text).toMatch(/9:30/);
  });

  it("expone la fecha original en <time datetime>", () => {
    render(<DateText value="2026-03-01" />);
    expect(screen.getByText(/mar/i)).toHaveAttribute("datetime", "2026-03-01");
  });

  it("un valor inválido muestra un guion", () => {
    const { container } = render(<DateText value="no-es-fecha" />);
    expect(container.textContent).toBe("—");
  });
});

describe("FormField", () => {
  it("enlaza etiqueta, ayuda y error con el control", () => {
    render(
      <FormField label="Correo" hint="Use el de la iglesia" error="Escriba un correo válido">
        {(control) => <Input {...control} />}
      </FormField>,
    );
    const input = screen.getByLabelText("Correo");
    expect(input).toHaveAttribute("aria-invalid", "true");
    const described = input.getAttribute("aria-describedby") ?? "";
    expect(described.split(" ")).toHaveLength(2);
    expect(screen.getByRole("alert")).toHaveTextContent("Escriba un correo válido");
    expect(document.getElementById(described.split(" ")[0]!)).toHaveTextContent(
      "Use el de la iglesia",
    );
  });

  it("sin error no marca el campo como inválido", () => {
    render(<FormField label="Nombre">{(control) => <Input {...control} />}</FormField>);
    const input = screen.getByLabelText("Nombre");
    expect(input).not.toHaveAttribute("aria-invalid");
    expect(input).not.toHaveAttribute("aria-describedby");
  });
});

type Row = { id: string; name: string };
const COLUMNS: Column<Row>[] = [
  { id: "name", header: "Nombre", cell: (r) => r.name },
  { id: "actions", header: "Acciones", cell: () => <button>Abrir</button>, srOnlyHeader: true },
];

describe("DataTable", () => {
  it("renderiza una tabla semántica con caption y encabezados", () => {
    render(
      <DataTable
        caption="Sesiones"
        columns={COLUMNS}
        rows={[
          { id: "1", name: "Ana" },
          { id: "2", name: "Luis" },
        ]}
        getRowId={(r) => r.id}
        emptyTitle="Nada"
      />,
    );
    const table = screen.getByRole("table", { name: "Sesiones" });
    expect(within(table).getAllByRole("columnheader")).toHaveLength(2);
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(screen.getByRole("region", { name: "Sesiones" })).toHaveAttribute("tabindex", "0");
  });

  it("sin filas muestra el estado vacío en lugar de una tabla vacía", () => {
    render(
      <DataTable
        caption="Sesiones"
        columns={COLUMNS}
        rows={[]}
        getRowId={(r) => r.id}
        emptyTitle="Sin sesiones"
      />,
    );
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.getByText("Sin sesiones")).toBeInTheDocument();
  });
});

describe("ConfirmDialog", () => {
  it("confirma y cancela; el foco inicial queda en Cancelar", async () => {
    const onConfirm = vi.fn();
    const onOpenChange = vi.fn();
    render(
      <ConfirmDialog
        open
        onOpenChange={onOpenChange}
        title="¿Cerrar sesión?"
        description="Se cerrará en ese equipo"
        confirmLabel="Cerrar sesión"
        destructive
        onConfirm={onConfirm}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "¿Cerrar sesión?" });
    expect(dialog).toHaveAccessibleDescription("Se cerrará en ese equipo");
    expect(screen.getByRole("button", { name: "Cancelar" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    expect(onConfirm).toHaveBeenCalledOnce();
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("mientras trabaja deshabilita ambos botones", () => {
    render(
      <ConfirmDialog
        open
        onOpenChange={vi.fn()}
        title="T"
        description="D"
        confirmLabel="Sí"
        busy
        onConfirm={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "Procesando…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancelar" })).toBeDisabled();
  });

  it("se cierra con Escape", async () => {
    const onOpenChange = vi.fn();
    render(
      <ConfirmDialog
        open
        onOpenChange={onOpenChange}
        title="T"
        description="D"
        confirmLabel="Sí"
        onConfirm={vi.fn()}
      />,
    );
    await userEvent.keyboard("{Escape}");
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });
});
