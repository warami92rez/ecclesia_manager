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
import { useMembers } from "@/features/lookups/api/use-lookups";
import {
  useCreateProject,
  useUpdateProject,
  type Project,
} from "@/features/projects/api/use-projects";
import {
  emptyProjectForm,
  fromProject,
  projectFormSchema,
  TARGET_KIND_LABEL,
  toProjectBody,
  type ProjectFormValues,
} from "@/features/projects/schemas";
import { MONEY_HELP } from "@/lib/money";
import { notifySuccess } from "@/services/notify";

type Props = { project?: Project; onDone: (id?: string) => void };

export function ProjectForm({ project, onDone }: Props) {
  const members = useMembers();
  const create = useCreateProject();
  const update = useUpdateProject(project?.id ?? "");
  const mutation = project ? update : create;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ProjectFormValues>({
    resolver: zodResolver(projectFormSchema),
    defaultValues: project ? fromProject(project) : emptyProjectForm(),
  });

  const onSubmit = handleSubmit((values) =>
    mutation.mutate(toProjectBody(values), {
      onSuccess: (saved) => {
        notifySuccess(project ? "Proyecto actualizado." : "Proyecto creado.");
        onDone(saved.id);
      },
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos del proyecto">
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Nombre" error={errors.name?.message}>
        {(c) => <Input maxLength={160} {...c} {...register("name")} />}
      </FormField>
      <FormField label="Objetivo" hint="Opcional." error={errors.objective?.message}>
        {(c) => <Textarea rows={2} {...c} {...register("objective")} />}
      </FormField>
      <FormField label="Descripción" hint="Opcional." error={errors.description?.message}>
        {(c) => <Textarea {...c} {...register("description")} />}
      </FormField>
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Responsable" hint="Opcional." error={errors.ownerId?.message}>
          {(c) => (
            <Select {...c} {...register("ownerId")}>
              <option value="">Sin responsable</option>
              {members.data?.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <div />
        <FormField label="Inicio" hint="Opcional." error={errors.startDate?.message}>
          {(c) => <Input type="date" {...c} {...register("startDate")} />}
        </FormField>
        <FormField label="Fecha límite" hint="Opcional." error={errors.dueDate?.message}>
          {(c) => <Input type="date" {...c} {...register("dueDate")} />}
        </FormField>
        <FormField label="Tipo de meta" hint="Opcional." error={errors.targetKind?.message}>
          {(c) => (
            <Select {...c} {...register("targetKind")}>
              <option value="">Sin meta</option>
              {Object.entries(TARGET_KIND_LABEL).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <FormField label="Valor de la meta" hint={MONEY_HELP} error={errors.targetAmount?.message}>
          {(c) => (
            <Input inputMode="decimal" autoComplete="off" {...c} {...register("targetAmount")} />
          )}
        </FormField>
      </div>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button
          type="button"
          variant="outline"
          onClick={() => onDone()}
          disabled={mutation.isPending}
        >
          Cancelar
        </Button>
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Guardando…" : project ? "Guardar cambios" : "Crear proyecto"}
        </Button>
      </div>
    </form>
  );
}
