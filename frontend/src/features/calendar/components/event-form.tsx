"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";

import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  type EventDetail,
  useCreateEvent,
  useUpdateEvent,
} from "@/features/calendar/api/use-calendar";
import {
  emptyEventForm,
  eventFormSchema,
  fromEvent,
  REMINDER_CHOICES,
  REPEAT_CHOICES,
  toEventBody,
  WEEKDAYS,
  type EventFormValues,
} from "@/features/calendar/schemas";
import { problemMessage } from "@/features/auth/problem";
import { useCategories, useMembers } from "@/features/lookups/api/use-lookups";
import { notifySuccess } from "@/services/notify";

type Props = {
  timeZone: string;
  /** Evento a editar; sin él, se crea uno nuevo. */
  event?: EventDetail;
  /** Fecha inicial (`YYYY-MM-DD`) al crear. */
  initialDate: string;
  onDone: () => void;
};

const CHECK = "size-4 accent-[var(--primary)]";

/** Formulario de evento (crear y editar). Las horas se leen y se envían en la zona de la iglesia. */
export function EventForm({ timeZone, event, initialDate, onDone }: Props) {
  const categories = useCategories("event");
  const members = useMembers();
  const create = useCreateEvent();
  const update = useUpdateEvent(event?.id ?? "");
  const mutation = event ? update : create;

  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors },
  } = useForm<EventFormValues>({
    resolver: zodResolver(eventFormSchema),
    defaultValues: event ? fromEvent(event, timeZone) : emptyEventForm(initialDate),
  });

  const allDay = useWatch({ control, name: "allDay" });
  const repeat = useWatch({ control, name: "repeat" });
  const endMode = useWatch({ control, name: "endMode" });
  const weekdays = useWatch({ control, name: "weekdays" });
  const offsets = useWatch({ control, name: "reminderOffsets" });

  const toggle = (field: "weekdays" | "reminderOffsets", value: number, current: number[]) =>
    setValue(
      field,
      current.includes(value) ? current.filter((v) => v !== value) : [...current, value],
      { shouldDirty: true },
    );

  const onSubmit = handleSubmit((values) => {
    mutation.mutate(toEventBody(values, timeZone), {
      onSuccess: () => {
        notifySuccess(event ? "Evento actualizado." : "Evento creado.");
        onDone();
      },
    });
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos del evento">
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      {event?.recurrence && (
        <Alert>Es un evento que se repite: los cambios se aplican a toda la serie.</Alert>
      )}

      <FormField label="Título" error={errors.title?.message}>
        {(c) => <Input maxLength={200} {...c} {...register("title")} />}
      </FormField>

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

      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className={CHECK} {...register("allDay")} />
        Dura todo el día
      </label>

      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Fecha de inicio" error={errors.startDate?.message}>
          {(c) => <Input type="date" {...c} {...register("startDate")} />}
        </FormField>
        {!allDay && (
          <FormField label="Hora de inicio" error={errors.startTime?.message}>
            {(c) => <Input type="time" {...c} {...register("startTime")} />}
          </FormField>
        )}
        <FormField
          label="Fecha de fin"
          hint="Opcional. Déjela vacía si termina el mismo día."
          error={errors.endDate?.message}
        >
          {(c) => <Input type="date" {...c} {...register("endDate")} />}
        </FormField>
        {!allDay && (
          <FormField label="Hora de fin" hint="Opcional." error={errors.endTime?.message}>
            {(c) => <Input type="time" {...c} {...register("endTime")} />}
          </FormField>
        )}
      </div>
      <p className="text-muted-foreground text-xs">
        Las horas son de la iglesia ({timeZone.replace("_", " ")}).
      </p>

      <FormField label="Responsable" hint="Opcional." error={errors.responsibleId?.message}>
        {(c) => (
          <Select {...c} {...register("responsibleId")}>
            <option value="">Sin responsable</option>
            {members.data?.map((m) => (
              <option key={m.id} value={m.id}>
                {m.full_name}
              </option>
            ))}
          </Select>
        )}
      </FormField>

      <FormField label="Descripción" error={errors.description?.message}>
        {(c) => <Textarea {...c} {...register("description")} />}
      </FormField>

      <fieldset className="space-y-3 rounded-md border p-3">
        <legend className="px-1 text-sm font-medium">Repetición</legend>
        <FormField label="Se repite" error={errors.repeat?.message}>
          {(c) => (
            <Select {...c} {...register("repeat")}>
              {REPEAT_CHOICES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        {repeat !== "none" && (
          <>
            <FormField
              label="Cada cuántos períodos"
              hint="1 = todos; 2 = uno sí y uno no."
              error={errors.interval?.message}
            >
              {(c) => <Input type="number" min={1} max={12} {...c} {...register("interval")} />}
            </FormField>
            {repeat === "weekly" && (
              <fieldset>
                <legend className="mb-1 text-sm font-medium">Días de la semana</legend>
                <div className="flex flex-wrap gap-2">
                  {WEEKDAYS.map((d) => (
                    <label
                      key={d.value}
                      className="flex items-center gap-1.5 rounded-md border px-2 py-1.5 text-sm"
                    >
                      <input
                        type="checkbox"
                        className={CHECK}
                        checked={weekdays.includes(d.value)}
                        onChange={() => toggle("weekdays", d.value, weekdays)}
                        aria-label={d.label}
                      />
                      <span aria-hidden>{d.short}</span>
                    </label>
                  ))}
                </div>
                <p className="text-muted-foreground mt-1 text-xs">
                  Si no marca ninguno, se usa el día de la fecha de inicio.
                </p>
              </fieldset>
            )}
            {repeat === "monthly" && (
              <FormField label="Cada mes, el mismo…">
                {(c) => (
                  <Select {...c} {...register("monthlyMode")}>
                    <option value="month_day">día del mes (p. ej. el 15)</option>
                    <option value="weekday_position">
                      día de la semana (p. ej. el segundo domingo)
                    </option>
                  </Select>
                )}
              </FormField>
            )}
            <FormField label="Termina">
              {(c) => (
                <Select {...c} {...register("endMode")}>
                  <option value="never">Nunca</option>
                  <option value="until">En una fecha</option>
                  <option value="count">Después de cierto número de veces</option>
                </Select>
              )}
            </FormField>
            {endMode === "until" && (
              <FormField label="Último día" error={errors.until?.message}>
                {(c) => <Input type="date" {...c} {...register("until")} />}
              </FormField>
            )}
            {endMode === "count" && (
              <FormField label="Número de veces" error={errors.count?.message}>
                {(c) => <Input type="number" min={1} max={1000} {...c} {...register("count")} />}
              </FormField>
            )}
          </>
        )}
      </fieldset>

      <fieldset className="rounded-md border p-3">
        <legend className="px-1 text-sm font-medium">Avisos</legend>
        <p className="text-muted-foreground mb-2 text-xs">
          Se avisa a la persona responsable y a Secretaría en su bandeja de notificaciones.
        </p>
        <div className="flex flex-wrap gap-3">
          {REMINDER_CHOICES.map((r) => (
            <label key={r.value} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className={CHECK}
                checked={offsets.includes(r.value)}
                onChange={() => toggle("reminderOffsets", r.value, offsets)}
              />
              {r.label}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={onDone} disabled={mutation.isPending}>
          Cancelar
        </Button>
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Guardando…" : event ? "Guardar cambios" : "Crear evento"}
        </Button>
      </div>
    </form>
  );
}
