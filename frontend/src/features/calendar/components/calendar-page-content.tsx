"use client";

import { Plus } from "lucide-react";
import dynamic from "next/dynamic";
import { useCallback, useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import {
  useCalendar,
  useEvent,
  type CalendarRange,
  type Occurrence,
} from "@/features/calendar/api/use-calendar";
import { EventDetail } from "@/features/calendar/components/event-detail";
import { EventForm } from "@/features/calendar/components/event-form";
import { useCategories, useTimeZone } from "@/features/lookups/api/use-lookups";
import { todayIn } from "@/lib/datetime";

const CalendarGrid = dynamic(() => import("@/features/calendar/components/calendar-grid"), {
  ssr: false,
  loading: () => (
    <p role="status" className="text-muted-foreground p-4 text-sm">
      Cargando el calendario…
    </p>
  ),
});

type Panel =
  | { kind: "none" }
  | { kind: "detail"; occurrence: Occurrence }
  | { kind: "create"; date: string }
  | { kind: "edit"; occurrence: Occurrence };

/** Edita un evento ya cargado: el formulario necesita el detalle completo (recurrencia, avisos…). */
function EditPanel({
  occurrence,
  timeZone,
  onDone,
}: {
  occurrence: Occurrence;
  timeZone: string;
  onDone: () => void;
}) {
  const event = useEvent(occurrence.event_id);
  if (event.isPending) return <p role="status">Cargando el evento…</p>;
  if (event.isError) return <Alert variant="destructive">{problemMessage(event.error)}</Alert>;
  return (
    <EventForm
      timeZone={timeZone}
      event={event.data}
      initialDate={todayIn(timeZone)}
      onDone={onDone}
    />
  );
}

export function CalendarPageContent() {
  const me = useMe();
  const timeZone = useTimeZone();
  const canWrite = me.permissions.includes("events:write");
  const categories = useCategories("event");
  const [range, setRange] = useState<{ from: string; to: string } | null>(null);
  const [categoryId, setCategoryId] = useState("");
  const [panel, setPanel] = useState<Panel>({ kind: "none" });

  const query: CalendarRange | null = range ? { ...range, categoryId: categoryId || null } : null;
  const calendar = useCalendar(query);
  const close = () => setPanel({ kind: "none" });
  // FullCalendar vuelve a informar el rango al redibujarse: solo se actualiza si cambió de verdad.
  const updateRange = useCallback(
    (next: { from: string; to: string }) =>
      setRange((prev) => (prev?.from === next.from && prev.to === next.to ? prev : next)),
    [],
  );

  const title =
    panel.kind === "create"
      ? "Nuevo evento"
      : panel.kind === "edit"
        ? "Editar evento"
        : panel.kind === "detail"
          ? panel.occurrence.title
          : "";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-full max-w-xs">
          <label htmlFor="calendar-category" className="mb-1 block text-sm font-medium">
            Categoría
          </label>
          <Select
            id="calendar-category"
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
          >
            <option value="">Todas</option>
            {categories.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
        </div>
        {canWrite && (
          <Button onClick={() => setPanel({ kind: "create", date: todayIn(timeZone) })}>
            <Plus className="size-4" aria-hidden />
            Nuevo evento
          </Button>
        )}
      </div>

      {calendar.isError && (
        <Alert variant="destructive">
          {problemMessage(calendar.error)}{" "}
          <button className="underline" onClick={() => calendar.refetch()}>
            Reintentar
          </button>
        </Alert>
      )}

      <Card>
        <CardContent className="p-2 pt-2 sm:p-4">
          <CalendarGrid
            data={calendar.data}
            timeZone={timeZone}
            onRange={updateRange}
            onSelectOccurrence={(occurrence) => setPanel({ kind: "detail", occurrence })}
            onSelectDate={(date) => setPanel({ kind: "create", date })}
            canWrite={canWrite}
          />
        </CardContent>
      </Card>
      {calendar.data && calendar.data.occurrences.length === 0 && !calendar.isFetching && (
        <p className="text-muted-foreground text-sm">No hay eventos en este período.</p>
      )}

      <Dialog open={panel.kind !== "none"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="max-h-[90vh] max-w-xl overflow-y-auto">
          <DialogTitle className="pr-8 text-lg font-semibold">{title}</DialogTitle>
          <DialogDescription className="sr-only">
            {panel.kind === "detail" ? "Detalle del evento" : "Formulario del evento"}
          </DialogDescription>
          <div className="mt-4">
            {panel.kind === "detail" && (
              <EventDetail
                occurrence={panel.occurrence}
                timeZone={timeZone}
                canWrite={canWrite}
                onEdit={() => setPanel({ kind: "edit", occurrence: panel.occurrence })}
                onClose={close}
              />
            )}
            {panel.kind === "create" && (
              <EventForm timeZone={timeZone} initialDate={panel.date} onDone={close} />
            )}
            {panel.kind === "edit" && (
              <EditPanel occurrence={panel.occurrence} timeZone={timeZone} onDone={close} />
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
