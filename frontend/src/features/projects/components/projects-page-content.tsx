"use client";

import { Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import { useTimeZone } from "@/features/lookups/api/use-lookups";
import {
  EMPTY_FILTERS,
  PAGE_SIZE,
  useProject,
  useProjects,
  type Project,
  type ProjectFilters,
  type ProjectStatus,
} from "@/features/projects/api/use-projects";
import { ProjectDetailView } from "@/features/projects/components/project-detail";
import { ProjectForm } from "@/features/projects/components/project-form";
import { STATUS_LABEL, STATUS_ORDER } from "@/features/projects/schemas";

type Panel =
  | { kind: "none" }
  | { kind: "create" }
  | { kind: "detail"; id: string }
  | { kind: "edit"; id: string };

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

const TONE: Record<ProjectStatus, "neutral" | "success" | "warning" | "danger"> = {
  planned: "neutral",
  active: "success",
  on_hold: "warning",
  completed: "success",
  cancelled: "neutral",
};

export function ProjectsPageContent() {
  const me = useMe();
  const timeZone = useTimeZone();
  const canWrite = me.permissions.includes("projects:write");
  const [filters, setFilters] = useState<ProjectFilters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [panel, setPanel] = useState<Panel>({ kind: "none" });
  const debounced = useDebounced(filters, 300);
  const list = useProjects(debounced, page);
  const hasFilters = JSON.stringify(filters) !== JSON.stringify(EMPTY_FILTERS);
  const close = () => setPanel({ kind: "none" });

  const set = (patch: Partial<ProjectFilters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };

  const columns: Column<Project>[] = [
    {
      id: "name",
      header: "Proyecto",
      cell: (p) => (
        <button
          className="text-left font-medium underline-offset-2 hover:underline"
          onClick={() => setPanel({ kind: "detail", id: p.id })}
        >
          {p.name}
        </button>
      ),
    },
    {
      id: "status",
      header: "Estado",
      cell: (p) => (
        <span className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={TONE[p.status]}>{STATUS_LABEL[p.status]}</StatusBadge>
          {p.is_overdue && <StatusBadge tone="danger">Atrasado</StatusBadge>}
          {p.archived && <StatusBadge tone="neutral">Archivado</StatusBadge>}
        </span>
      ),
    },
    { id: "owner", header: "Responsable", cell: (p) => p.owner?.full_name ?? "—" },
    {
      id: "due",
      header: "Fecha límite",
      cell: (p) => (p.due_date ? <DateText value={p.due_date} /> : "—"),
    },
    {
      id: "tasks",
      header: "Actividades",
      cell: (p) => (p.tasks_total === 0 ? "—" : `${p.tasks_open} abiertas de ${p.tasks_total}`),
    },
  ];

  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / PAGE_SIZE));

  return (
    <div className="space-y-4">
      {canWrite && (
        <div className="flex justify-end">
          <Button onClick={() => setPanel({ kind: "create" })}>
            <Plus className="size-4" aria-hidden />
            Nuevo proyecto
          </Button>
        </div>
      )}

      <Card>
        <CardContent className="pt-6">
          <form
            role="search"
            aria-label="Filtrar proyectos"
            onSubmit={(e) => e.preventDefault()}
            className="grid gap-3 sm:grid-cols-3"
          >
            <FormField label="Buscar">
              {(c) => (
                <Input
                  type="search"
                  placeholder="Nombre del proyecto"
                  maxLength={100}
                  {...c}
                  value={filters.q}
                  onChange={(e) => set({ q: e.target.value })}
                />
              )}
            </FormField>
            <FormField label="Estado">
              {(c) => (
                <Select
                  {...c}
                  value={filters.status}
                  onChange={(e) => set({ status: e.target.value as ProjectStatus | "" })}
                >
                  <option value="">Todos</option>
                  {STATUS_ORDER.map((s) => (
                    <option key={s} value={s}>
                      {STATUS_LABEL[s]}
                    </option>
                  ))}
                </Select>
              )}
            </FormField>
            <label className="flex items-end gap-2 pb-2 text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={filters.includeArchived}
                onChange={(e) => set({ includeArchived: e.target.checked })}
              />
              Incluir archivados
            </label>
          </form>
        </CardContent>
      </Card>

      {list.isError && (
        <Alert variant="destructive">
          {problemMessage(list.error)}{" "}
          <button className="underline" onClick={() => list.refetch()}>
            Reintentar
          </button>
        </Alert>
      )}
      {list.isPending && (
        <p role="status" className="text-muted-foreground text-sm">
          Cargando los proyectos…
        </p>
      )}
      {list.data && (
        <div className="space-y-3">
          <DataTable
            caption="Lista de proyectos"
            columns={columns}
            rows={list.data.items}
            getRowId={(p) => p.id}
            emptyTitle={
              hasFilters ? "Ningún proyecto coincide con los filtros" : "Aún no hay proyectos"
            }
            emptyDescription={
              hasFilters
                ? "Quite o cambie los filtros para ver más."
                : canWrite
                  ? "Cree el primero con «Nuevo proyecto»."
                  : "Cuando se creen, aparecerán aquí."
            }
          />
          {list.data.total > PAGE_SIZE && (
            <nav
              aria-label="Paginación"
              className="flex items-center justify-between gap-2 text-sm"
            >
              <p aria-live="polite">
                Página {page} de {pages} · {list.data.total} proyectos
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage(page - 1)}
                >
                  Anterior
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= pages}
                  onClick={() => setPage(page + 1)}
                >
                  Siguiente
                </Button>
              </div>
            </nav>
          )}
        </div>
      )}

      <Dialog open={panel.kind !== "none"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
          <DialogTitle className="pr-8 text-lg font-semibold">
            {panel.kind === "create"
              ? "Nuevo proyecto"
              : panel.kind === "edit"
                ? "Editar proyecto"
                : "Proyecto"}
          </DialogTitle>
          <DialogDescription className="sr-only">Datos del proyecto</DialogDescription>
          <div className="mt-4">
            {panel.kind === "create" && (
              <ProjectForm
                onDone={(id) => setPanel(id ? { kind: "detail", id } : { kind: "none" })}
              />
            )}
            {panel.kind === "detail" && (
              <ProjectDetailView
                projectId={panel.id}
                timeZone={timeZone}
                onEdit={() => setPanel({ kind: "edit", id: panel.id })}
              />
            )}
            {panel.kind === "edit" && (
              <EditProject
                id={panel.id}
                onDone={() => setPanel({ kind: "detail", id: panel.id })}
              />
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function EditProject({ id, onDone }: { id: string; onDone: () => void }) {
  const project = useProject(id);
  if (project.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando el proyecto…
      </p>
    );
  }
  if (project.isError) return <Alert variant="destructive">{problemMessage(project.error)}</Alert>;
  return <ProjectForm project={project.data} onDone={onDone} />;
}
