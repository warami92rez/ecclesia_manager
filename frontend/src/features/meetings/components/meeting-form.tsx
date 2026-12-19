"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/features/auth/problem";
import { useMembers, useTimeZone } from "@/features/lookups/api/use-lookups";
import { useSaveMeeting, type MeetingDetail } from "@/features/meetings/api/use-meetings";
import {
  emptyMeetingForm,
  fromMeeting,
  meetingFormSchema,
  toMeetingBody,
  type MeetingFormValues,
} from "@/features/meetings/schemas";
import { notifySuccess } from "@/services/notify";

type Props = { meeting?: MeetingDetail; onDone: (id?: string) => void };

export function MeetingForm({ meeting, onDone }: Props) {
  const timeZone = useTimeZone();
  const members = useMembers();
  const save = useSaveMeeting(meeting?.id);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<MeetingFormValues>({
    resolver: zodResolver(meetingFormSchema),
    defaultValues: meeting ? fromMeeting(meeting, timeZone) : emptyMeetingForm(),
  });

  const onSubmit = handleSubmit((values) =>
    save.mutate(toMeetingBody(values, timeZone), {
      onSuccess: (saved) => {
        notifySuccess(meeting ? "Acta actualizada." : "Acta creada como borrador.");
        onDone(saved.id);
      },
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Datos del acta">
      {save.isError && <Alert variant="destructive">{problemMessage(save.error)}</Alert>}
      <FormField label="Título" error={errors.title?.message}>
        {(c) => <Input maxLength={200} {...c} {...register("title")} />}
      </FormField>
      <FormField label="Fecha y hora de la reunión" error={errors.heldAt?.message}>
        {(c) => <Input type="datetime-local" {...c} {...register("heldAt")} />}
      </FormField>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Asistentes con acceso a la plataforma</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {members.data?.map((m) => (
            <label key={m.id} className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="size-4" value={m.id} {...register("memberIds")} />
              {m.full_name}
            </label>
          ))}
          {members.isPending && <p className="text-muted-foreground text-sm">Cargando…</p>}
        </div>
      </fieldset>
      <FormField
        label="Otros asistentes"
        hint="Personas sin acceso a la plataforma: un nombre por línea."
        error={errors.guests?.message}
      >
        {(c) => <Textarea rows={3} {...c} {...register("guests")} />}
      </FormField>
      <FormField label="Desarrollo" hint="Opcional." error={errors.development?.message}>
        {(c) => <Textarea rows={6} {...c} {...register("development")} />}
      </FormField>
      <FormField label="Decisiones" hint="Opcional." error={errors.decisions?.message}>
        {(c) => <Textarea rows={4} {...c} {...register("decisions")} />}
      </FormField>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={() => onDone()} disabled={save.isPending}>
          Cancelar
        </Button>
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Guardando…" : meeting ? "Guardar cambios" : "Crear acta"}
        </Button>
      </div>
    </form>
  );
}
