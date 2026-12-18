"use client";

import { Select } from "@/components/ui/select";
import type { Task, TaskStatus } from "@/features/tasks/api/use-tasks";
import { STATUS_LABEL, STATUS_ORDER } from "@/features/tasks/schemas";

/**
 * Cambio de estado con teclado, lector de pantalla y pantallas táctiles (alternativa al arrastre).
 * Se ofrecen todos los estados: las transiciones permitidas las decide el backend y, si rechaza una,
 * la interfaz lo explica y deja la tarea como estaba.
 */
export function TaskStatusSelect({
  task,
  onChange,
  disabled,
}: {
  task: Task;
  onChange: (status: TaskStatus) => void;
  disabled?: boolean;
}) {
  return (
    <Select
      aria-label={`Estado de «${task.title}»`}
      className="h-9 w-auto min-w-36"
      value={task.status}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value as TaskStatus)}
    >
      {STATUS_ORDER.map((s) => (
        <option key={s} value={s}>
          {STATUS_LABEL[s]}
        </option>
      ))}
    </Select>
  );
}
