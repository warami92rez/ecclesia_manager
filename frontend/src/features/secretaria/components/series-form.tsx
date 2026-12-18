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
import {
  useCreateSeries,
  useUpdateSeries,
  type RecurringBill,
} from "@/features/secretaria/api/use-secretaria";
import {
  emptySeriesForm,
  fromSeries,
  seriesFormSchema,
  toSeriesBody,
  type SeriesFormValues,
} from "@/features/secretaria/schemas";
import { MONEY_HELP } from "@/lib/money";
import { notifySuccess } from "@/services/notify";

type Props = { series?: RecurringBill; onDone: () => void };

export function SeriesForm({ series, onDone }: Props) {
  const categories = useCategories("bill");
  const create = useCreateSeries();
  const update = useUpdateSeries(series?.id ?? "");
  const mutation = series ? update : create;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SeriesFormValues>({
    resolver: zodResolver(seriesFormSchema),
    defaultValues: series ? fromSeries(series) : emptySeriesForm(),
  });

  const onSubmit = handleSubmit((values) =>
    mutation.mutate(toSeriesBody(values), {
      onSuccess: () => {
        notifySuccess(
          series
            ? "Factura recurrente actualizada."
            : "Factura recurrente creada; se generaron sus próximos periodos.",
        );
        onDone();
      },
    }),
  );

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className="space-y-4"
      aria-label="Datos de la factura recurrente"
    >
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Concepto" error={errors.title?.message}>
        {(c) => (
          <Input maxLength={200} placeholder="Ej.: Acueducto" {...c} {...register("title")} />
        )}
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
        <FormField
          label="Día de vencimiento de cada mes"
          hint="Si el mes es más corto, vence su último día."
          error={errors.dayOfMonth?.message}
        >
          {(c) => <Input inputMode="numeric" maxLength={2} {...c} {...register("dayOfMonth")} />}
        </FormField>
        <FormField
          label="Valor esperado"
          hint={`${MONEY_HELP} Opcional: es solo una referencia; el valor real se registra al llegar la factura.`}
          error={errors.expectedAmount?.message}
        >
          {(c) => (
            <Input inputMode="decimal" autoComplete="off" {...c} {...register("expectedAmount")} />
          )}
        </FormField>
        <FormField label="Desde" error={errors.startDate?.message}>
          {(c) => <Input type="date" {...c} {...register("startDate")} />}
        </FormField>
        <FormField label="Hasta" hint="Opcional." error={errors.endDate?.message}>
          {(c) => <Input type="date" {...c} {...register("endDate")} />}
        </FormField>
      </div>
      <FormField label="Notas" hint="Opcional." error={errors.notes?.message}>
        {(c) => <Textarea {...c} {...register("notes")} />}
      </FormField>
      <p className="text-muted-foreground text-xs">
        Cada mes se genera una factura con «valor por confirmar». Los cambios aquí afectan solo a
        los periodos que aún no se han generado.
      </p>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={onDone} disabled={mutation.isPending}>
          Cancelar
        </Button>
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending
            ? "Guardando…"
            : series
              ? "Guardar cambios"
              : "Crear factura recurrente"}
        </Button>
      </div>
    </form>
  );
}
