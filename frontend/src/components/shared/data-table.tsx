import type { ReactNode } from "react";

import { EmptyState } from "@/components/shared/empty-state";
import { cn } from "@/lib/utils";

export type Column<Row> = {
  id: string;
  header: string;
  cell: (row: Row) => ReactNode;
  className?: string;
  /** Oculta el encabezado visualmente (columna de acciones) pero lo conserva para lectores de pantalla. */
  srOnlyHeader?: boolean;
};

type Props<Row> = {
  /** Describe la tabla para lectores de pantalla (no se ve). */
  caption: string;
  columns: Column<Row>[];
  rows: Row[];
  getRowId: (row: Row) => string;
  emptyTitle: string;
  emptyDescription?: string;
};

/** Tabla semántica con desplazamiento horizontal en pantallas estrechas (el contenedor es enfocable con teclado). */
export function DataTable<Row>({
  caption,
  columns,
  rows,
  getRowId,
  emptyTitle,
  emptyDescription,
}: Props<Row>) {
  if (rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }
  return (
    <div
      className="relative overflow-x-auto rounded-md border"
      role="region"
      aria-label={caption}
      tabIndex={0}
    >
      <table className="w-full text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-muted text-muted-foreground">
          <tr>
            {columns.map((c) => (
              <th
                key={c.id}
                scope="col"
                className={cn("px-4 py-2 font-medium whitespace-nowrap", c.className)}
              >
                {c.srOnlyHeader ? <span className="sr-only">{c.header}</span> : c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map((row) => (
            <tr key={getRowId(row)}>
              {columns.map((c) => (
                <td key={c.id} className={cn("px-4 py-3 align-middle", c.className)}>
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
