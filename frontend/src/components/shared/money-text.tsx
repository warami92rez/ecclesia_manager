const AMOUNT = /^-?\d{1,12}(\.\d{1,2})?$/;

type Props = {
  /** Importe como cadena decimal exacta tal como lo entrega la API (NUMERIC(14,2)); nunca un `number` calculado. */
  value: string;
  currency?: string;
  className?: string;
};

/**
 * Presenta un importe. No calcula nada: los saldos se calculan en el backend (ADR-0011).
 * Si el valor no es un decimal válido muestra «—» en lugar de adivinar una cifra.
 */
export function MoneyText({ value, currency = "COP", className }: Props) {
  if (!AMOUNT.test(value)) return <span className={className}>—</span>;
  const formatted = new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(value as unknown as number);
  return (
    <span className={className} style={{ fontVariantNumeric: "tabular-nums" }}>
      {formatted}
    </span>
  );
}
