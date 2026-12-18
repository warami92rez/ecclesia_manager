"use client";

import { Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { useMe } from "@/components/layout/session-context";
import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { MoneyText } from "@/components/shared/money-text";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import {
  EMPTY_FILTERS,
  PAGE_SIZE,
  useFinanceSummary,
  useObligation,
  useObligations,
  type Obligation,
  type ObligationFilters,
} from "@/features/finance/api/use-finance";
import { ObligationDetailView } from "@/features/finance/components/obligation-detail";
import { ObligationForm } from "@/features/finance/components/obligation-form";
import { PaymentStatusBadge } from "@/features/finance/components/payment-status-badge";
import {
  INFORMATIVE_NOTE,
  PAYMENT_STATUS_LABEL,
  PAYMENT_STATUS_ORDER,
  type PaymentStatus,
} from "@/features/finance/schemas";
import { useTimeZone } from "@/features/lookups/api/use-lookups";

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

export function FinancePageContent() {
  const canWrite = useMe().permissions.includes("finance:write");
  const timeZone = useTimeZone();
  const [filters, setFilters] = useState<ObligationFilters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [panel, setPanel] = useState<Panel>({ kind: "none" });
  const debounced = useDebounced(filters, 300);
  const list = useObligations(debounced, page);
  const summary = useFinanceSummary();
  const hasFilters = JSON.stringify(filters) !== JSON.stringify(EMPTY_FILTERS);
  const close = () => setPanel({ kind: "none" });
  const set = (patch: Partial<ObligationFilters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };

  const columns: Column<Obligation>[] = [
    {
      id: "title",
      header: "Concepto",
      cell: (o) => (
        <button
          className="text-left font-medium underline-offset-2 hover:underline"
          onClick={() => setPanel({ kind: "detail", id: o.id })}
        >
          {o.title}
        </button>
      ),
    },
    { id: "counterparty", header: "A quién", cell: (o) => o.counterparty ?? "—" },
    { id: "due", header: "Vence", cell: (o) => <DateText value={o.due_date} /> },
    { id: "total", header: "Total", cell: (o) => <MoneyText value={o.amount_total} /> },
    { id: "paid", header: "Pagado", cell: (o) => <MoneyText value={o.paid} /> },
    { id: "balance", header: "Saldo", cell: (o) => <MoneyText value={o.balance} /> },
    {
      id: "status",
      header: "Estado",
      cell: (o) => <PaymentStatusBadge status={o.payment_status} />,
    },
  ];

  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / PAGE_SIZE));

  return (
    <div className="space-y-4">
      <p className="text-muted-foreground text-sm">
        {INFORMATIVE_NOTE} Los saldos se derivan de los pagos registrados.
      </p>

      {summary.data && (
        <div role="group" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Resumen">
          <Stat label="Saldo por pagar" value={<MoneyText value={summary.data.open_balance} />} />
          <Stat
            label="Vencido"
            value={<MoneyText value={summary.data.overdue_balance} />}
            note={
              summary.data.overdue_count === 0
                ? "Nada vencido"
                : `${summary.data.overdue_count} obligación(es)`
            }
          />
          <Stat label="Vencen en 7 días" value={String(summary.data.due_soon_count)} />
          <Stat
            label="Pagado este mes"
            value={<MoneyText value={summary.data.paid_this_month} />}
          />
        </div>
      )}

      {canWrite && (
        <div className="flex justify-end">
          <Button onClick={() => setPanel({ kind: "create" })}>
            <Plus className="size-4" aria-hidden />
            Nueva obligación
          </Button>
        </div>
      )}

      <Card>
        <CardContent className="pt-6">
          <form
            role="search"
            aria-label="Filtrar obligaciones"
            onSubmit={(e) => e.preventDefault()}
            className="grid gap-3 sm:grid-cols-2"
          >
            <FormField label="Buscar">
              {(c) => (
                <Input
                  type="search"
                  placeholder="Concepto, a quién o referencia"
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
          Cargando las obligaciones…
        </p>
      )}
      {list.data && (
        <div className="space-y-3">
          <DataTable
            caption="Lista de obligaciones"
            columns={columns}
            rows={list.data.items}
            getRowId={(o) => o.id}
            emptyTitle={
              hasFilters ? "Ninguna obligación coincide con los filtros" : "Aún no hay obligaciones"
            }
            emptyDescription={
              hasFilters
                ? "Quite o cambie los filtros para ver más."
                : canWrite
                  ? "Registre la primera con «Nueva obligación»."
                  : "Cuando se registren, aparecerán aquí."
            }
          />
          {list.data.total > PAGE_SIZE && (
            <nav
              aria-label="Paginación"
              className="flex items-center justify-between gap-2 text-sm"
            >
              <p aria-live="polite">
                Página {page} de {pages} · {list.data.total} obligaciones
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
              ? "Nueva obligación"
              : panel.kind === "edit"
                ? "Editar obligación"
                : "Obligación"}
          </DialogTitle>
          <DialogDescription className="sr-only">Datos de la obligación</DialogDescription>
          <div className="mt-4">
            {panel.kind === "create" && (
              <ObligationForm
                onDone={(id) => setPanel(id ? { kind: "detail", id } : { kind: "none" })}
              />
            )}
            {panel.kind === "detail" && (
              <ObligationDetailView
                obligationId={panel.id}
                timeZone={timeZone}
                onEdit={() => setPanel({ kind: "edit", id: panel.id })}
              />
            )}
            {panel.kind === "edit" && (
              <EditObligation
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

function Stat({ label, value, note }: { label: string; value: React.ReactNode; note?: string }) {
  return (
    <Card>
      <CardContent className="space-y-1 pt-6">
        <p className="text-muted-foreground text-sm">{label}</p>
        <p className="text-xl font-semibold">{value}</p>
        {note && <p className="text-muted-foreground text-xs">{note}</p>}
      </CardContent>
    </Card>
  );
}

function EditObligation({ id, onDone }: { id: string; onDone: () => void }) {
  const detail = useObligation(id);
  if (detail.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando la obligación…
      </p>
    );
  }
  if (detail.isError) return <Alert variant="destructive">{problemMessage(detail.error)}</Alert>;
  return <ObligationForm obligation={detail.data} onDone={onDone} />;
}
