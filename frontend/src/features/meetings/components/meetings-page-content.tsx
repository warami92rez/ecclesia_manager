"use client";

import { Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { StatusBadge } from "@/components/shared/status-badge";
import { Tabs } from "@/components/shared/tabs";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import { useTimeZone } from "@/features/lookups/api/use-lookups";
import {
  EMPTY_AGREEMENT_FILTERS,
  EMPTY_MEETING_FILTERS,
  PAGE_SIZE,
  useAgreement,
  useAgreements,
  useMeeting,
  useMeetings,
  type Agreement,
  type AgreementFilters,
  type AgreementStatus,
  type MeetingFilters,
  type MeetingStatus,
  type MeetingSummary,
} from "@/features/meetings/api/use-meetings";
import {
  AgreementDetailView,
  AGREEMENT_TONE,
} from "@/features/meetings/components/agreement-detail";
import { AgreementForm } from "@/features/meetings/components/agreement-form";
import { MeetingDetailView } from "@/features/meetings/components/meeting-detail";
import { MeetingForm } from "@/features/meetings/components/meeting-form";
import {
  AGREEMENT_STATUS_LABEL,
  AGREEMENT_STATUS_ORDER,
  MEETING_STATUS_LABEL,
} from "@/features/meetings/schemas";

type Panel =
  | { kind: "none" }
  | { kind: "create" }
  | { kind: "meeting"; id: string }
  | { kind: "edit"; id: string }
  | { kind: "add-agreement"; meetingId: string }
  | { kind: "agreement"; id: string; from: string | null }
  | { kind: "edit-agreement"; id: string; meetingId: string };

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

const TABS = [
  { id: "actas", label: "Actas" },
  { id: "acuerdos", label: "Acuerdos" },
] as const;

export function MeetingsPageContent() {
  const me = useMe();
  const timeZone = useTimeZone();
  const canWrite = me.permissions.includes("meetings:write");
  const [tab, setTab] = useState<string>("actas");
  const [panel, setPanel] = useState<Panel>({ kind: "none" });
  const close = () => setPanel({ kind: "none" });

  const title =
    panel.kind === "create"
      ? "Nueva acta"
      : panel.kind === "edit"
        ? "Editar acta"
        : panel.kind === "add-agreement"
          ? "Nuevo acuerdo"
          : panel.kind === "edit-agreement"
            ? "Editar acuerdo"
            : panel.kind === "agreement"
              ? "Acuerdo"
              : "Acta de reunión";

  return (
    <div className="space-y-4">
      {canWrite && (
        <div className="flex justify-end">
          <Button onClick={() => setPanel({ kind: "create" })}>
            <Plus className="size-4" aria-hidden />
            Nueva acta
          </Button>
        </div>
      )}
      <Tabs label="Secciones de reuniones" tabs={TABS} active={tab} onChange={setTab}>
        {tab === "actas" ? (
          <MeetingsList
            timeZone={timeZone}
            canWrite={canWrite}
            onOpen={(id) => setPanel({ kind: "meeting", id })}
          />
        ) : (
          <AgreementsList
            timeZone={timeZone}
            onOpen={(id) => setPanel({ kind: "agreement", id, from: null })}
          />
        )}
      </Tabs>

      <Dialog open={panel.kind !== "none"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
          <DialogTitle className="pr-8 text-lg font-semibold">{title}</DialogTitle>
          <DialogDescription className="sr-only">
            Datos de la reunión o del acuerdo
          </DialogDescription>
          <div className="mt-4">
            {panel.kind === "create" && (
              <MeetingForm
                onDone={(id) => setPanel(id ? { kind: "meeting", id } : { kind: "none" })}
              />
            )}
            {panel.kind === "meeting" && (
              <MeetingDetailView
                meetingId={panel.id}
                timeZone={timeZone}
                onEdit={() => setPanel({ kind: "edit", id: panel.id })}
                onAddAgreement={() => setPanel({ kind: "add-agreement", meetingId: panel.id })}
                onOpenAgreement={(id) => setPanel({ kind: "agreement", id, from: panel.id })}
              />
            )}
            {panel.kind === "edit" && (
              <EditMeeting
                id={panel.id}
                onDone={() => setPanel({ kind: "meeting", id: panel.id })}
              />
            )}
            {panel.kind === "add-agreement" && (
              <AgreementForm
                meetingId={panel.meetingId}
                onDone={() => setPanel({ kind: "meeting", id: panel.meetingId })}
              />
            )}
            {panel.kind === "agreement" && (
              <div className="space-y-4">
                {panel.from && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setPanel({ kind: "meeting", id: panel.from! })}
                  >
                    ← Volver al acta
                  </Button>
                )}
                <AgreementDetailView
                  agreementId={panel.id}
                  timeZone={timeZone}
                  onEdit={() => setPanel({ kind: "edit-agreement", id: panel.id, meetingId: "" })}
                />
              </div>
            )}
            {panel.kind === "edit-agreement" && (
              <EditAgreement
                id={panel.id}
                onDone={() => setPanel({ kind: "agreement", id: panel.id, from: null })}
              />
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function EditMeeting({ id, onDone }: { id: string; onDone: () => void }) {
  const meeting = useMeeting(id);
  if (meeting.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando el acta…
      </p>
    );
  }
  if (meeting.isError) return <Alert variant="destructive">{problemMessage(meeting.error)}</Alert>;
  return <MeetingForm meeting={meeting.data} onDone={onDone} />;
}

function EditAgreement({ id, onDone }: { id: string; onDone: () => void }) {
  const agreement = useAgreement(id);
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
  return (
    <AgreementForm
      meetingId={agreement.data.meeting.id}
      agreement={agreement.data}
      onDone={onDone}
    />
  );
}

function Pagination({
  page,
  total,
  noun,
  onPage,
}: {
  page: number;
  total: number;
  noun: string;
  onPage: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  if (total <= PAGE_SIZE) return null;
  return (
    <nav aria-label="Paginación" className="flex items-center justify-between gap-2 text-sm">
      <p aria-live="polite">
        Página {page} de {pages} · {total} {noun}
      </p>
      <div className="flex gap-2">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          Anterior
        </Button>
        <Button
          variant="outline"
          size="sm"
          disabled={page >= pages}
          onClick={() => onPage(page + 1)}
        >
          Siguiente
        </Button>
      </div>
    </nav>
  );
}

function MeetingsList({
  timeZone,
  canWrite,
  onOpen,
}: {
  timeZone: string;
  canWrite: boolean;
  onOpen: (id: string) => void;
}) {
  const [filters, setFilters] = useState<MeetingFilters>(EMPTY_MEETING_FILTERS);
  const [page, setPage] = useState(1);
  const debounced = useDebounced(filters, 300);
  const list = useMeetings(debounced, page);
  const hasFilters = JSON.stringify(filters) !== JSON.stringify(EMPTY_MEETING_FILTERS);
  const set = (patch: Partial<MeetingFilters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };

  const columns: Column<MeetingSummary>[] = [
    {
      id: "title",
      header: "Reunión",
      cell: (m) => (
        <button
          className="text-left font-medium underline-offset-2 hover:underline"
          onClick={() => onOpen(m.id)}
        >
          {m.title}
        </button>
      ),
    },
    {
      id: "held",
      header: "Fecha",
      cell: (m) => <DateText value={m.held_at} timeZone={timeZone} withTime />,
    },
    {
      id: "status",
      header: "Estado",
      cell: (m) => (
        <StatusBadge tone={m.status === "approved" ? "success" : "warning"}>
          {MEETING_STATUS_LABEL[m.status]}
        </StatusBadge>
      ),
    },
    {
      id: "agreements",
      header: "Acuerdos",
      cell: (m) =>
        m.agreements_count === 0
          ? "—"
          : `${m.agreements_pending} pendientes de ${m.agreements_count}`,
    },
  ];

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="pt-6">
          <form
            role="search"
            aria-label="Filtrar actas"
            onSubmit={(e) => e.preventDefault()}
            className="grid gap-3 sm:grid-cols-2"
          >
            <FormField label="Buscar">
              {(c) => (
                <Input
                  type="search"
                  placeholder="Título de la reunión"
                  maxLength={100}
                  {...c}
                  value={filters.q}
                  onChange={(e) => set({ q: e.target.value })}
                />
              )}
            </FormField>
            <FormField label="Estado del acta">
              {(c) => (
                <Select
                  {...c}
                  value={filters.status}
                  onChange={(e) => set({ status: e.target.value as MeetingStatus | "" })}
                >
                  <option value="">Todas</option>
                  <option value="draft">{MEETING_STATUS_LABEL.draft}</option>
                  <option value="approved">{MEETING_STATUS_LABEL.approved}</option>
                </Select>
              )}
            </FormField>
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
          Cargando las actas…
        </p>
      )}
      {list.data && (
        <div className="space-y-3">
          <DataTable
            caption="Lista de actas"
            columns={columns}
            rows={list.data.items}
            getRowId={(m) => m.id}
            emptyTitle={hasFilters ? "Ninguna acta coincide con los filtros" : "Aún no hay actas"}
            emptyDescription={
              hasFilters
                ? "Quite o cambie los filtros para ver más."
                : canWrite
                  ? "Cree la primera con «Nueva acta»."
                  : "Cuando se creen, aparecerán aquí."
            }
          />
          <Pagination page={page} total={list.data.total} noun="actas" onPage={setPage} />
        </div>
      )}
    </div>
  );
}

function AgreementsList({ timeZone, onOpen }: { timeZone: string; onOpen: (id: string) => void }) {
  void timeZone;
  const [filters, setFilters] = useState<AgreementFilters>(EMPTY_AGREEMENT_FILTERS);
  const [page, setPage] = useState(1);
  const debounced = useDebounced(filters, 300);
  const list = useAgreements(debounced, page);
  const hasFilters = JSON.stringify(filters) !== JSON.stringify(EMPTY_AGREEMENT_FILTERS);
  const set = (patch: Partial<AgreementFilters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };

  const columns: Column<Agreement>[] = [
    {
      id: "title",
      header: "Acuerdo",
      cell: (a) => (
        <button
          className="text-left font-medium underline-offset-2 hover:underline"
          onClick={() => onOpen(a.id)}
        >
          {a.title}
        </button>
      ),
    },
    {
      id: "status",
      header: "Estado",
      cell: (a) => (
        <span className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={AGREEMENT_TONE[a.status]}>
            {AGREEMENT_STATUS_LABEL[a.status]}
          </StatusBadge>
          {a.is_overdue && <StatusBadge tone="danger">Atrasado</StatusBadge>}
        </span>
      ),
    },
    { id: "owner", header: "Responsable", cell: (a) => a.owner?.full_name ?? "—" },
    {
      id: "due",
      header: "Fecha límite",
      cell: (a) => (a.due_date ? <DateText value={a.due_date} /> : "—"),
    },
    { id: "meeting", header: "Acta", cell: (a) => a.meeting.title },
  ];

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="pt-6">
          <form
            role="search"
            aria-label="Filtrar acuerdos"
            onSubmit={(e) => e.preventDefault()}
            className="grid gap-3 sm:grid-cols-3"
          >
            <FormField label="Buscar">
              {(c) => (
                <Input
                  type="search"
                  placeholder="Texto del acuerdo"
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
                  onChange={(e) => set({ status: e.target.value as AgreementStatus | "" })}
                >
                  <option value="">Todos</option>
                  {AGREEMENT_STATUS_ORDER.map((s) => (
                    <option key={s} value={s}>
                      {AGREEMENT_STATUS_LABEL[s]}
                    </option>
                  ))}
                </Select>
              )}
            </FormField>
            <label className="flex items-end gap-2 pb-2 text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={filters.overdue}
                onChange={(e) => set({ overdue: e.target.checked })}
              />
              Solo atrasados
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
          Cargando los acuerdos…
        </p>
      )}
      {list.data && (
        <div className="space-y-3">
          <DataTable
            caption="Lista de acuerdos"
            columns={columns}
            rows={list.data.items}
            getRowId={(a) => a.id}
            emptyTitle={
              hasFilters ? "Ningún acuerdo coincide con los filtros" : "Aún no hay acuerdos"
            }
            emptyDescription={
              hasFilters
                ? "Quite o cambie los filtros para ver más."
                : "Los acuerdos se registran dentro de cada acta."
            }
          />
          <Pagination page={page} total={list.data.total} noun="acuerdos" onPage={setPage} />
        </div>
      )}
    </div>
  );
}
