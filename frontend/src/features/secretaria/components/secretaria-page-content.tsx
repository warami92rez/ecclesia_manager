"use client";

import { Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { EmptyState } from "@/components/shared/empty-state";
import { FormField } from "@/components/shared/form-field";
import { MoneyText } from "@/components/shared/money-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import { PaymentStatusBadge } from "@/features/finance/components/payment-status-badge";
import {
  INFORMATIVE_NOTE,
  PAYMENT_STATUS_LABEL,
  PAYMENT_STATUS_ORDER,
  type PaymentStatus,
} from "@/features/finance/schemas";
import { useCategories, useTimeZone } from "@/features/lookups/api/use-lookups";
import {
  EMPTY_FILTERS,
  PAGE_SIZE,
  useBill,
  useBills,
  useRecurringBills,
  useSetSeriesStatus,
  type Bill,
  type BillFilters,
  type RecurringBill,
  type SeriesStatus,
} from "@/features/secretaria/api/use-secretaria";
import { BillDetailView } from "@/features/secretaria/components/bill-detail";
import { BillForm } from "@/features/secretaria/components/bill-form";
import { SeriesForm } from "@/features/secretaria/components/series-form";
import { SERIES_STATUS_LABEL } from "@/features/secretaria/schemas";
import { cn } from "@/lib/utils";
import { notifyApiError, notifySuccess } from "@/services/notify";

type Tab = "bills" | "series";
type Panel =
  | { kind: "none" }
  | { kind: "create-bill" }
  | { kind: "bill"; id: string }
  | { kind: "edit-bill"; id: string }
  | { kind: "create-series" }
  | { kind: "edit-series"; series: RecurringBill };

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

export function SecretariaPageContent() {
  const canWrite = useMe().permissions.includes("secretaria:write");
  const timeZone = useTimeZone();
  const [tab, setTab] = useState<Tab>("bills");
  const [panel, setPanel] = useState<Panel>({ kind: "none" });
  const close = () => setPanel({ kind: "none" });

  return (
    <div className="space-y-4">
      <p className="text-muted-foreground text-sm">
        {INFORMATIVE_NOTE} Registre los servicios y facturas con su vencimiento y los pagos hechos.
      </p>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Sección" className="inline-flex rounded-md border p-0.5">
          {(
            [
              ["bills", "Facturas"],
              ["series", "Facturas recurrentes"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              aria-pressed={tab === value}
              onClick={() => setTab(value)}
              className={cn(
                "focus-visible:ring-ring rounded px-4 py-1.5 text-sm font-medium focus-visible:ring-2 focus-visible:outline-none",
                tab === value ? "bg-primary text-primary-foreground" : "hover:bg-muted",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        {canWrite &&
          (tab === "bills" ? (
            <Button onClick={() => setPanel({ kind: "create-bill" })}>
              <Plus className="size-4" aria-hidden />
              Nueva factura
            </Button>
          ) : (
            <Button onClick={() => setPanel({ kind: "create-series" })}>
              <Plus className="size-4" aria-hidden />
              Nueva factura recurrente
            </Button>
          ))}
      </div>

      {tab === "bills" ? (
        <BillsTab onOpen={(id) => setPanel({ kind: "bill", id })} />
      ) : (
        <SeriesTab
          canWrite={canWrite}
          onEdit={(series) => setPanel({ kind: "edit-series", series })}
        />
      )}

      <Dialog open={panel.kind !== "none"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
          <DialogTitle className="pr-8 text-lg font-semibold">{titleOf(panel)}</DialogTitle>
          <DialogDescription className="sr-only">Datos de la factura</DialogDescription>
          <div className="mt-4">
            {panel.kind === "create-bill" && (
              <BillForm onDone={(id) => setPanel(id ? { kind: "bill", id } : { kind: "none" })} />
            )}
            {panel.kind === "bill" && (
              <BillDetailView
                billId={panel.id}
                timeZone={timeZone}
                onEdit={() => setPanel({ kind: "edit-bill", id: panel.id })}
              />
            )}
            {panel.kind === "edit-bill" && (
              <EditBill id={panel.id} onDone={() => setPanel({ kind: "bill", id: panel.id })} />
            )}
            {panel.kind === "create-series" && <SeriesForm onDone={close} />}
            {panel.kind === "edit-series" && <SeriesForm series={panel.series} onDone={close} />}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function titleOf(panel: Panel): string {
  switch (panel.kind) {
    case "create-bill":
      return "Nueva factura";
    case "edit-bill":
      return "Editar factura";
    case "create-series":
      return "Nueva factura recurrente";
    case "edit-series":
      return "Editar factura recurrente";
    default:
      return "Factura";
  }
}

function BillsTab({ onOpen }: { onOpen: (id: string) => void }) {
  const categories = useCategories("bill");
  const [filters, setFilters] = useState<BillFilters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const debounced = useDebounced(filters, 300);
  const list = useBills(debounced, page);
  const hasFilters = JSON.stringify(filters) !== JSON.stringify(EMPTY_FILTERS);
  const set = (patch: Partial<BillFilters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };

  const columns: Column<Bill>[] = [
    {
      id: "title",
      header: "Factura",
      cell: (b) => (
        <button
          className="text-left font-medium underline-offset-2 hover:underline"
          onClick={() => onOpen(b.id)}
        >
          {b.title}
        </button>
      ),
    },
    { id: "category", header: "Categoría", cell: (b) => b.category.name },
    { id: "due", header: "Vence", cell: (b) => <DateText value={b.due_date} /> },
    {
      id: "amount",
      header: "Valor",
      cell: (b) =>
        b.amount ? (
          <MoneyText value={b.amount} />
        ) : (
          <StatusBadge tone="warning">Por confirmar</StatusBadge>
        ),
    },
    {
      id: "balance",
      header: "Saldo",
      cell: (b) => (b.balance === null ? "—" : <MoneyText value={b.balance} />),
    },
    {
      id: "status",
      header: "Estado",
      cell: (b) => <PaymentStatusBadge status={b.payment_status} />,
    },
  ];
  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / PAGE_SIZE));

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="pt-6">
          <form
            role="search"
            aria-label="Filtrar facturas"
            onSubmit={(e) => e.preventDefault()}
            className="grid gap-3 sm:grid-cols-3"
          >
            <FormField label="Buscar">
              {(c) => (
                <Input
                  type="search"
                  placeholder="Concepto, proveedor o número"
                  maxLength={100}
                  {...c}
                  value={filters.q}
                  onChange={(e) => set({ q: e.target.value })}
                />
              )}
            </FormField>
            <FormField label="Estado de pago">
              {(c) => (
                <Select
                  {...c}
                  value={filters.status}
                  onChange={(e) => set({ status: e.target.value as PaymentStatus | "" })}
                >
                  <option value="">Todos</option>
                  {PAYMENT_STATUS_ORDER.map((s) => (
                    <option key={s} value={s}>
                      {PAYMENT_STATUS_LABEL[s]}
                    </option>
                  ))}
                </Select>
              )}
            </FormField>
            <FormField label="Categoría">
              {(c) => (
                <Select
                  {...c}
                  value={filters.categoryId}
                  onChange={(e) => set({ categoryId: e.target.value })}
                >
                  <option value="">Todas</option>
                  {categories.data?.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.name}
                    </option>
                  ))}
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
          Cargando las facturas…
        </p>
      )}
      {list.data && (
        <div className="space-y-3">
          <DataTable
            caption="Lista de facturas"
            columns={columns}
            rows={list.data.items}
            getRowId={(b) => b.id}
            emptyTitle={
              hasFilters ? "Ninguna factura coincide con los filtros" : "Aún no hay facturas"
            }
            emptyDescription={
              hasFilters
                ? "Quite o cambie los filtros para ver más."
                : "Registre una factura puntual o cree una factura recurrente para que se generen cada mes."
            }
          />
          {list.data.total > PAGE_SIZE && (
            <nav
              aria-label="Paginación"
              className="flex items-center justify-between gap-2 text-sm"
            >
              <p aria-live="polite">
                Página {page} de {pages} · {list.data.total} facturas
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
    </div>
  );
}

const SERIES_NEXT: Record<SeriesStatus, { to: SeriesStatus; label: string }[]> = {
  active: [
    { to: "paused", label: "Pausar" },
    { to: "ended", label: "Finalizar" },
  ],
  paused: [
    { to: "active", label: "Reanudar" },
    { to: "ended", label: "Finalizar" },
  ],
  ended: [{ to: "active", label: "Reactivar" }],
};

function SeriesTab({
  canWrite,
  onEdit,
}: {
  canWrite: boolean;
  onEdit: (series: RecurringBill) => void;
}) {
  const list = useRecurringBills();
  const setStatus = useSetSeriesStatus();

  if (list.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando las facturas recurrentes…
      </p>
    );
  }
  if (list.isError) {
    return (
      <Alert variant="destructive">
        {problemMessage(list.error)}{" "}
        <button className="underline" onClick={() => list.refetch()}>
          Reintentar
        </button>
      </Alert>
    );
  }
  if (list.data.length === 0) {
    return (
      <Card>
        <CardContent className="pt-6">
          <EmptyState
            title="Aún no hay facturas recurrentes"
            description="Cree una para servicios con vencimiento mensual (agua, energía, arriendo…): cada mes se genera su factura."
          />
        </CardContent>
      </Card>
    );
  }

  const columns: Column<RecurringBill>[] = [
    {
      id: "title",
      header: "Concepto",
      cell: (s) => <span className="font-medium">{s.title}</span>,
    },
    { id: "category", header: "Categoría", cell: (s) => s.category.name },
    { id: "day", header: "Vence", cell: (s) => `El día ${s.day_of_month} de cada mes` },
    {
      id: "expected",
      header: "Valor esperado",
      cell: (s) => (s.expected_amount ? <MoneyText value={s.expected_amount} /> : "—"),
    },
    {
      id: "status",
      header: "Estado",
      cell: (s) => (
        <StatusBadge tone={s.status === "active" ? "success" : "neutral"}>
          {SERIES_STATUS_LABEL[s.status]}
        </StatusBadge>
      ),
    },
    ...(canWrite
      ? [
          {
            id: "actions",
            header: "Acciones",
            srOnlyHeader: true,
            cell: (s: RecurringBill) => (
              <span className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => onEdit(s)}>
                  Editar
                </Button>
                {SERIES_NEXT[s.status].map((next) => (
                  <Button
                    key={next.to}
                    size="sm"
                    variant="outline"
                    disabled={setStatus.isPending}
                    onClick={() =>
                      setStatus.mutate(
                        { id: s.id, status: next.to },
                        {
                          onSuccess: () =>
                            notifySuccess(`«${s.title}»: ${next.label.toLowerCase()} hecho.`),
                          onError: notifyApiError,
                        },
                      )
                    }
                  >
                    {next.label}
                  </Button>
                ))}
              </span>
            ),
          },
        ]
      : []),
  ];

  return (
    <DataTable
      caption="Facturas recurrentes"
      columns={columns}
      rows={list.data}
      getRowId={(s) => s.id}
      emptyTitle="Aún no hay facturas recurrentes"
    />
  );
}

function EditBill({ id, onDone }: { id: string; onDone: () => void }) {
  const detail = useBill(id);
  if (detail.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando la factura…
      </p>
    );
  }
  if (detail.isError) return <Alert variant="destructive">{problemMessage(detail.error)}</Alert>;
  return <BillForm bill={detail.data} onDone={onDone} />;
}
