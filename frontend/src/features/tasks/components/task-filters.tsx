"use client";

import { FormField } from "@/components/shared/form-field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useCategories, useMembers } from "@/features/lookups/api/use-lookups";
import type { TaskFilters, TaskPriority, TaskStatus } from "@/features/tasks/api/use-tasks";
import {
  PRIORITY_LABEL,
  PRIORITY_ORDER,
  STATUS_LABEL,
  STATUS_ORDER,
} from "@/features/tasks/schemas";

type Props = {
  value: TaskFilters;
  onChange: (next: TaskFilters) => void;
  /** El tablero ya agrupa por estado y no filtra por vencimiento. */
  board?: boolean;
  /** Quien solo ve sus tareas no necesita filtrar por responsable. */
  canFilterAssignee: boolean;
};

export function TaskFiltersBar({ value, onChange, board = false, canFilterAssignee }: Props) {
  const categories = useCategories("task");
  const members = useMembers(canFilterAssignee);
  const set = (patch: Partial<TaskFilters>) => onChange({ ...value, ...patch });
  return (
    <form
      role="search"
      aria-label="Filtrar tareas"
      onSubmit={(e) => e.preventDefault()}
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
    >
      <FormField label="Buscar">
        {(c) => (
          <Input
            type="search"
            placeholder="Título o descripción"
            maxLength={100}
            {...c}
            value={value.q}
            onChange={(e) => set({ q: e.target.value })}
          />
        )}
      </FormField>
      {!board && (
        <FormField label="Estado">
          {(c) => (
            <Select
              {...c}
              value={value.status[0] ?? ""}
              onChange={(e) =>
                set({ status: e.target.value ? [e.target.value as TaskStatus] : [] })
              }
            >
              <option value="">Todos</option>
              {STATUS_ORDER.map((s) => (
                <option key={s} value={s}>
                  {STATUS_LABEL[s]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
      )}
      {canFilterAssignee && (
        <FormField label="Responsable">
          {(c) => (
            <Select
              {...c}
              value={value.assigneeId}
              onChange={(e) => set({ assigneeId: e.target.value })}
            >
              <option value="">Todos</option>
              {members.data?.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name}
                </option>
              ))}
            </Select>
          )}
        </FormField>
      )}
      <FormField label="Prioridad">
        {(c) => (
          <Select
            {...c}
            value={value.priority}
            onChange={(e) => set({ priority: e.target.value as TaskPriority | "" })}
          >
            <option value="">Todas</option>
            {PRIORITY_ORDER.map((p) => (
              <option key={p} value={p}>
                {PRIORITY_LABEL[p]}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <FormField label="Categoría">
        {(c) => (
          <Select
            {...c}
            value={value.categoryId}
            onChange={(e) => set({ categoryId: e.target.value })}
          >
            <option value="">Todas</option>
            {categories.data?.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      {!board && (
        <FormField label="Vencimiento">
          {(c) => (
            <Select
              {...c}
              value={value.due}
              onChange={(e) => set({ due: e.target.value as TaskFilters["due"] })}
            >
              <option value="">Cualquiera</option>
              <option value="overdue">Vencidas</option>
              <option value="upcoming">Por vencer</option>
              <option value="none">Sin fecha</option>
            </Select>
          )}
        </FormField>
      )}
    </form>
  );
}
