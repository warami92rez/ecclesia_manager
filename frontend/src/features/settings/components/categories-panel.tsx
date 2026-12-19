"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { DataTable, type Column } from "@/components/shared/data-table";
import { FormField } from "@/components/shared/form-field";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import {
  useAdminCategories,
  useArchiveCategory,
  useCreateCategory,
  useUpdateCategory,
  type AdminCategory,
  type CategoryScope,
} from "@/features/settings/api/use-settings";
import {
  categoryFormSchema,
  SCOPE_LABEL,
  type CategoryFormValues,
} from "@/features/settings/schemas";
import { notifyApiError, notifySuccess } from "@/services/notify";

type Editing = { kind: "create" } | { kind: "edit"; category: AdminCategory } | null;

export function CategoriesPanel() {
  const [scope, setScope] = useState<CategoryScope>("task");
  const [editing, setEditing] = useState<Editing>(null);
  const list = useAdminCategories(scope);
  const archive = useArchiveCategory();

  const columns: Column<AdminCategory>[] = [
    {
      id: "name",
      header: "Categoría",
      cell: (c) => (
        <span className="flex items-center gap-2 font-medium">
          {c.color && (
            <span
              aria-hidden
              className="size-3 rounded-full border"
              style={{ backgroundColor: c.color }}
            />
          )}
          {c.name}
        </span>
      ),
    },
    {
      id: "state",
      header: "Estado",
      cell: (c) => (
        <span className="flex flex-wrap gap-2">
          {c.is_system && <StatusBadge tone="neutral">Del sistema</StatusBadge>}
          <StatusBadge tone={c.archived ? "warning" : "success"}>
            {c.archived ? "Archivada" : "En uso"}
          </StatusBadge>
        </span>
      ),
    },
    {
      id: "actions",
      header: "Acciones",
      cell: (c) => (
        <span className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={c.is_system}
            onClick={() => setEditing({ kind: "edit", category: c })}
            aria-label={`Editar ${c.name}`}
          >
            Editar
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={archive.isPending || (c.is_system && !c.archived)}
            aria-label={`${c.archived ? "Restaurar" : "Archivar"} ${c.name}`}
            onClick={() =>
              archive.mutate(
                { id: c.id, archive: !c.archived },
                {
                  onSuccess: () =>
                    notifySuccess(c.archived ? "Categoría restaurada." : "Categoría archivada."),
                  onError: notifyApiError,
                },
              )
            }
          >
            {c.archived ? "Restaurar" : "Archivar"}
          </Button>
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <FormField label="Tipo de categoría">
          {(c) => (
            <Select
              {...c}
              value={scope}
              onChange={(e) => setScope(e.target.value as CategoryScope)}
            >
              {(Object.keys(SCOPE_LABEL) as CategoryScope[]).map((s) => (
                <option key={s} value={s}>
                  {SCOPE_LABEL[s]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <Button onClick={() => setEditing({ kind: "create" })}>Nueva categoría</Button>
      </div>
      <p className="text-muted-foreground text-sm">
        Archivar una categoría deja de ofrecerla al crear registros nuevos; lo que ya la usa la
        conserva. Las categorías del sistema no se renombran ni se archivan.
      </p>
      {list.isError && <Alert variant="destructive">{problemMessage(list.error)}</Alert>}
      {list.isPending && (
        <p role="status" className="text-muted-foreground text-sm">
          Cargando las categorías…
        </p>
      )}
      {list.data && (
        <DataTable
          caption={`Categorías de ${SCOPE_LABEL[scope].toLowerCase()}`}
          columns={columns}
          rows={list.data}
          getRowId={(c) => c.id}
          emptyTitle="No hay categorías de este tipo"
          emptyDescription="Cree la primera con «Nueva categoría»."
        />
      )}
      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent>
          <DialogTitle className="text-lg font-semibold">
            {editing?.kind === "edit" ? "Editar categoría" : "Nueva categoría"}
          </DialogTitle>
          <DialogDescription className="sr-only">Nombre y color de la categoría</DialogDescription>
          {editing && (
            <CategoryForm
              scope={scope}
              category={editing.kind === "edit" ? editing.category : undefined}
              onDone={() => setEditing(null)}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function CategoryForm({
  scope,
  category,
  onDone,
}: {
  scope: CategoryScope;
  category?: AdminCategory;
  onDone: () => void;
}) {
  const create = useCreateCategory();
  const update = useUpdateCategory();
  const mutation = category ? update : create;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CategoryFormValues>({
    resolver: zodResolver(categoryFormSchema),
    defaultValues: { name: category?.name ?? "", color: category?.color ?? "" },
  });

  const onSubmit = handleSubmit((v) => {
    const body = { name: v.name.trim(), color: v.color || null };
    const options = {
      onSuccess: () => {
        notifySuccess(category ? "Categoría actualizada." : "Categoría creada.");
        onDone();
      },
    };
    if (category) update.mutate({ id: category.id, body }, options);
    else create.mutate({ ...body, scope }, options);
  });

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className="mt-4 space-y-4"
      aria-label="Datos de la categoría"
    >
      {mutation.isError && <Alert variant="destructive">{problemMessage(mutation.error)}</Alert>}
      <FormField label="Nombre" error={errors.name?.message}>
        {(c) => <Input maxLength={80} {...c} {...register("name")} />}
      </FormField>
      <FormField
        label="Color"
        hint="Opcional, con el formato #RRGGBB (por ejemplo #126a40)."
        error={errors.color?.message}
      >
        {(c) => <Input maxLength={7} placeholder="#126a40" {...c} {...register("color")} />}
      </FormField>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button type="button" variant="outline" onClick={onDone} disabled={mutation.isPending}>
          Cancelar
        </Button>
        <Button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Guardando…" : category ? "Guardar cambios" : "Crear categoría"}
        </Button>
      </div>
    </form>
  );
}
