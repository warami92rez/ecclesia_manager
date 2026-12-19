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
  useAddAgreement,
  useUpdateAgreement,
  type Agreement,
} from "@/features/meetings/api/use-meetings";
import {
  agreementFormSchema,
  emptyAgreementForm,
  toAgreementBody,
  type AgreementFormValues,
} from "@/features/meetings/schemas";
import { notifySuccess } from "@/services/notify";

type Props = { meetingId: string; agreement?: Agreement; onDone: () => void };

export function AgreementForm({ meetingId, agreement, onDone }: Props) {
  const members = useMembers();
  const add = useAddAgreement(meetingId);
  const update = useUpdateAgreement(agreement?.id ?? "");
  const mutation = agreement ? update : add;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AgreementFormValues>({
    resolver: zodResolver(agreementFormSchema),
    defaultValues: agreement
      ? {
          title: agreement.title,
          description: agreement.description ?? "",
          ownerId: agreement.owner?.id ?? "",
          dueDate: agreement.due_date ?? "",
        }
      : emptyAgreementForm(),
  });

  const onSubmit = handleSubmit((values) =>
    mutation.mutate(toAgreementBody(values), {
      onSuccess: () => {
        notifySuccess(agreement ? "Acuerdo actualizado." : "Acuerdo registrado.");
        onDone();
      },
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos del acuerdo">
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Acuerdo" error={errors.title?.message}>
        {(c) => <Input maxLength={200} {...c} {...register("title")} />}
      </FormField>
      <FormField label="Detalle" hint="Opcional." error={errors.description?.message}>
        {(c) => <Textarea rows={3} {...c} {...register("description")} />}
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
        <FormField label="Fecha límite" hint="Opcional." error={errors.dueDate?.message}>
          {(c) => <Input type="date" {...c} {...register("dueDate")} />}
        </FormField>
      </div>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={onDone} disabled={mutation.isPending}>
          Cancelar
        </Button>
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Guardando…" : agreement ? "Guardar cambios" : "Registrar acuerdo"}
        </Button>
      </div>
    </form>
  );
}
