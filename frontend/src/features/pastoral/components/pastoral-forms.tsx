"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";

import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import {
  usePeople,
  useSavePerson,
  useSaveSpecialDate,
  type Person,
  type SpecialDate,
} from "@/features/pastoral/api/use-pastoral";
import {
  emptyPersonForm,
  emptySpecialDateForm,
  KIND_LABEL,
  MONTHS,
  personFormFrom,
  personFormSchema,
  REMINDER_CHOICES,
  RELATIONSHIP_LABEL,
  specialDateFormFrom,
  specialDateFormSchema,
  toPersonBody,
  toSpecialDateBody,
  type PersonFormValues,
  type SpecialDateFormValues,
} from "@/features/pastoral/schemas";
import { notifySuccess } from "@/services/notify";

const CHECK = "size-4 accent-[var(--primary)]";

function Actions({
  pending,
  label,
  onCancel,
}: {
  pending: boolean;
  label: string;
  onCancel: () => void;
}) {
  return (
    <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
      <Button type="button" variant="outline" onClick={onCancel} disabled={pending}>
        Cancelar
      </Button>
      <Button type="submit" disabled={pending}>
        {pending ? "Guardando…" : label}
      </Button>
    </div>
  );
}

export function PersonForm({ person, onDone }: { person?: Person; onDone: () => void }) {
  const save = useSavePerson(person?.id);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<PersonFormValues>({
    resolver: zodResolver(personFormSchema),
    defaultValues: person ? personFormFrom(person) : emptyPersonForm(),
  });
  const onSubmit = handleSubmit((values) =>
    save.mutate(toPersonBody(values), {
      onSuccess: () => {
        notifySuccess(person ? "Persona actualizada." : "Persona agregada.");
        onDone();
      },
    }),
  );
  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos de la persona">
      {save.isError && <Alert variant="destructive">{problemMessage(save.error)}</Alert>}
      <p className="text-muted-foreground text-sm">
        Solo se guarda el nombre y el parentesco. No se registran datos de contacto, de menores ni
        notas personales.
      </p>
      <FormField label="Nombre" error={errors.displayName?.message}>
        {(c) => <Input maxLength={120} {...c} {...register("displayName")} />}
      </FormField>
      <FormField label="Parentesco" error={errors.relationship?.message}>
        {(c) => (
          <Select {...c} {...register("relationship")}>
            {Object.entries(RELATIONSHIP_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <Actions
        pending={save.isPending}
        label={person ? "Guardar cambios" : "Agregar"}
        onCancel={onDone}
      />
    </form>
  );
}

export function SpecialDateForm({
  specialDate,
  onDone,
}: {
  specialDate?: SpecialDate;
  onDone: () => void;
}) {
  const people = usePeople(false);
  const save = useSaveSpecialDate(specialDate?.id);
  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors },
  } = useForm<SpecialDateFormValues>({
    resolver: zodResolver(specialDateFormSchema),
    defaultValues: specialDate ? specialDateFormFrom(specialDate) : emptySpecialDateForm(),
  });
  const offsets = useWatch({ control, name: "reminderOffsets" });
  const toggle = (value: number) =>
    setValue(
      "reminderOffsets",
      offsets.includes(value) ? offsets.filter((v) => v !== value) : [...offsets, value],
      { shouldDirty: true },
    );
  const onSubmit = handleSubmit((values) =>
    save.mutate(toSpecialDateBody(values), {
      onSuccess: () => {
        notifySuccess(specialDate ? "Fecha actualizada." : "Fecha agregada.");
        onDone();
      },
    }),
  );
  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos de la fecha">
      {save.isError && <Alert variant="destructive">{problemMessage(save.error)}</Alert>}
      <FormField label="Tipo" error={errors.kind?.message}>
        {(c) => (
          <Select {...c} {...register("kind")}>
            {Object.entries(KIND_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <FormField label="Título" error={errors.title?.message}>
        {(c) => <Input maxLength={160} {...c} {...register("title")} />}
      </FormField>
      <FormField label="Persona" hint="Opcional." error={errors.personId?.message}>
        {(c) => (
          <Select {...c} {...register("personId")}>
            <option value="">Sin persona</option>
            {people.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.display_name}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <div className="grid gap-4 sm:grid-cols-3">
        <FormField label="Mes" error={errors.month?.message}>
          {(c) => (
            <Select {...c} {...register("month")}>
              <option value="">Elija</option>
              {MONTHS.map((m, i) => (
                <option key={m} value={i + 1}>
                  {m}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <FormField label="Día" error={errors.day?.message}>
          {(c) => <Input type="number" min={1} max={31} {...c} {...register("day")} />}
        </FormField>
        <FormField
          label="Año"
          hint="Opcional; se recomienda omitirlo en menores."
          error={errors.year?.message}
        >
          {(c) => <Input type="number" min={1900} max={2200} {...c} {...register("year")} />}
        </FormField>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className={CHECK} {...register("recursAnnually")} />
        Se celebra cada año
      </label>
      <fieldset className="rounded-md border p-3">
        <legend className="px-1 text-sm font-medium">Avisos</legend>
        <div className="flex flex-wrap gap-3">
          {REMINDER_CHOICES.map((r) => (
            <label key={r.value} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className={CHECK}
                checked={offsets.includes(r.value)}
                onChange={() => toggle(r.value)}
              />
              {r.label}
            </label>
          ))}
        </div>
      </fieldset>
      <Actions
        pending={save.isPending}
        label={specialDate ? "Guardar cambios" : "Agregar"}
        onCancel={onDone}
      />
    </form>
  );
}
