"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { problemMessage } from "@/features/auth/problem";
import {
  useArchivePerson,
  useArchiveSpecialDate,
  usePeople,
  useSpecialDates,
  type Person,
  type SpecialDate,
} from "@/features/pastoral/api/use-pastoral";
import { PersonForm, SpecialDateForm } from "@/features/pastoral/components/pastoral-forms";
import { KIND_LABEL, RELATIONSHIP_LABEL } from "@/features/pastoral/schemas";
import { notifyApiError, notifySuccess } from "@/services/notify";

type Panel =
  { kind: "none" } | { kind: "person"; person?: Person } | { kind: "date"; date?: SpecialDate };
type Archive = { kind: "person"; person: Person } | { kind: "date"; date: SpecialDate } | null;

export function PastoralPageContent() {
  const me = useMe();
  const canWrite = me.permissions.includes("pastoral:write");
  const [panel, setPanel] = useState<Panel>({ kind: "none" });
  const [archiving, setArchiving] = useState<Archive>(null);
  const dates = useSpecialDates(false);
  const people = usePeople(false);
  const archivePerson = useArchivePerson();
  const archiveDate = useArchiveSpecialDate();
  const close = () => setPanel({ kind: "none" });

  const dateColumns: Column<SpecialDate>[] = [
    {
      id: "title",
      header: "Fecha",
      cell: (d) => (
        <span>
          <span className="font-medium">{d.title}</span>
          <span className="text-muted-foreground block text-xs">
            {KIND_LABEL[d.kind]}
            {d.person_name ? ` · ${d.person_name}` : ""}
          </span>
        </span>
      ),
    },
    {
      id: "next",
      header: "Próxima vez",
      cell: (d) =>
        d.next_date ? (
          <span>
            <DateText value={d.next_date} />
            {d.next_years ? (
              <span className="text-muted-foreground"> · {d.next_years} años</span>
            ) : null}
          </span>
        ) : (
          "—"
        ),
    },
    ...(canWrite
      ? [
          {
            id: "actions",
            header: "Acciones",
            srOnlyHeader: true,
            cell: (d: SpecialDate) => (
              <span className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setPanel({ kind: "date", date: d })}
                >
                  Editar<span className="sr-only"> {d.title}</span>
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setArchiving({ kind: "date", date: d })}
                >
                  Archivar<span className="sr-only"> {d.title}</span>
                </Button>
              </span>
            ),
          } satisfies Column<SpecialDate>,
        ]
      : []),
  ];

  const personColumns: Column<Person>[] = [
    {
      id: "name",
      header: "Nombre",
      cell: (p) => <span className="font-medium">{p.display_name}</span>,
    },
    { id: "rel", header: "Parentesco", cell: (p) => RELATIONSHIP_LABEL[p.relationship] },
    ...(canWrite
      ? [
          {
            id: "actions",
            header: "Acciones",
            srOnlyHeader: true,
            cell: (p: Person) => (
              <span className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setPanel({ kind: "person", person: p })}
                >
                  Editar<span className="sr-only"> {p.display_name}</span>
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setArchiving({ kind: "person", person: p })}
                >
                  Archivar<span className="sr-only"> {p.display_name}</span>
                </Button>
              </span>
            ),
          } satisfies Column<Person>,
        ]
      : []),
  ];

  const confirmArchive = () => {
    if (!archiving) return;
    const options = {
      onSuccess: () => {
        notifySuccess("Archivado.");
        setArchiving(null);
      },
      onError: (error: unknown) => {
        notifyApiError(error);
        setArchiving(null);
      },
    };
    if (archiving.kind === "person") archivePerson.mutate(archiving.person.id, options);
    else archiveDate.mutate(archiving.date.id, options);
  };

  return (
    <div className="space-y-6">
      <Alert>
        Esta sección es reservada: solo la ven las personas con permiso. Cada consulta queda
        registrada en la auditoría. Solo se guardan nombres y fechas.
      </Alert>

      <Card>
        <CardHeader className="flex-row items-center justify-between gap-3">
          <CardTitle className="text-base">Fechas especiales</CardTitle>
          {canWrite && (
            <Button size="sm" onClick={() => setPanel({ kind: "date" })}>
              <Plus className="size-4" aria-hidden />
              Nueva fecha
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {dates.isError && <Alert variant="destructive">{problemMessage(dates.error)}</Alert>}
          {dates.isPending && <p role="status">Cargando…</p>}
          {dates.data && (
            <DataTable
              caption="Fechas especiales de la familia pastoral"
              columns={dateColumns}
              rows={dates.data}
              getRowId={(d) => d.id}
              emptyTitle="Aún no hay fechas especiales"
              emptyDescription="Agregue cumpleaños, aniversarios o reconocimientos."
            />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-row items-center justify-between gap-3">
          <CardTitle className="text-base">Personas</CardTitle>
          {canWrite && (
            <Button size="sm" onClick={() => setPanel({ kind: "person" })}>
              <Plus className="size-4" aria-hidden />
              Nueva persona
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {people.isError && <Alert variant="destructive">{problemMessage(people.error)}</Alert>}
          {people.isPending && <p role="status">Cargando…</p>}
          {people.data && (
            <DataTable
              caption="Personas de la familia pastoral"
              columns={personColumns}
              rows={people.data}
              getRowId={(p) => p.id}
              emptyTitle="Aún no hay personas"
              emptyDescription="Agregue a las personas para asociarlas a sus fechas."
            />
          )}
        </CardContent>
      </Card>

      <Dialog open={panel.kind !== "none"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="max-h-[90vh] overflow-y-auto">
          <DialogTitle className="pr-8 text-lg font-semibold">
            {panel.kind === "person"
              ? panel.person
                ? "Editar persona"
                : "Nueva persona"
              : panel.kind === "date" && panel.date
                ? "Editar fecha"
                : "Nueva fecha"}
          </DialogTitle>
          <DialogDescription className="sr-only">Formulario de familia pastoral</DialogDescription>
          <div className="mt-4">
            {panel.kind === "person" && <PersonForm person={panel.person} onDone={close} />}
            {panel.kind === "date" && <SpecialDateForm specialDate={panel.date} onDone={close} />}
          </div>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={archiving !== null}
        onOpenChange={(open) => !open && setArchiving(null)}
        title="¿Archivar?"
        description="Dejará de aparecer en las listas y de generar avisos."
        confirmLabel="Archivar"
        cancelLabel="Volver"
        destructive
        busy={archivePerson.isPending || archiveDate.isPending}
        onConfirm={confirmArchive}
      />
    </div>
  );
}
