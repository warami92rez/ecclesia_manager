"use client";

import { useState } from "react";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  useCancelOccurrence,
  useEvent,
  useEventAction,
  type Occurrence,
} from "@/features/calendar/api/use-calendar";
import { describeRecurrence } from "@/features/calendar/recurrence-text";
import { REMINDER_CHOICES } from "@/features/calendar/schemas";
import { problemMessage } from "@/features/auth/problem";
import { formatDateTime } from "@/lib/datetime";
import { notifySuccess } from "@/services/notify";

type Confirm = "occurrence" | "series" | null;

type Props = {
  occurrence: Occurrence;
  timeZone: string;
  canWrite: boolean;
  onEdit: () => void;
  onClose: () => void;
};

const STATUS_LABEL = { scheduled: "Programado", completed: "Realizado", cancelled: "Cancelado" };

/** Detalle de una ocurrencia con las acciones que permite su estado. Nunca calcula fechas: usa lo que da la API. */
export function EventDetail({ occurrence, timeZone, canWrite, onEdit, onClose }: Props) {
  const event = useEvent(occurrence.event_id);
  const action = useEventAction();
  const cancelOccurrence = useCancelOccurrence();
  const [confirm, setConfirm] = useState<Confirm>(null);

  if (event.isPending) return <p role="status">Cargando el evento…</p>;
  if (event.isError) {
    return <Alert variant="destructive">{problemMessage(event.error)}</Alert>;
  }
  const detail = event.data;
  const recurring = detail.recurrence !== null;
  const error = action.error ?? cancelOccurrence.error;

  const run = (kind: "cancel" | "complete" | "reopen", message: string) =>
    action.mutate(
      { eventId: detail.id, action: kind },
      {
        onSuccess: () => {
          notifySuccess(message);
          setConfirm(null);
          onClose();
        },
        onError: () => setConfirm(null),
      },
    );

  const when = occurrence.all_day
    ? formatDateTime(occurrence.starts_at, timeZone, true)
    : `${formatDateTime(occurrence.starts_at, timeZone)}${
        occurrence.ends_at ? ` — ${formatDateTime(occurrence.ends_at, timeZone)}` : ""
      }`;

  return (
    <div className="space-y-4">
      {error && <Alert variant="destructive">{problemMessage(error)}</Alert>}
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
        <dt className="text-muted-foreground">Estado</dt>
        <dd>
          <StatusBadge
            tone={
              detail.status === "completed"
                ? "success"
                : detail.status === "cancelled"
                  ? "danger"
                  : "neutral"
            }
          >
            {STATUS_LABEL[detail.status]}
          </StatusBadge>
        </dd>
        <dt className="text-muted-foreground">Cuándo</dt>
        <dd>{when}</dd>
        <dt className="text-muted-foreground">Categoría</dt>
        <dd>{detail.category.name}</dd>
        <dt className="text-muted-foreground">Repetición</dt>
        <dd>{describeRecurrence(detail.recurrence)}</dd>
        {detail.responsible && (
          <>
            <dt className="text-muted-foreground">Responsable</dt>
            <dd>{detail.responsible.full_name}</dd>
          </>
        )}
        {detail.reminder_offsets.length > 0 && (
          <>
            <dt className="text-muted-foreground">Avisos</dt>
            <dd>
              {REMINDER_CHOICES.filter((r) => detail.reminder_offsets.includes(r.value))
                .map((r) => r.label.toLowerCase())
                .join(", ")}
            </dd>
          </>
        )}
        {detail.description && (
          <>
            <dt className="text-muted-foreground">Descripción</dt>
            <dd className="whitespace-pre-wrap">{detail.description}</dd>
          </>
        )}
      </dl>

      {canWrite && detail.status !== "cancelled" && (
        <div className="flex flex-wrap gap-2 border-t pt-4">
          <Button variant="outline" onClick={onEdit}>
            {recurring ? "Editar la serie" : "Editar"}
          </Button>
          {!recurring && detail.status === "scheduled" && (
            <Button
              variant="outline"
              disabled={action.isPending}
              onClick={() => run("complete", "Evento marcado como realizado.")}
            >
              Marcar como realizado
            </Button>
          )}
          {!recurring && detail.status === "completed" && (
            <Button
              variant="outline"
              disabled={action.isPending}
              onClick={() => run("reopen", "Evento reabierto.")}
            >
              Reabrir
            </Button>
          )}
          {recurring && (
            <Button variant="outline" onClick={() => setConfirm("occurrence")}>
              Cancelar solo esta fecha
            </Button>
          )}
          <Button variant="destructive" onClick={() => setConfirm("series")}>
            {recurring ? "Cancelar toda la serie" : "Cancelar evento"}
          </Button>
        </div>
      )}

      <ConfirmDialog
        open={confirm === "occurrence"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="¿Cancelar solo esta fecha?"
        description="Las demás fechas de la serie se mantienen."
        confirmLabel="Cancelar esta fecha"
        cancelLabel="Volver"
        destructive
        busy={cancelOccurrence.isPending}
        onConfirm={() =>
          cancelOccurrence.mutate(
            { eventId: detail.id, originalStart: occurrence.original_start },
            {
              onSuccess: () => {
                notifySuccess("Se canceló esa fecha.");
                setConfirm(null);
                onClose();
              },
              onError: () => setConfirm(null),
            },
          )
        }
      />
      <ConfirmDialog
        open={confirm === "series"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title={recurring ? "¿Cancelar toda la serie?" : "¿Cancelar el evento?"}
        description="El evento dejará de aparecer en el calendario y no se enviarán sus avisos. Esta acción no se puede deshacer."
        confirmLabel={recurring ? "Cancelar la serie" : "Cancelar el evento"}
        cancelLabel="Volver"
        destructive
        busy={action.isPending}
        onConfirm={() => run("cancel", "Evento cancelado.")}
      />
    </div>
  );
}
