"use client";

import Link from "next/link";

import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { PAGE_SIZE, type Task, type TaskStatus } from "@/features/tasks/api/use-tasks";
import { TaskStatusSelect } from "@/features/tasks/components/task-status-select";
import { PRIORITY_LABEL, STATUS_LABEL } from "@/features/tasks/schemas";

type Props = {
  items: Task[];
  total: number;
  page: number;
  onPage: (page: number) => void;
  timeZone: string;
  canEdit: boolean;
  canChangeStatus: boolean;
  busy: boolean;
  onOpen: (task: Task) => void;
  onStatus: (task: Task, status: TaskStatus) => void;
  hasFilters: boolean;
};

export function TaskList({
  items,
  total,
  page,
  onPage,
  timeZone,
  canEdit,
  canChangeStatus,
  busy,
  onOpen,
  onStatus,
  hasFilters,
}: Props) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const columns: Column<Task>[] = [
    {
      id: "title",
      header: "Tarea",
      cell: (t) =>
        canEdit ? (
          <button
            className="text-left font-medium underline-offset-2 hover:underline"
            onClick={() => onOpen(t)}
          >
            {t.title}
          </button>
        ) : (
          <span className="font-medium">{t.title}</span>
        ),
    },
    { id: "category", header: "Categoría", cell: (t) => t.category.name },
    {
      id: "project",
      header: "Proyecto",
      cell: (t) => (
        <span>
          {t.project?.name ?? "—"}
          {t.agreement && (
            <span className="text-muted-foreground block text-xs">
              Acuerdo:{" "}
              <Link href="/reuniones" className="underline">
                {t.agreement.title}
              </Link>
            </span>
          )}
        </span>
      ),
    },
    { id: "assignee", header: "Responsable", cell: (t) => t.assignee?.full_name ?? "—" },
    { id: "priority", header: "Prioridad", cell: (t) => PRIORITY_LABEL[t.priority] },
    {
      id: "due",
      header: "Vence",
      cell: (t) =>
        t.due_at ? (
          <span className="flex flex-wrap items-center gap-2">
            <DateText value={t.due_at} timeZone={timeZone} withTime />
            {t.is_overdue && <StatusBadge tone="danger">Vencida</StatusBadge>}
          </span>
        ) : (
          "—"
        ),
    },
    {
      id: "status",
      header: "Estado",
      cell: (t) =>
        canChangeStatus ? (
          <TaskStatusSelect task={t} disabled={busy} onChange={(s) => onStatus(t, s)} />
        ) : (
          STATUS_LABEL[t.status]
        ),
    },
  ];

  return (
    <div className="space-y-3">
      <DataTable
        caption="Lista de tareas"
        columns={columns}
        rows={items}
        getRowId={(t) => t.id}
        emptyTitle={hasFilters ? "Ninguna tarea coincide con los filtros" : "Aún no hay tareas"}
        emptyDescription={
          hasFilters
            ? "Quite o cambie los filtros para ver más."
            : "Cuando se creen, aparecerán aquí."
        }
      />
      {total > PAGE_SIZE && (
        <nav aria-label="Paginación" className="flex items-center justify-between gap-2 text-sm">
          <p aria-live="polite">
            Página {page} de {pages} · {total} tareas
          </p>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => onPage(page - 1)}
            >
              Anterior
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= pages}
              onClick={() => onPage(page + 1)}
            >
              Siguiente
            </Button>
          </div>
        </nav>
      )}
    </div>
  );
}
