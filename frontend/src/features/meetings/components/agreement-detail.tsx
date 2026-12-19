"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { useMe } from "@/components/layout/session-context";
import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/features/auth/problem";
import { useCategories } from "@/features/lookups/api/use-lookups";
import {
  useAgreement,
  useConvertAgreement,
  usePostAgreementUpdate,
  type AgreementStatus,
} from "@/features/meetings/api/use-meetings";
import {
  AGREEMENT_STATUS_LABEL,
  AGREEMENT_STATUS_ORDER,
  followUpSchema,
  type FollowUpValues,
} from "@/features/meetings/schemas";
import { useProjectOptions } from "@/features/projects/api/use-projects";
import {
  STATUS_LABEL as TASK_STATUS_LABEL,
  PRIORITY_LABEL,
  PRIORITY_ORDER,
} from "@/features/tasks/schemas";
import { notifySuccess } from "@/services/notify";

export const AGREEMENT_TONE: Record<AgreementStatus, "neutral" | "success" | "warning" | "danger"> =
  { open: "neutral", in_progress: "warning", completed: "success", cancelled: "neutral" };

type Props = { agreementId: string; timeZone: string; onEdit: () => void };

export function AgreementDetailView({ agreementId, timeZone, onEdit }: Props) {
  const me = useMe();
  const canWrite = me.permissions.includes("meetings:write");
  const canConvert = canWrite && me.permissions.includes("tasks:write");
  const agreement = useAgreement(agreementId);
  const post = usePostAgreementUpdate(agreementId);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FollowUpValues>({
    resolver: zodResolver(followUpSchema),
    defaultValues: { body: "", status: "" },
  });

  if (agreement.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando el acuerdo…
      </p>
    );
  }
  if (agreement.isError) {
    return <Alert variant="destructive">{problemMessage(agreement.error)}</Alert>;
  }
  const a = agreement.data;
  const closed = a.status === "completed" || a.status === "cancelled";

  const submit = handleSubmit((v) =>
    post.mutate(
      { body: v.body.trim(), status: (v.status || null) as AgreementStatus | null },
      {
        onSuccess: () => {
          notifySuccess("Seguimiento registrado.");
          reset({ body: "", status: "" });
        },
      },
    ),
  );

  return (
    <div className="space-y-6">
      <h3 className="text-xl font-semibold">{a.title}</h3>
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge tone={AGREEMENT_TONE[a.status]}>
          {AGREEMENT_STATUS_LABEL[a.status]}
        </StatusBadge>
        {a.is_overdue && <StatusBadge tone="danger">Atrasado</StatusBadge>}
      </div>
      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        {a.description && (
          <div className="sm:col-span-2">
            <dt className="text-muted-foreground">Detalle</dt>
            <dd className="whitespace-pre-line">{a.description}</dd>
          </div>
        )}
        <div>
          <dt className="text-muted-foreground">Responsable</dt>
          <dd>{a.owner?.full_name ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Fecha límite</dt>
          <dd>{a.due_date ? <DateText value={a.due_date} /> : "—"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Acta</dt>
          <dd>{a.meeting.title}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Tarea</dt>
          <dd>
            {a.task ? (
              <Link href="/tareas" className="underline">
                {a.task.title} · {TASK_STATUS_LABEL[a.task.status]}
              </Link>
            ) : (
              "Sin tarea"
            )}
          </dd>
        </div>
      </dl>

      {canWrite && (
        <div className="flex justify-end">
          <Button variant="outline" size="sm" onClick={onEdit}>
            Editar acuerdo
          </Button>
        </div>
      )}

      {canConvert && !a.task && !closed && <ConvertForm agreementId={a.id} title={a.title} />}

      <section aria-labelledby="agr-follow" className="space-y-3">
        <h3 id="agr-follow" className="font-semibold">
          Seguimiento
        </h3>
        {canWrite && (
          <form
            onSubmit={submit}
            noValidate
            className="space-y-3"
            aria-label="Registrar seguimiento"
          >
            {post.isError && <Alert variant="destructive">{problemMessage(post.error)}</Alert>}
            <FormField label="Novedad" error={errors.body?.message}>
              {(c) => <Textarea rows={3} {...c} {...register("body")} />}
            </FormField>
            <FormField label="Cambiar el estado" hint="Opcional.">
              {(c) => (
                <Select {...c} {...register("status")}>
                  <option value="">Mantener «{AGREEMENT_STATUS_LABEL[a.status]}»</option>
                  {AGREEMENT_STATUS_ORDER.filter((s) => s !== a.status).map((s) => (
                    <option key={s} value={s}>
                      {AGREEMENT_STATUS_LABEL[s]}
                    </option>
                  ))}
                </Select>
              )}
            </FormField>
            <div className="flex justify-end">
              <Button type="submit" disabled={post.isPending}>
                {post.isPending ? "Guardando…" : "Registrar seguimiento"}
              </Button>
            </div>
          </form>
        )}
        {a.updates.length === 0 ? (
          <p className="text-muted-foreground text-sm">Aún no hay seguimiento.</p>
        ) : (
          <ol className="divide-y text-sm">
            {a.updates.map((u) => (
              <li key={u.id} className="space-y-1 py-3">
                <p className="whitespace-pre-line">{u.body}</p>
                <p className="text-muted-foreground text-xs">
                  {AGREEMENT_STATUS_LABEL[u.status_snapshot]} · {u.author ?? "—"} ·{" "}
                  <DateText value={u.created_at} timeZone={timeZone} withTime />
                </p>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}

function ConvertForm({ agreementId, title }: { agreementId: string; title: string }) {
  const [open, setOpen] = useState(false);
  const me = useMe();
  const categories = useCategories("task", open);
  const projects = useProjectOptions(open && me.permissions.includes("projects:read"));
  const convert = useConvertAgreement(agreementId);
  const [values, setValues] = useState({ categoryId: "", projectId: "", priority: "normal" });

  if (!open) {
    return (
      <div className="bg-muted/40 flex flex-wrap items-center justify-between gap-3 rounded-md border p-3 text-sm">
        <p>Convierta este acuerdo en una tarea con responsable y fecha.</p>
        <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
          Convertir en tarea
        </Button>
      </div>
    );
  }
  return (
    <form
      aria-label="Convertir en tarea"
      className="space-y-3 rounded-md border p-3"
      onSubmit={(e) => {
        e.preventDefault();
        convert.mutate(
          {
            category_id: values.categoryId,
            project_id: values.projectId || null,
            priority: values.priority as "low" | "normal" | "high" | "urgent",
          },
          {
            onSuccess: () => {
              notifySuccess(`Se creó la tarea «${title}».`);
              setOpen(false);
            },
          },
        );
      }}
    >
      <p className="text-muted-foreground text-sm">
        La tarea copia el título, el detalle, el responsable y la fecha límite del acuerdo.
      </p>
      {convert.isError && <Alert variant="destructive">{problemMessage(convert.error)}</Alert>}
      <FormField label="Categoría de la tarea">
        {(c) => (
          <Select
            {...c}
            required
            value={values.categoryId}
            onChange={(e) => setValues({ ...values, categoryId: e.target.value })}
          >
            <option value="">Elija una categoría</option>
            {categories.data?.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField label="Prioridad">
          {(c) => (
            <Select
              {...c}
              value={values.priority}
              onChange={(e) => setValues({ ...values, priority: e.target.value })}
            >
              {PRIORITY_ORDER.map((p) => (
                <option key={p} value={p}>
                  {PRIORITY_LABEL[p]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        {projects.data && (
          <FormField label="Proyecto" hint="Opcional.">
            {(c) => (
              <Select
                {...c}
                value={values.projectId}
                onChange={(e) => setValues({ ...values, projectId: e.target.value })}
              >
                <option value="">Sin proyecto</option>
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
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={() => setOpen(false)}>
          Cancelar
        </Button>
        <Button type="submit" disabled={!values.categoryId || convert.isPending}>
          {convert.isPending ? "Creando…" : "Crear la tarea"}
        </Button>
      </div>
    </form>
  );
}
