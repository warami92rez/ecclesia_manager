"use client";

import { useState } from "react";

import { DateText } from "@/components/shared/date-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import {
  columnOf,
  type Task,
  type TaskBoard as Board,
  type TaskStatus,
} from "@/features/tasks/api/use-tasks";
import { TaskStatusSelect } from "@/features/tasks/components/task-status-select";
import { PRIORITY_LABEL, STATUS_LABEL, STATUS_ORDER } from "@/features/tasks/schemas";
import { cn } from "@/lib/utils";

type Props = {
  board: Board;
  timeZone: string;
  canEdit: boolean;
  canChangeStatus: boolean;
  onOpen: (task: Task) => void;
  onMove: (task: Task, status: TaskStatus) => void;
};

function Card({
  task,
  timeZone,
  canEdit,
  canChangeStatus,
  onOpen,
  onMove,
}: { task: Task } & Omit<Props, "board">) {
  return (
    <li
      draggable={canChangeStatus}
      onDragStart={(e) => {
        e.dataTransfer.setData("text/plain", task.id);
        e.dataTransfer.effectAllowed = "move";
      }}
      className={cn(
        "bg-card space-y-2 rounded-md border p-3 text-sm shadow-sm",
        canChangeStatus && "cursor-grab active:cursor-grabbing",
      )}
    >
      {canEdit ? (
        <button
          className="text-left font-medium underline-offset-2 hover:underline"
          onClick={() => onOpen(task)}
        >
          {task.title}
        </button>
      ) : (
        <p className="font-medium">{task.title}</p>
      )}
      <p className="text-muted-foreground text-xs">
        {task.category.name} · {PRIORITY_LABEL[task.priority]}
        {task.assignee ? ` · ${task.assignee.full_name}` : ""}
      </p>
      {task.agreement && (
        <p className="text-muted-foreground text-xs">Acuerdo: {task.agreement.title}</p>
      )}
      {task.due_at && (
        <p className="flex flex-wrap items-center gap-2 text-xs">
          Vence <DateText value={task.due_at} timeZone={timeZone} withTime />
          {task.is_overdue && <StatusBadge tone="danger">Vencida</StatusBadge>}
        </p>
      )}
      {canChangeStatus && <TaskStatusSelect task={task} onChange={(s) => onMove(task, s)} />}
    </li>
  );
}

/**
 * Tablero Kanban. Se puede arrastrar una tarjeta a otra columna o, sin arrastrar (teclado, lector de
 * pantalla, móvil), cambiar su estado con el selector de la tarjeta.
 */
export function TaskBoardView({ board, ...rest }: Props) {
  const [over, setOver] = useState<TaskStatus | null>(null);
  const all = new Map<string, Task>();
  for (const status of STATUS_ORDER) for (const t of columnOf(board, status)) all.set(t.id, t);

  return (
    <div className="space-y-3">
      {board.truncated && (
        <Alert>
          Hay más tareas de las que caben en el tablero. Use la lista y los filtros para verlas
          todas.
        </Alert>
      )}
      <p className="text-muted-foreground text-xs">
        Se muestran las tareas abiertas y las cerradas en los últimos {board.closed_days} días.
        Arrastre una tarjeta o use el selector de estado.
      </p>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {STATUS_ORDER.map((status) => {
          const tasks = columnOf(board, status);
          const headingId = `col-${status}`;
          return (
            <section
              key={status}
              aria-labelledby={headingId}
              onDragOver={(e) => {
                if (!rest.canChangeStatus) return;
                e.preventDefault();
                setOver(status);
              }}
              onDragLeave={() => setOver((cur: TaskStatus | null) => (cur === status ? null : cur))}
              onDrop={(e) => {
                e.preventDefault();
                setOver(null);
                const task = all.get(e.dataTransfer.getData("text/plain"));
                if (task && task.status !== status && rest.canChangeStatus)
                  rest.onMove(task, status);
              }}
              className={cn(
                "bg-muted min-h-24 rounded-lg p-3",
                over === status && "ring-ring ring-2",
              )}
            >
              <h3 id={headingId} className="mb-3 text-sm font-semibold">
                {STATUS_LABEL[status]}{" "}
                <span className="text-muted-foreground">({tasks.length})</span>
              </h3>
              {tasks.length === 0 ? (
                <p className="text-muted-foreground text-xs">Sin tareas.</p>
              ) : (
                <ul className="space-y-2">
                  {tasks.map((t) => (
                    <Card key={t.id} task={t} {...rest} />
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
