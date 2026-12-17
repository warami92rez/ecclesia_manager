const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

type Props = {
  /** Fecha `YYYY-MM-DD` (sin hora) o instante ISO 8601 con zona. */
  value: string;
  /** Zona horaria de la iglesia (IANA). Solo afecta a instantes; una fecha sin hora no se desplaza. */
  timeZone?: string;
  withTime?: boolean;
  className?: string;
};

/** Presenta fechas en español de Colombia y en la zona horaria de la iglesia. */
export function DateText({
  value,
  timeZone = "America/Bogota",
  withTime = false,
  className,
}: Props) {
  const dateOnly = DATE_ONLY.test(value);
  const date = dateOnly ? new Date(`${value}T12:00:00Z`) : new Date(value);
  if (Number.isNaN(date.getTime())) return <span className={className}>—</span>;
  const text = new Intl.DateTimeFormat("es-CO", {
    day: "numeric",
    month: "short",
    year: "numeric",
    ...(withTime && !dateOnly ? { hour: "numeric", minute: "2-digit" } : {}),
    timeZone: dateOnly ? "UTC" : timeZone,
  }).format(date);
  return (
    <time dateTime={value} className={className}>
      {text}
    </time>
  );
}
