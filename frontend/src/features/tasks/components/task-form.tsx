"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/features/auth/problem";
import { useMe } from "@/components/layout/session-context";
import { useCategories, useMembers } from "@/features/lookups/api/use-lookups";
import { useProjectOptions } from "@/features/projects/api/use-projects";
import { useCreateTask, useUpdateTask, type Task } from "@/features/tasks/api/use-tasks";
import {
  emptyTaskForm,
  fromTask,
  PRIORITY_LABEL,
  PRIORITY_ORDER,
  taskFormSchema,
  toTaskBody,
  type TaskFormValues,
} from "@/features/tasks/schemas";
import { notifySuccess } from "@/services/notify";

type Props = { timeZone: string; task?: Task; onDone: () => void };

export function TaskForm({ timeZone, task, onDone }: Props) {
  const categories = useCategories("task");
  const members = useMembers();
  // Elegir proyecto exige poder verlos; sin ese permiso el campo no se ofrece (la API también lo validaría).
  const canSeeProjects = useMe().permissions.includes("projects:read");
  const projects = useProjectOptions(canSeeProjects);
  const create = useCreateTask();
  const update = useUpdateTask(task?.id ?? "");
  const mutation = task ? update : create;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<TaskFormValues>({
    resolver: zodResolver(taskFormSchema),
    defaultValues: task ? fromTask(task, timeZone) : emptyTaskForm(),
  });

  const onSubmit = handleSubmit((values) =>
    mutation.mutate(toTaskBody(values, timeZone), {
      onSuccess: () => {
        notifySuccess(task ? "Tarea actualizada." : "Tarea creada.");
        onDone();
      },
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos de la tarea">
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Título" error={errors.title?.message}>
        {(c) => <Input maxLength={200} {...c} {...register("title")} />}
      </FormField>
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Categoría" error={errors.categoryId?.message}>
          {(c) => (
            <Select {...c} {...register("categoryId")}>
              <option value="">Elija una categoría</option>
              {categories.data?.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <FormField label="Responsable" error={errors.assigneeId?.message}>
          {(c) => (
            <Select {...c} {...register("assigneeId")}>
              <option value="">Sin responsable</option>
              {members.data?.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        {canSeeProjects && (
          <FormField label="Proyecto" hint="Opcional." error={errors.projectId?.message}>
            {(c) => (
              <Select {...c} {...register("projectId")}>
                <option value="">Sin proyecto</option>
                {task?.project && !projects.data?.some((p) => p.id === task.project?.id) && (
                  <option value={task.project.id}>{task.project.name}</option>
                )}
                {projects.data?.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
            )}
          </FormField>
        )}
        <FormField label="Prioridad" error={errors.priority?.message}>
          {(c) => (
            <Select {...c} {...register("priority")}>
              {PRIORITY_ORDER.map((p) => (
                <option key={p} value={p}>
                  {PRIORITY_LABEL[p]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        {!canSeeProjects && <div />}
        <FormField label="Inicio" hint="Opcional." error={errors.startsAt?.message}>
          {(c) => <Input type="datetime-local" {...c} {...register("startsAt")} />}
        </FormField>
        <FormField label="Vence" hint="Opcional." error={errors.dueAt?.message}>
          {(c) => <Input type="datetime-local" {...c} {...register("dueAt")} />}
        </FormField>
      </div>
      <p className="text-muted-foreground text-xs">
        Las horas son de la iglesia ({timeZone.replace("_", " ")}).
      </p>
      <FormField label="Descripción" error={errors.description?.message}>
        {(c) => <Textarea {...c} {...register("description")} />}
      </FormField>
      <FormField label="Observaciones" error={errors.observations?.message}>
        {(c) => <Textarea {...c} {...register("observations")} />}
      </FormField>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={onDone} disabled={mutation.isPending}>
          Cancelar
        </Button>
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Guardando…" : task ? "Guardar cambios" : "Crear tarea"}
        </Button>
      </div>
    </form>
  );
}
