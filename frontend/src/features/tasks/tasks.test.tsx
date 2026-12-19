import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { moveInBoard, type Task, type TaskBoard } from "@/features/tasks/api/use-tasks";
import { TaskBoardView } from "@/features/tasks/components/task-board";
import { TaskList } from "@/features/tasks/components/task-list";
import { emptyTaskForm, fromTask, taskFormSchema, toTaskBody } from "@/features/tasks/schemas";

const TZ = "America/Bogota";

const task = (over: Partial<Task> = {}): Task => ({
  id: "t1",
  title: "Preparar la Santa Cena",
  description: null,
  observations: null,
  category: { id: "c1", name: "Culto", color: null },
  assignee: { id: "m1", full_name: "Ana Pérez" },
  project: null,
  agreement: null,
  starts_at: null,
  due_at: null,
  status: "pending",
  priority: "normal",
  completed_at: null,
  is_overdue: false,
  created_at: "2026-03-01T00:00:00Z",
  updated_at: "2026-03-01T00:00:00Z",
  ...over,
});

const board = (columns: TaskBoard["columns"]): TaskBoard => ({
  columns,
  closed_days: 30,
  truncated: false,
});

describe("moveInBoard (actualización optimista)", () => {
  it("saca la tarjeta de su columna y la pone al inicio de la nueva", () => {
    const b = board({
      pending: [task()],
      in_progress: [task({ id: "t2", status: "in_progress" })],
    });
    const moved = moveInBoard(b, "t1", "in_progress");
    expect(moved.columns.pending).toEqual([]);
    expect(moved.columns.in_progress?.map((t) => t.id)).toEqual(["t1", "t2"]);
    expect(moved.columns.in_progress?.[0]?.status).toBe("in_progress");
  });

  it("no cambia nada si la tarea no está en el tablero, ni modifica el original", () => {
    const b = board({ pending: [task()] });
    expect(moveInBoard(b, "otra", "completed")).toBe(b);
    moveInBoard(b, "t1", "completed");
    expect(b.columns.pending).toHaveLength(1);
  });
});

describe("taskFormSchema", () => {
  const ok = { ...emptyTaskForm(), title: "Limpiar", categoryId: "c1" };

  it("exige título y categoría", () => {
    const result = taskFormSchema.safeParse({ ...emptyTaskForm(), title: " " });
    expect(result.success).toBe(false);
  });

  it("el vencimiento no puede ser anterior al inicio", () => {
    const result = taskFormSchema.safeParse({
      ...ok,
      startsAt: "2026-03-02T10:00",
      dueAt: "2026-03-01T10:00",
    });
    expect(result.success).toBe(false);
  });

  it("convierte la fecha límite de Bogotá a UTC y regresa igual", () => {
    const body = toTaskBody({ ...ok, dueAt: "2026-03-01T17:00" }, TZ);
    expect(body.due_at).toBe("2026-03-01T22:00:00.000Z");
    expect(fromTask(task({ due_at: body.due_at }), TZ).dueAt).toBe("2026-03-01T17:00");
    expect(body.assignee_membership_id).toBeNull();
  });
});

describe("TaskBoardView", () => {
  const props = {
    timeZone: TZ,
    canEdit: true,
    canChangeStatus: true,
    onOpen: vi.fn(),
  };

  it("muestra una columna por estado con su conteo", () => {
    render(<TaskBoardView {...props} board={board({ pending: [task()] })} onMove={vi.fn()} />);
    const pending = screen.getByRole("region", { name: /Pendiente/ });
    expect(within(pending).getByText("Preparar la Santa Cena")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /Completada/ })).toHaveTextContent("Sin tareas.");
  });

  it("permite cambiar de estado sin arrastrar (teclado y móvil)", async () => {
    const onMove = vi.fn();
    render(<TaskBoardView {...props} board={board({ pending: [task()] })} onMove={onMove} />);
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: /Estado de «Preparar la Santa Cena»/ }),
      "in_progress",
    );
    expect(onMove).toHaveBeenCalledWith(expect.objectContaining({ id: "t1" }), "in_progress");
  });

  it("quien no puede cambiar estados no ve selectores ni tarjetas arrastrables", () => {
    render(
      <TaskBoardView
        {...props}
        canEdit={false}
        canChangeStatus={false}
        board={board({ pending: [task()] })}
        onMove={vi.fn()}
      />,
    );
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.getByText("Preparar la Santa Cena").closest("li")).not.toHaveAttribute(
      "draggable",
      "true",
    );
  });

  it("avisa cuando el tablero fue recortado", () => {
    render(<TaskBoardView {...props} board={{ ...board({}), truncated: true }} onMove={vi.fn()} />);
    expect(screen.getByText(/más tareas de las que caben/)).toBeInTheDocument();
  });
});

describe("TaskList", () => {
  const props = {
    total: 1,
    page: 1,
    onPage: vi.fn(),
    timeZone: TZ,
    canEdit: true,
    canChangeStatus: true,
    busy: false,
    onOpen: vi.fn(),
    onStatus: vi.fn(),
    hasFilters: false,
  };

  it("marca como vencida con texto, no solo con color", () => {
    render(
      <TaskList {...props} items={[task({ due_at: "2026-01-01T15:00:00Z", is_overdue: true })]} />,
    );
    expect(screen.getByText("Vencida")).toBeInTheDocument();
  });

  it("distingue «sin tareas» de «ninguna coincide con los filtros»", () => {
    const { rerender } = render(<TaskList {...props} items={[]} total={0} />);
    expect(screen.getByText("Aún no hay tareas")).toBeInTheDocument();
    rerender(<TaskList {...props} items={[]} total={0} hasFilters />);
    expect(screen.getByText("Ninguna tarea coincide con los filtros")).toBeInTheDocument();
  });

  it("pagina del lado del servidor", async () => {
    const onPage = vi.fn();
    render(<TaskList {...props} items={[task()]} total={60} page={2} onPage={onPage} />);
    expect(screen.getByText(/Página 2 de 3/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    expect(onPage).toHaveBeenCalledWith(3);
  });
});
