"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useMe } from "@/components/layout/session-context";
import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { MoneyText } from "@/components/shared/money-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { problemMessage } from "@/features/auth/problem";
import { INFORMATIVE_NOTE } from "@/features/finance/schemas";
import {
  useArchiveProject,
  usePostProjectUpdate,
  useProject,
  type ProjectStatus,
} from "@/features/projects/api/use-projects";
import { STATUS_LABEL, STATUS_ORDER, TARGET_KIND_LABEL } from "@/features/projects/schemas";
import { EMPTY_FILTERS, useTasks } from "@/features/tasks/api/use-tasks";
import { STATUS_LABEL as TASK_STATUS_LABEL } from "@/features/tasks/schemas";
import { notifyApiError, notifySuccess } from "@/services/notify";

const updateSchema = z.object({
  body: z.string().trim().min(1, "Escriba la novedad.").max(4000, "Máximo 4000 caracteres."),
  status: z.string(),
});
type UpdateValues = z.infer<typeof updateSchema>;

type Props = { projectId: string; timeZone: string; onEdit: () => void };

export function ProjectDetailView({ projectId, timeZone, onEdit }: Props) {
  const me = useMe();
  const canWrite = me.permissions.includes("projects:write");
  const canSeeTasks = me.permissions.includes("tasks:read");
  const project = useProject(projectId);
  const post = usePostProjectUpdate(projectId);
  const archive = useArchiveProject(projectId);
  const tasks = useTasks({ ...EMPTY_FILTERS, projectId }, 1);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<UpdateValues>({
    resolver: zodResolver(updateSchema),
    defaultValues: { body: "", status: "" },
  });

  if (project.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando el proyecto…
      </p>
    );
  }
  if (project.isError) return <Alert variant="destructive">{problemMessage(project.error)}</Alert>;
  const p = project.data;

  const submit = handleSubmit((v) =>
    post.mutate(
      { body: v.body.trim(), status: (v.status || null) as ProjectStatus | null },
      {
        onSuccess: () => {
          notifySuccess("Novedad publicada.");
          reset({ body: "", status: "" });
        },
      },
    ),
  );

  return (
    <div className="space-y-6">
      <h3 className="text-xl font-semibold">{p.name}</h3>
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge
          tone={p.status === "completed" ? "success" : p.is_overdue ? "danger" : "neutral"}
        >
          {STATUS_LABEL[p.status]}
        </StatusBadge>
        {p.is_overdue && <StatusBadge tone="danger">Atrasado</StatusBadge>}
        {p.archived && <StatusBadge tone="neutral">Archivado</StatusBadge>}
      </div>

      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        {p.objective && (
          <div className="sm:col-span-2">
            <dt className="text-muted-foreground">Objetivo</dt>
            <dd>{p.objective}</dd>
          </div>
        )}
        {p.description && (
          <div className="sm:col-span-2">
            <dt className="text-muted-foreground">Descripción</dt>
            <dd className="whitespace-pre-line">{p.description}</dd>
          </div>
        )}
        <div>
          <dt className="text-muted-foreground">Responsable</dt>
          <dd>{p.owner?.full_name ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Fechas</dt>
          <dd>
            {p.start_date ? <DateText value={p.start_date} /> : "—"} →{" "}
            {p.due_date ? <DateText value={p.due_date} /> : "—"}
          </dd>
        </div>
        {p.target_kind && p.target_amount && (
          <div>
            <dt className="text-muted-foreground">{TARGET_KIND_LABEL[p.target_kind]}</dt>
            <dd>
              <MoneyText value={p.target_amount} />
            </dd>
          </div>
        )}
      </dl>

      {p.finance && (
        <section aria-labelledby="proj-finance" className="space-y-2">
          <h3 id="proj-finance" className="font-semibold">
            Compromisos del proyecto
          </h3>
          <dl className="grid gap-3 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-muted-foreground">Comprometido</dt>
              <dd className="font-medium">
                <MoneyText value={p.finance.committed} />
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Pagado</dt>
              <dd className="font-medium">
                <MoneyText value={p.finance.paid} />
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Saldo</dt>
              <dd className="font-medium">
                <MoneyText value={p.finance.balance} />
              </dd>
            </div>
          </dl>
          <p className="text-muted-foreground text-xs">
            {p.finance.obligations_count === 0
              ? "Aún no hay obligaciones asociadas. "
              : `${p.finance.obligations_count} obligación(es) vigente(s). `}
            {INFORMATIVE_NOTE}
          </p>
        </section>
      )}

      {canSeeTasks && (
        <section aria-labelledby="proj-tasks" className="space-y-2">
          <div className="flex items-baseline justify-between gap-2">
            <h3 id="proj-tasks" className="font-semibold">
              Actividades ({p.tasks_open} abiertas de {p.tasks_total})
            </h3>
            <Link href="/tareas" className="text-primary text-sm underline">
              Ir a Tareas
            </Link>
          </div>
          {tasks.data && tasks.data.items.length === 0 && (
            <p className="text-muted-foreground text-sm">
              Aún no hay tareas en este proyecto. Cree una desde Tareas y elíjalo en el campo
              «Proyecto».
            </p>
          )}
          <ul className="divide-y text-sm">
            {tasks.data?.items.map((t) => (
              <li key={t.id} className="flex flex-wrap justify-between gap-2 py-2">
                <span>{t.title}</span>
                <span className="text-muted-foreground">{TASK_STATUS_LABEL[t.status]}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="proj-updates" className="space-y-3">
        <h3 id="proj-updates" className="font-semibold">
          Novedades
        </h3>
        {canWrite && !p.archived && (
          <form
            onSubmit={submit}
            noValidate
            className="space-y-3 rounded-md border p-3"
            aria-label="Publicar una novedad"
          >
            {post.isError && <Alert variant="destructive">{problemMessage(post.error)}</Alert>}
            <FormField label="Novedad" error={errors.body?.message}>
              {(c) => <Textarea rows={3} {...c} {...register("body")} />}
            </FormField>
            <FormField label="Cambiar el estado del proyecto" hint="Opcional.">
              {(c) => (
                <Select {...c} {...register("status")}>
                  <option value="">Dejar «{STATUS_LABEL[p.status]}»</option>
                  {STATUS_ORDER.filter((s) => s !== p.status).map((s) => (
                    <option key={s} value={s}>
                      {STATUS_LABEL[s]}
                    </option>
                  ))}
                </Select>
              )}
            </FormField>
            <p className="text-muted-foreground text-xs">
              Las novedades no se editan ni se borran: quedan como historial.
            </p>
            <div className="flex justify-end">
              <Button type="submit" disabled={post.isPending}>
                {post.isPending ? "Publicando…" : "Publicar novedad"}
              </Button>
            </div>
          </form>
        )}
        {p.updates.length === 0 ? (
          <p className="text-muted-foreground text-sm">Aún no hay novedades.</p>
        ) : (
          <ol className="space-y-3">
            {p.updates.map((u) => (
              <li key={u.id} className="rounded-md border p-3 text-sm">
                <p className="text-muted-foreground flex flex-wrap items-center gap-2 text-xs">
                  <DateText value={u.created_at} timeZone={timeZone} withTime />
                  {u.author && <span>· {u.author}</span>}
                  <span>· {STATUS_LABEL[u.status_snapshot]}</span>
                </p>
                <p className="mt-1 whitespace-pre-line">{u.body}</p>
              </li>
            ))}
          </ol>
        )}
      </section>

      {canWrite && (
        <div className="flex flex-wrap justify-end gap-2 border-t pt-4">
          {!p.archived && (
            <Button variant="outline" onClick={onEdit}>
              Editar proyecto
            </Button>
          )}
          {confirmArchive ? (
            <>
              <span className="self-center text-sm">
                {p.archived ? "¿Restaurar este proyecto?" : "¿Archivar este proyecto?"}
              </span>
              <Button variant="outline" onClick={() => setConfirmArchive(false)}>
                No
              </Button>
              <Button
                disabled={archive.isPending}
                onClick={() =>
                  archive.mutate(!p.archived, {
                    onSuccess: () => {
                      setConfirmArchive(false);
                      notifySuccess(p.archived ? "Proyecto restaurado." : "Proyecto archivado.");
                    },
                    onError: notifyApiError,
                  })
                }
              >
                Sí
              </Button>
            </>
          ) : (
            <Button variant="outline" onClick={() => setConfirmArchive(true)}>
              {p.archived ? "Restaurar" : "Archivar"}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
