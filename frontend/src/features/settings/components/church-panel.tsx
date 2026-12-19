"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { problemMessage } from "@/features/auth/problem";
import { useChurchSettings, useSaveChurchSettings } from "@/features/settings/api/use-settings";
import {
  churchFormSchema,
  fromChurch,
  toChurchBody,
  type ChurchFormValues,
} from "@/features/settings/schemas";
import { notifySuccess } from "@/services/notify";

export function ChurchPanel() {
  const settings = useChurchSettings();
  if (settings.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando los datos de la iglesia…
      </p>
    );
  }
  if (settings.isError)
    return <Alert variant="destructive">{problemMessage(settings.error)}</Alert>;
  return <ChurchForm initial={fromChurch(settings.data)} timeZone={settings.data.timezone} />;
}

function ChurchForm({ initial, timeZone }: { initial: ChurchFormValues; timeZone: string }) {
  const save = useSaveChurchSettings();
  const {
    register,
    handleSubmit,
    formState: { errors, isDirty },
    reset,
  } = useForm<ChurchFormValues>({
    resolver: zodResolver(churchFormSchema),
    defaultValues: initial,
  });

  const onSubmit = handleSubmit((values) =>
    save.mutate(toChurchBody(values), {
      onSuccess: (saved) => {
        notifySuccess("Datos de la iglesia guardados.");
        reset(fromChurch(saved));
      },
    }),
  );

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className="max-w-2xl space-y-4"
      aria-label="Datos de la iglesia"
    >
      {save.isError && <Alert variant="destructive">{problemMessage(save.error)}</Alert>}
      <FormField label="Nombre de la iglesia" error={errors.name?.message}>
        {(c) => <Input maxLength={160} {...c} {...register("name")} />}
      </FormField>
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Nombre corto" error={errors.shortName?.message}>
          {(c) => <Input maxLength={60} {...c} {...register("shortName")} />}
        </FormField>
        <FormField label="Ciudad" hint="Opcional." error={errors.city?.message}>
          {(c) => <Input maxLength={100} {...c} {...register("city")} />}
        </FormField>
        <FormField
          label="Hora de los avisos"
          hint={`Hora local de la iglesia (${timeZone}) a la que se generan los avisos del día.`}
          error={errors.reminderTime?.message}
        >
          {(c) => <Input type="time" {...c} {...register("reminderTime")} />}
        </FormField>
        <FormField
          label="Días de anticipación de vencimientos"
          hint="Cuántos días antes avisar de un vencimiento: por ejemplo «7, 3, 1, 0». Máximo 6 valores."
          error={errors.offsets?.message}
        >
          {(c) => <Input inputMode="numeric" autoComplete="off" {...c} {...register("offsets")} />}
        </FormField>
      </div>
      <p className="text-muted-foreground text-sm">
        La zona horaria ({timeZone}) no se cambia desde aquí: moverla alteraría las horas de los
        eventos ya registrados.
      </p>
      <div className="flex justify-end">
        <Button type="submit" disabled={save.isPending || !isDirty}>
          {save.isPending ? "Guardando…" : "Guardar cambios"}
        </Button>
      </div>
    </form>
  );
}
