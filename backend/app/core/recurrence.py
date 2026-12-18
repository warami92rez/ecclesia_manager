"""Recurrencia y calendario de recordatorios: lógica pura, sin base de datos (ADR-0009, riesgo R-06).

Las series se guardan como texto RRULE (RFC 5545) con **hora de pared local flotante** (sin ``Z``): ``DTSTART`` es
``events.starts_at`` en la zona del evento, de modo que «domingo a las 10:00» sigue siendo las 10:00 aunque cambie el
horario de verano. Solo se admite un subconjunto cerrado de la norma (semanal, mensual y anual); cualquier otra regla se
rechaza en lugar de interpretarse a medias.
"""

import datetime as dt
from calendar import isleap
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from zoneinfo import ZoneInfo

from dateutil.rrule import MONTHLY, WEEKLY, YEARLY, rrule, weekday

UTC = dt.UTC

MAX_INTERVAL = 12
MAX_COUNT = 1000
MAX_YEARS_AHEAD = 10  # una serie con fin no puede terminar más allá de 10 años desde su inicio
MAX_ITERATIONS = 20_000  # tope duro de iteraciones al expandir (defensa contra reglas degeneradas)
_WEEKDAY_CODES = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
_FREQ_TO_RRULE = {"WEEKLY": WEEKLY, "MONTHLY": MONTHLY, "YEARLY": YEARLY}
_UNTIL_FORMAT = "%Y%m%dT%H%M%S"


class RecurrenceError(ValueError):
    """La regla de recurrencia no es válida o no está soportada."""


