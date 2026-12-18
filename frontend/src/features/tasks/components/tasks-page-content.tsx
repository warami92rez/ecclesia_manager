"use client";

import { Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { problemMessage } from "@/features/auth/problem";
import { useTimeZone } from "@/features/lookups/api/use-lookups";
import {
  EMPTY_FILTERS,
  useChangeTaskStatus,
  useTaskBoard,
  useTasks,
  type Task,
  type TaskFilters,
  type TaskStatus,
} from "@/features/tasks/api/use-tasks";
import { TaskBoardView } from "@/features/tasks/components/task-board";
import { TaskFiltersBar } from "@/features/tasks/components/task-filters";
import { TaskForm } from "@/features/tasks/components/task-form";
import { TaskList } from "@/features/tasks/components/task-list";
import { notifyApiError, notifySuccess } from "@/services/notify";
import { cn } from "@/lib/utils";

type View = "list" | "board";
type Panel = { kind: "none" } | { kind: "create" } | { kind: "edit"; task: Task };

/** Aplaza el valor para no pedir al servidor en cada tecla. */
function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

export function TasksPageContent() {
  const me = useMe();
  const timeZone = useTimeZone();
  const canEdit = me.permissions.includes("tasks:write");
  const canChangeStatus = canEdit || me.permissions.includes("tasks:update_own");
  const seesAll = me.permissions.includes("tasks:read");
  const [view, setView] = useState<View>("list");
  const [filters, setFilters] = useState<TaskFilters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [panel, setPanel] = useState<Panel>({ kind: "none" });
  const debounced = useDebounced(filters, 300);
  const change = useChangeTaskStatus();

  const list = useTasks(debounced, page);
  const board = useTaskBoard(debounced);
  const active = view === "list" ? list : board;
  const hasFilters = JSON.stringify(filters) !== JSON.stringify(EMPTY_FILTERS);

  const onFilters = (next: TaskFilters) => {
    setFilters(next);
    setPage(1);
  };

  const move = (task: Task, status: TaskStatus) => {
    if (task.status === status) return;
    change.mutate(
      { taskId: task.id, status },
      {
        onSuccess: () => notifySuccess(`«${task.title}» pasó a ${statusText(status)}.`),
        onError: (error) => notifyApiError(error),
      },
    );
  };

  const close = () => setPanel({ kind: "none" });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Vista" className="inline-flex rounded-md border p-0.5">
          {(
            [
              ["list", "Lista"],
              ["board", "Tablero"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              aria-pressed={view === value}
              onClick={() => setView(value)}
              className={cn(
                "focus-visible:ring-ring rounded px-4 py-1.5 text-sm font-medium focus-visible:ring-2 focus-visible:outline-none",
                view === value ? "bg-primary text-primary-foreground" : "hover:bg-muted",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        {canEdit && (
          <Button onClick={() => setPanel({ kind: "create" })}>
            <Plus className="size-4" aria-hidden />
            Nueva tarea
          </Button>
        )}
      </div>

      <Card>
        <CardContent className="pt-6">
          <TaskFiltersBar
            value={filters}
            onChange={onFilters}
            board={view === "board"}
            canFilterAssignee={seesAll}
          />
        </CardContent>
      </Card>

      {active.isError && (
        <Alert variant="destructive">
          {problemMessage(active.error)}{" "}
          <button className="underline" onClick={() => active.refetch()}>
            Reintentar
          </button>
        </Alert>
      )}
      {active.isPending && (
        <p role="status" className="text-muted-foreground text-sm">
          Cargando las tareas…
        </p>
      )}

      {view === "list" && list.data && (
        <TaskList
          items={list.data.items}
          total={list.data.total}
          page={page}
          onPage={setPage}
          timeZone={timeZone}
          canEdit={canEdit}
          canChangeStatus={canChangeStatus}
          busy={change.isPending}
          onOpen={(task) => setPanel({ kind: "edit", task })}
          onStatus={move}
          hasFilters={hasFilters}
        />
      )}
      {view === "board" && board.data && (
        <TaskBoardView
          board={board.data}
          timeZone={timeZone}
          canEdit={canEdit}
          canChangeStatus={canChangeStatus}
          onOpen={(task) => setPanel({ kind: "edit", task })}
          onMove={move}
        />
      )}

      <Dialog open={panel.kind !== "none"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="max-h-[90vh] max-w-xl overflow-y-auto">
          <DialogTitle className="pr-8 text-lg font-semibold">
            {panel.kind === "edit" ? "Editar tarea" : "Nueva tarea"}
          </DialogTitle>
          <DialogDescription className="sr-only">Formulario de la tarea</DialogDescription>
          <div className="mt-4">
            {panel.kind !== "none" && (
              <TaskForm
                timeZone={timeZone}
                task={panel.kind === "edit" ? panel.task : undefined}
                onDone={close}
              />
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

const STATUS_TEXT: Record<TaskStatus, string> = {
  pending: "pendiente",
  in_progress: "en curso",
  blocked: "bloqueada",
  completed: "completada",
  cancelled: "cancelada",
};
const statusText = (s: TaskStatus) => STATUS_TEXT[s];
