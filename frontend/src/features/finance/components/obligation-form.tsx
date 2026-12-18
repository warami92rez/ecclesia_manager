"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { useMe } from "@/components/layout/session-context";
import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/features/auth/problem";
import {
  useCreateObligation,
  useUpdateObligation,
  type Obligation,
} from "@/features/finance/api/use-finance";
import {
  emptyObligationForm,
  fromObligation,
  obligationFormSchema,
  toObligationBody,
  type ObligationFormValues,
} from "@/features/finance/obligation-schema";
import { useProjectOptions } from "@/features/projects/api/use-projects";
import { MONEY_HELP } from "@/lib/money";
import { notifySuccess } from "@/services/notify";

type Props = { obligation?: Obligation; onDone: (id?: string) => void };

export function ObligationForm({ obligation, onDone }: Props) {
  const canSeeProjects = useMe().permissions.includes("projects:read");
  const projects = useProjectOptions(canSeeProjects);
  const create = useCreateObligation();
  const update = useUpdateObligation(obligation?.id ?? "");
  const mutation = obligation ? update : create;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ObligationFormValues>({
    resolver: zodResolver(obligationFormSchema),
    defaultValues: obligation ? fromObligation(obligation) : emptyObligationForm(),
  });

  const onSubmit = handleSubmit((values) =>
    mutation.mutate(toObligationBody(values), {
      onSuccess: (saved) => {
        notifySuccess(obligation ? "Obligación actualizada." : "Obligación registrada.");
        onDone(saved.id);
      },
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos de la obligación">
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Concepto" error={errors.title?.message}>
        {(c) => <Input maxLength={200} {...c} {...register("title")} />}
      </FormField>
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="A quién se le debe" hint="Opcional." error={errors.counterparty?.message}>
          {(c) => <Input maxLength={200} {...c} {...register("counterparty")} />}
        </FormField>
        <FormField label="Referencia" hint="Opcional." error={errors.reference?.message}>
          {(c) => <Input maxLength={120} {...c} {...register("reference")} />}
        </FormField>
        <FormField label="Valor total" hint={MONEY_HELP} error={errors.amountTotal?.message}>
          {(c) => (
            <Input inputMode="decimal" autoComplete="off" {...c} {...register("amountTotal")} />
          )}
        </FormField>
        <FormField label="Fecha de vencimiento" error={errors.dueDate?.message}>
          {(c) => <Input type="date" {...c} {...register("dueDate")} />}
        </FormField>
        {canSeeProjects && (
          <FormField label="Proyecto" hint="Opcional." error={errors.projectId?.message}>
            {(c) => (
              <Select {...c} {...register("projectId")}>
                <option value="">Sin proyecto</option>
                {obligation?.project &&
                  !projects.data?.some((p) => p.id === obligation.project?.id) && (
                    <option value={obligation.project.id}>{obligation.project.name}</option>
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
      </div>
      <FormField label="Notas" hint="Opcional." error={errors.notes?.message}>
        {(c) => <Textarea {...c} {...register("notes")} />}
      </FormField>
      <p className="text-muted-foreground text-xs">
        Los pagos se registran después, desde el detalle. Soportes y comprobantes en archivo
        llegarán cuando se defina el almacenamiento.
      </p>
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
          {mutation.isPending
            ? "Guardando…"
            : obligation
              ? "Guardar cambios"
              : "Registrar obligación"}
        </Button>
      </div>
    </form>
  );
}
