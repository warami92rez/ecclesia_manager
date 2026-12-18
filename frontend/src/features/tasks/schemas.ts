import { z } from "zod";

import type { Task, TaskBody, TaskPriority, TaskStatus } from "@/features/tasks/api/use-tasks";
import { isoToLocal, localToIso } from "@/lib/datetime";

export const STATUS_LABEL: Record<TaskStatus, string> = {
  pending: "Pendiente",
  in_progress: "En curso",
  blocked: "Bloqueada",
  completed: "Completada",
  cancelled: "Cancelada",
};

/** Orden de las columnas del tablero, de izquierda a derecha. */
export const STATUS_ORDER: readonly TaskStatus[] = [
  "pending",
  "in_progress",
  "blocked",
  "completed",
  "cancelled",
];

export const PRIORITY_LABEL: Record<TaskPriority, string> = {
  low: "Baja",
  normal: "Normal",
  high: "Alta",
  urgent: "Urgente",
};

export const PRIORITY_ORDER: readonly TaskPriority[] = ["low", "normal", "high", "urgent"];

const DATETIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;

export const taskFormSchema = z
  .object({
    title: z.string().trim().min(1, "Escriba el título.").max(200, "Máximo 200 caracteres."),
    description: z.string().max(4000, "Máximo 4000 caracteres."),
    observations: z.string().max(4000, "Máximo 4000 caracteres."),
    categoryId: z.string().min(1, "Elija una categoría."),
    assigneeId: z.string(),
    projectId: z.string(),
    startsAt: z.string(),
    dueAt: z.string(),
    priority: z.enum(["low", "normal", "high", "urgent"]),
  })
  .superRefine((v, ctx) => {
    if (v.startsAt && !DATETIME.test(v.startsAt)) {
      ctx.addIssue({
        code: "custom",
        path: ["startsAt"],
        message: "La fecha de inicio no es válida.",
      });
    }
    if (v.dueAt && !DATETIME.test(v.dueAt)) {
      ctx.addIssue({ code: "custom", path: ["dueAt"], message: "La fecha límite no es válida." });
    }
    if (v.startsAt && v.dueAt && DATETIME.test(v.startsAt) && DATETIME.test(v.dueAt)) {
      if (v.dueAt < v.startsAt) {
        ctx.addIssue({
          code: "custom",
          path: ["dueAt"],
          message: "El vencimiento no puede ser anterior al inicio.",
        });
      }
    }
  });

export type TaskFormValues = z.infer<typeof taskFormSchema>;

export function emptyTaskForm(): TaskFormValues {
  return {
    title: "",
    description: "",
    observations: "",
    categoryId: "",
    assigneeId: "",
    projectId: "",
    startsAt: "",
    dueAt: "",
    priority: "normal",
  };
}

export function toTaskBody(v: TaskFormValues, timeZone: string): TaskBody {
  return {
    title: v.title.trim(),
    description: v.description.trim() || null,
    observations: v.observations.trim() || null,
    category_id: v.categoryId,
    assignee_membership_id: v.assigneeId || null,
    project_id: v.projectId || null,
    starts_at: v.startsAt ? localToIso(v.startsAt, timeZone) : null,
    due_at: v.dueAt ? localToIso(v.dueAt, timeZone) : null,
    priority: v.priority,
  };
}

export function fromTask(task: Task, timeZone: string): TaskFormValues {
  return {
    title: task.title,
    description: task.description ?? "",
    observations: task.observations ?? "",
    categoryId: task.category.id,
    assigneeId: task.assignee?.id ?? "",
    projectId: task.project?.id ?? "",
    startsAt: task.starts_at ? isoToLocal(task.starts_at, timeZone) : "",
    dueAt: task.due_at ? isoToLocal(task.due_at, timeZone) : "",
    priority: task.priority,
  };
}
