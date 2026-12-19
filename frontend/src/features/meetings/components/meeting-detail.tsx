"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DateText } from "@/components/shared/date-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { problemMessage } from "@/features/auth/problem";
import { AGREEMENT_TONE } from "@/features/meetings/components/agreement-detail";
import { useApproveMeeting, useMeeting } from "@/features/meetings/api/use-meetings";
import { AGREEMENT_STATUS_LABEL, MEETING_STATUS_LABEL } from "@/features/meetings/schemas";
import { notifyApiError, notifySuccess } from "@/services/notify";

type Props = {
  meetingId: string;
  timeZone: string;
  onEdit: () => void;
  onAddAgreement: () => void;
  onOpenAgreement: (id: string) => void;
};

export function MeetingDetailView({
  meetingId,
  timeZone,
  onEdit,
  onAddAgreement,
  onOpenAgreement,
}: Props) {
  const me = useMe();
  const canWrite = me.permissions.includes("meetings:write");
  const meeting = useMeeting(meetingId);
  const approve = useApproveMeeting(meetingId);
  const [confirm, setConfirm] = useState<"approve" | "reopen" | null>(null);

  if (meeting.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando el acta…
      </p>
    );
  }
  if (meeting.isError) return <Alert variant="destructive">{problemMessage(meeting.error)}</Alert>;
  const m = meeting.data;
  const approved = m.status === "approved";

  return (
    <div className="space-y-6">
      <h3 className="text-xl font-semibold">{m.title}</h3>
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge tone={approved ? "success" : "warning"}>
          {MEETING_STATUS_LABEL[m.status]}
        </StatusBadge>
        <span className="text-muted-foreground text-sm">
          <DateText value={m.held_at} timeZone={timeZone} withTime />
        </span>
      </div>

      {approved && (
        <Alert>
          Acta aprobada
          {m.approved_at && (
            <>
              {" "}
              el <DateText value={m.approved_at} timeZone={timeZone} withTime />
            </>
          )}
          . No se puede editar; si hay un error, se puede reabrir para corregirla y queda
          registrado.
        </Alert>
      )}

      {canWrite && (
        <div className="flex flex-wrap justify-end gap-2">
          {!approved && (
            <Button variant="outline" size="sm" onClick={onEdit}>
              Editar acta
            </Button>
          )}
          {approved ? (
            <Button variant="outline" size="sm" onClick={() => setConfirm("reopen")}>
              Reabrir para corregir
            </Button>
          ) : (
            <Button size="sm" onClick={() => setConfirm("approve")}>
              Aprobar acta
            </Button>
          )}
        </div>
      )}

      <section aria-labelledby="mt-attendees" className="space-y-1">
        <h3 id="mt-attendees" className="font-semibold">
          Asistentes ({m.participants_count})
        </h3>
        {m.participants.length === 0 ? (
          <p className="text-muted-foreground text-sm">No se registraron asistentes.</p>
        ) : (
          <p className="text-sm">{m.participants.map((p) => p.display_name).join(", ")}</p>
        )}
      </section>

      {m.development && (
        <section aria-labelledby="mt-dev" className="space-y-1">
          <h3 id="mt-dev" className="font-semibold">
            Desarrollo
          </h3>
          <p className="text-sm whitespace-pre-line">{m.development}</p>
        </section>
      )}
      {m.decisions && (
        <section aria-labelledby="mt-dec" className="space-y-1">
          <h3 id="mt-dec" className="font-semibold">
            Decisiones
          </h3>
          <p className="text-sm whitespace-pre-line">{m.decisions}</p>
        </section>
      )}

      <section aria-labelledby="mt-agreements" className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <h3 id="mt-agreements" className="font-semibold">
            Acuerdos ({m.agreements_count})
          </h3>
          {canWrite && (
            <Button variant="outline" size="sm" onClick={onAddAgreement}>
              <Plus className="size-4" aria-hidden />
              Agregar acuerdo
            </Button>
          )}
        </div>
        {m.agreements.length === 0 ? (
          <p className="text-muted-foreground text-sm">Esta acta aún no tiene acuerdos.</p>
        ) : (
          <ul className="divide-y text-sm">
            {m.agreements.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <button
                  className="text-left font-medium underline-offset-2 hover:underline"
                  onClick={() => onOpenAgreement(a.id)}
                >
                  {a.title}
                </button>
                <span className="flex flex-wrap items-center gap-2">
                  <span className="text-muted-foreground">
                    {a.owner?.full_name ?? "Sin responsable"}
                  </span>
                  {a.due_date && <DateText value={a.due_date} className="text-muted-foreground" />}
                  <StatusBadge tone={AGREEMENT_TONE[a.status]}>
                    {AGREEMENT_STATUS_LABEL[a.status]}
                  </StatusBadge>
                  {a.is_overdue && <StatusBadge tone="danger">Atrasado</StatusBadge>}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <ConfirmDialog
        open={confirm !== null}
        onOpenChange={(open) => !open && setConfirm(null)}
        title={confirm === "approve" ? "¿Aprobar esta acta?" : "¿Reabrir esta acta?"}
        description={
          confirm === "approve"
            ? "Una vez aprobada no se podrá editar. Los acuerdos seguirán teniendo seguimiento."
            : "Volverá a ser un borrador editable. Queda registrado quién la reabrió y cuándo."
        }
        confirmLabel={confirm === "approve" ? "Aprobar acta" : "Reabrir acta"}
        busy={approve.isPending}
        onConfirm={() =>
          approve.mutate(confirm === "approve", {
            onSuccess: () => {
              notifySuccess(confirm === "approve" ? "Acta aprobada." : "Acta reabierta.");
              setConfirm(null);
            },
            onError: (error) => {
              notifyApiError(error);
              setConfirm(null);
            },
          })
        }
      />
    </div>
  );
}