class Frequency(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class MonthlyMode(StrEnum):
    MONTH_DAY = "month_day"  # el mismo día del mes que el inicio (p. ej. el 15 de cada mes)
    WEEKDAY_POSITION = "weekday_position"  # la misma posición (p. ej. el segundo domingo)


@dataclass(frozen=True)
class Recurrence:
    frequency: Frequency
    interval: int = 1
    weekdays: tuple[
        int, ...
    ] = ()  # solo semanal; 0 = lunes … 6 = domingo; vacío = el día del inicio
    monthly_mode: MonthlyMode = MonthlyMode.MONTH_DAY  # solo mensual
    until: dt.date | None = (
        None  # último día (inclusive, fecha local) en que puede empezar una ocurrencia
    )
    count: int | None = None  # número total de ocurrencias

    def __post_init__(self) -> None:
        if not 1 <= self.interval <= MAX_INTERVAL:
            raise RecurrenceError(f"El intervalo debe estar entre 1 y {MAX_INTERVAL}.")
        if self.until is not None and self.count is not None:
            raise RecurrenceError("Indique la fecha final o el número de repeticiones, no ambos.")
        if self.count is not None and not 1 <= self.count <= MAX_COUNT:
            raise RecurrenceError(f"El número de repeticiones debe estar entre 1 y {MAX_COUNT}.")
        if self.weekdays and self.frequency is not Frequency.WEEKLY:
            raise RecurrenceError("Los días de la semana solo aplican a la repetición semanal.")
        if any(not 0 <= d <= 6 for d in self.weekdays) or len(set(self.weekdays)) != len(
            self.weekdays
        ):
            raise RecurrenceError("Los días de la semana deben ser distintos y estar entre 0 y 6.")
        object.__setattr__(self, "weekdays", tuple(sorted(self.weekdays)))  # forma canónica


def _weekday_position(local_start: dt.datetime) -> int:
    """Posición del día de la semana dentro del mes: 1 = primero … 4; -1 = último (el «quinto» no existe siempre)."""
    position = (local_start.day - 1) // 7 + 1
    if position > 4:  # el «quinto» domingo no existe todos los meses: se interpreta como el último
        return -1
    return position


def validate_against_start(rule: Recurrence, local_start: dt.datetime) -> None:
    """Reglas que dependen de la fecha de inicio (zona local del evento)."""
    if rule.until is not None:
        if rule.until < local_start.date():
            raise RecurrenceError("La fecha final no puede ser anterior al inicio del evento.")
        limit = dt.date(local_start.year + MAX_YEARS_AHEAD, 12, 31)
        if rule.until > limit:
            raise RecurrenceError(
                f"La fecha final no puede superar {MAX_YEARS_AHEAD} años desde el inicio."
            )


def to_rrule_text(rule: Recurrence, local_start: dt.datetime) -> str:
    """Serializa la regla como RRULE con hora de pared flotante."""
    validate_against_start(rule, local_start)
    parts = [f"FREQ={rule.frequency.name}", f"INTERVAL={rule.interval}"]
    if rule.frequency is Frequency.WEEKLY and rule.weekdays:
        parts.append("BYDAY=" + ",".join(_WEEKDAY_CODES[d] for d in sorted(rule.weekdays)))
    elif rule.frequency is Frequency.MONTHLY:
        if rule.monthly_mode is MonthlyMode.WEEKDAY_POSITION:
            code = _WEEKDAY_CODES[local_start.weekday()]
            parts.append(f"BYDAY={_weekday_position(local_start)}{code}")
        else:
            parts.append(f"BYMONTHDAY={local_start.day}")
    if rule.until is not None:
        end = dt.datetime.combine(rule.until, dt.time(23, 59, 59))
        parts.append("UNTIL=" + end.strftime(_UNTIL_FORMAT))
    if rule.count is not None:
        parts.append(f"COUNT={rule.count}")
    return ";".join(parts)


def parse_rrule_text(text: str) -> Recurrence:
    """Interpreta una regla guardada. Rechaza todo lo que no produjo :func:`to_rrule_text`."""
    fields: dict[str, str] = {}
    for chunk in text.split(";"):
        key, sep, value = chunk.partition("=")
        if not sep or not value or key in fields:
            raise RecurrenceError("Regla de recurrencia mal formada.")
        fields[key] = value
    allowed = {"FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "UNTIL", "COUNT"}
    if not set(fields) <= allowed or fields.get("FREQ") not in _FREQ_TO_RRULE:
        raise RecurrenceError("Regla de recurrencia no soportada.")
    frequency = Frequency[fields["FREQ"]]
    weekdays: tuple[int, ...] = ()
    mode = MonthlyMode.MONTH_DAY
    byday = fields.get("BYDAY")
    if byday and frequency is Frequency.WEEKLY:
        try:
            weekdays = tuple(_WEEKDAY_CODES.index(code) for code in byday.split(","))
        except ValueError:
            raise RecurrenceError("Día de la semana no válido.") from None
    elif byday and frequency is Frequency.MONTHLY:
        mode = MonthlyMode.WEEKDAY_POSITION
    try:
        until = (
            dt.datetime.strptime(fields["UNTIL"], _UNTIL_FORMAT).date()
            if "UNTIL" in fields
            else None
        )
        return Recurrence(
            frequency=frequency,
            interval=int(fields.get("INTERVAL", "1")),
            weekdays=weekdays,
            monthly_mode=mode,
            until=until,
            count=int(fields["COUNT"]) if "COUNT" in fields else None,
        )
    except ValueError as exc:
        if isinstance(exc, RecurrenceError):
            raise
        raise RecurrenceError("Regla de recurrencia mal formada.") from exc


def _build_rrule(rule: Recurrence, local_start: dt.datetime) -> rrule:
    kwargs: dict[str, object] = {
        "freq": _FREQ_TO_RRULE[rule.frequency.name],
        "dtstart": local_start,
        "interval": rule.interval,
    }
    if rule.frequency is Frequency.WEEKLY and rule.weekdays:
        kwargs["byweekday"] = [weekday(d) for d in sorted(rule.weekdays)]
    elif rule.frequency is Frequency.MONTHLY:
        if rule.monthly_mode is MonthlyMode.WEEKDAY_POSITION:
            kwargs["byweekday"] = weekday(local_start.weekday(), _weekday_position(local_start))
        else:
            kwargs["bymonthday"] = local_start.day
    if rule.until is not None:
        kwargs["until"] = dt.datetime.combine(rule.until, dt.time(23, 59, 59))
    if rule.count is not None:
        kwargs["count"] = rule.count
    return rrule(**kwargs)  # type: ignore[arg-type]


def _to_utc(local_naive: dt.datetime, zone: ZoneInfo) -> dt.datetime:
    return local_naive.replace(tzinfo=zone).astimezone(UTC)


def occurrence_starts(
    *,
    starts_at: dt.datetime,
    rule_text: str | None,
    zone: ZoneInfo,
    window_start: dt.datetime,
    window_end: dt.datetime,
    duration: dt.timedelta,
) -> Iterator[dt.datetime]:
    """Inicios (UTC) de las ocurrencias que se solapan con ``[window_start, window_end)``.

    Una ocurrencia se solapa si ``inicio < window_end`` y ``inicio + duration > window_start``. Con duración cero
    cuenta si ``window_start <= inicio < window_end``.
    """
    lower = window_start - duration
    if rule_text is None:
        if _overlaps(starts_at, duration, window_start, window_end):
            yield starts_at
        return
    local_start = starts_at.astimezone(zone).replace(tzinfo=None)
    series = _build_rrule(parse_rrule_text(rule_text), local_start)
    local_upper = window_end.astimezone(zone).replace(tzinfo=None) + dt.timedelta(days=1)
    for iterations, local in enumerate(series):
        if iterations >= MAX_ITERATIONS or local > local_upper:
            return
        start = _to_utc(local, zone)
        if start >= window_end:
            return
        if start >= lower and _overlaps(start, duration, window_start, window_end):
            yield start


def _overlaps(
    start: dt.datetime, duration: dt.timedelta, window_start: dt.datetime, window_end: dt.datetime
) -> bool:
    if duration > dt.timedelta(0):
        return start < window_end and start + duration > window_start
    return window_start <= start < window_end


# ---------------------------------------------------------------------------------------------- recordatorios


def fire_at(
    occurrence_start: dt.datetime, offset_days: int, zone: ZoneInfo, reminder_time: dt.time
) -> dt.datetime:
    """Instante (UTC) en que debe avisarse: ``offset_days`` días antes de la fecha local de la ocurrencia, a la
    hora de recordatorio de la iglesia (hora de pared local)."""
    local_date = occurrence_start.astimezone(zone).date() - dt.timedelta(days=offset_days)
    return dt.datetime.combine(local_date, reminder_time, tzinfo=zone).astimezone(UTC)


# ---------------------------------------------------------------------------------------------- fechas especiales


def special_date_in_year(month: int, day: int, year: int) -> dt.date:
    """Fecha de una fecha especial en ``year``. D-04: el 29 de febrero se celebra el 28 en años no bisiestos."""
    if month == 2 and day == 29 and not isleap(year):
        return dt.date(year, 2, 28)
    return dt.date(year, month, day)


def special_date_occurrences(
    *,
    month: int,
    day: int,
    year: int | None,
    recurs_annually: bool,
    first: dt.date,
    last: dt.date,
) -> list[dt.date]:
    """Fechas en las que cae una fecha especial dentro de ``[first, last]`` (ambos inclusive)."""
    if not recurs_annually:
        if year is None:  # la base lo impide (CHECK); se ignora en lugar de inventar un año
            return []
        only = special_date_in_year(month, day, year)
        return [only] if first <= only <= last else []
    found = (special_date_in_year(month, day, y) for y in range(first.year, last.year + 1))
    # Una fecha anterior a su año de origen no ocurre todavía (p. ej. nacimiento en el futuro).
    return [d for d in found if first <= d <= last and (year is None or d.year >= year)]


def years_on(occurrence: dt.date, year: int | None) -> int | None:
    """Años cumplidos en la ocurrencia («cumple N años»). ``None`` si no se conoce el año de origen."""
    return None if year is None else occurrence.year - year


__all__ = [
    "Frequency",
    "MonthlyMode",
    "Recurrence",
    "RecurrenceError",
    "fire_at",
    "occurrence_starts",
    "parse_rrule_text",
    "special_date_in_year",
    "special_date_occurrences",
    "to_rrule_text",
    "validate_against_start",
    "years_on",
]
