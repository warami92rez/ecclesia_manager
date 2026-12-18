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
import { useCategories } from "@/features/lookups/api/use-lookups";
import { useCreateBill, useUpdateBill, type Bill } from "@/features/secretaria/api/use-secretaria";
import {
  billFormSchema,
  emptyBillForm,
  fromBill,
  toBillBody,
  toBillUpdateBody,
  type BillFormValues,
} from "@/features/secretaria/schemas";
import { MONEY_HELP } from "@/lib/money";
import { notifySuccess } from "@/services/notify";

type Props = { bill?: Bill; onDone: (id?: string) => void };

/** Alta de una factura puntual o edición de cualquier factura (incluido registrar el valor facturado). */
export function BillForm({ bill, onDone }: Props) {
  const categories = useCategories("bill");
  const create = useCreateBill();
  const update = useUpdateBill(bill?.id ?? "");
  const mutation = bill ? update : create;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<BillFormValues>({
    resolver: zodResolver(billFormSchema),
    defaultValues: bill ? fromBill(bill) : emptyBillForm(),
  });

  const onSubmit = handleSubmit((values) => {
    const done = (saved: { id: string }) => {
      notifySuccess(bill ? "Factura actualizada." : "Factura registrada.");
      onDone(saved.id);
    };
    if (bill) update.mutate(toBillUpdateBody(values), { onSuccess: done });
    else create.mutate(toBillBody(values), { onSuccess: done });
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos de la factura">
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Concepto" error={errors.title?.message}>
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
        <FormField label="Proveedor" hint="Opcional." error={errors.provider?.message}>
          {(c) => <Input maxLength={200} {...c} {...register("provider")} />}
        </FormField>
        <FormField label="Fecha de vencimiento" error={errors.dueDate?.message}>
          {(c) => <Input type="date" {...c} {...register("dueDate")} />}
        </FormField>
        <FormField label="Número de factura" hint="Opcional." error={errors.invoiceNumber?.message}>
          {(c) => <Input maxLength={80} {...c} {...register("invoiceNumber")} />}
        </FormField>
        <FormField
          label="Valor facturado"
          hint={`${MONEY_HELP} Déjelo vacío si la factura aún no ha llegado («valor por confirmar»).`}
          error={errors.amount?.message}
        >
          {(c) => <Input inputMode="decimal" autoComplete="off" {...c} {...register("amount")} />}
        </FormField>
      </div>
      <FormField label="Notas" hint="Opcional." error={errors.notes?.message}>
        {(c) => <Textarea {...c} {...register("notes")} />}
      </FormField>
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
          {mutation.isPending ? "Guardando…" : bill ? "Guardar cambios" : "Registrar factura"}
        </Button>
      </div>
    </form>
  );
}
